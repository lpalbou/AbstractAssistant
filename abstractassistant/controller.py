"""Non-UI controller for the AbstractAssistant tray shell."""

from __future__ import annotations

import dataclasses
import json
import logging
import mimetypes
from pathlib import Path
import re
import threading
import time
import warnings
from typing import Any, Dict, List, Optional, Tuple

from abstractassistant.config import BUILTIN_GATEWAY_URL, Config, default_gateway_url
from abstractassistant.core.tool_policy import ToolApprovalPolicy
from abstractassistant.core.gateway_voice_manager import GatewayVoiceManager
from abstractassistant.core.llm_manager import LLMManager
from abstractassistant.gateway import GatewayClient, GatewayClientConfig, session_memory_run_id, get_cached_assistant_capabilities
from abstractassistant.gateway.automations import AutomationsClient
from abstractassistant.gateway.me_events import MeEventsClient
from abstractassistant.gateway.client import wait_answer_payload
from abstractassistant.gateway.run_input import MEDIA_OVERRIDE_INPUT_KEYS
from abstractassistant.gateway.tool_usage import (
    extract_sub_run_ids_from_record,
    extract_tool_call_details_from_ledger_items,
    extract_tool_call_details_from_scratchpad,
    ledger_record_from_item,
)
from abstractassistant.ui.gateway_worker import GatewayWorker

from .assistant_workflow import ASSISTANT_INTERFACE
from .gateway_service import (
    workflow_version_suffix,
    AssistantGatewayService,
    CapabilityRouteRow,
    GatewayDefaultWorkflow,
    WorkflowCatalogStatus,
    WorkflowOption,
)
from .preferences import (
    AssistantPreferences,
    GatewayConnectionPreferences,
    GatewayConnectionStore,
    LOCAL_OVERRIDE_ROUTE_KEYS,
    PreferencesStore,
    REASONING_EFFORT_LEVELS,
    WORKFLOW_GATEWAY_DEFAULT,
    WorkflowSelection,
    normalize_workflow_choice,
    workflow_choice_from_value,
    workflow_value_from_choice,
)

logger = logging.getLogger(__name__)
# Guards the account-preferences cache (round 14); module-level so a controller built without
# __init__ (tests) still works.
_ACCOUNT_PREFS_LOCK = threading.RLock()


def _is_account_preferences_answer(answer: Any) -> bool:
    """The shape of GET/PUT /api/gateway/accounts/me/preferences (round 14)."""
    if not isinstance(answer, dict) or not isinstance(answer.get("apps"), list):
        return False
    prefs = answer.get("preferences")
    return isinstance(prefs, dict) and isinstance(prefs.get("default_workflow"), dict)


class DesktopHandoverError(RuntimeError):
    """The launch code from the gateway console could not be redeemed."""

    REMEDY = (
        "Open the Assistant again from the gateway console, or connect in "
        "Settings \u2192 Connection."
    )

    @classmethod
    def from_http(cls, exc: Any) -> "DesktopHandoverError":
        status = int(getattr(exc, "status", 0) or 0)
        if status == 410:
            lead = "The sign-in link from the gateway console has expired or was already used (links work once, for two minutes)."
        elif status == 403:
            lead = "The gateway refused the sign-in link: it only works on the gateway's own machine."
        elif status == 404:
            lead = "This gateway does not support signing the Assistant in from the console (it needs a newer AbstractGateway)."
        else:
            detail = str(getattr(exc, "body_text", "") or exc).strip()
            lead = f"The gateway refused the sign-in link (HTTP {status}): {detail}."
        return cls(f"{lead} {cls.REMEDY}")


DESKTOP_HANDOVER_SCHEMA = "abstractgateway.desktop_handover.v1"
_HANDOVER_MAX_BYTES = 4096


def read_desktop_handover_file(path: str) -> "tuple[str, str, str, str]":
    """Read the gateway console's hand-over file, then DELETE it.

    Returns ``(code, base_url, expires_at, user_id)``. The path comes from the command
    line, so it is trusted only as far as it looks exactly like what the
    gateway writes: a regular file (never a symlink) owned by this user, mode
    0600, under 4 KiB, whose JSON is ``{"schema":
    "abstractgateway.desktop_handover.v1", "code", "base_url", "expires_at",
    "user_id"}`` (``user_id`` = the gateway user who clicked Open; required).
    Anything else is refused WITHOUT touching the file — a typo or a hostile
    launcher must never be able to delete a user's document. The file is
    deleted only after it parsed as a hand-over, before the code is redeemed.
    """
    import os
    import stat as stat_mod

    text = str(path or "").strip()
    if not text:
        raise DesktopHandoverError("No sign-in file was given. " + DesktopHandoverError.REMEDY)
    p = Path(text).expanduser()

    def _refuse(why: str) -> DesktopHandoverError:
        return DesktopHandoverError(
            f"The sign-in file given to the Assistant was refused ({why}); it was left untouched. "
            + DesktopHandoverError.REMEDY
        )

    if os.name == "nt":
        # Windows has no O_NOFOLLOW: refuse a symbolic link or junction before opening.
        try:
            link_info = os.lstat(str(p))
        except FileNotFoundError:
            link_info = None
        if link_info is not None and (
            stat_mod.S_ISLNK(link_info.st_mode)
            or getattr(link_info, "st_file_attributes", 0) & getattr(stat_mod, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
        ):
            raise _refuse("cannot be opened as a plain file: it is a link")
    try:
        fd = os.open(str(p), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except FileNotFoundError:
        raise DesktopHandoverError(
            "The sign-in file from the gateway console is gone (it works once; it may have been used already). "
            + DesktopHandoverError.REMEDY
        ) from None
    except OSError as exc:
        # ELOOP here means a symlink (O_NOFOLLOW).
        raise _refuse(f"cannot be opened as a plain file: {exc.strerror or exc}") from exc
    try:
        info = os.fstat(fd)
        if not stat_mod.S_ISREG(info.st_mode):
            raise _refuse("not a regular file")
        if hasattr(os, "getuid") and info.st_uid != os.getuid():
            raise _refuse("owned by another user")
        # Windows reports every writable file as 0o666 (access is an ACL; the gateway writes
        # the file in the user's own data folder), so the mode is a POSIX-only check.
        if os.name != "nt" and stat_mod.S_IMODE(info.st_mode) != 0o600:
            raise _refuse(f"permissions are {oct(stat_mod.S_IMODE(info.st_mode))}, not 0o600")
        if info.st_size > _HANDOVER_MAX_BYTES:
            raise _refuse("too large to be a sign-in file")
        raw = os.read(fd, _HANDOVER_MAX_BYTES + 1)
    finally:
        os.close(fd)
    try:
        payload = json.loads(raw.decode("utf-8"))
    except Exception:
        raise _refuse("not a gateway sign-in file") from None
    if not isinstance(payload, dict) or payload.get("schema") != DESKTOP_HANDOVER_SCHEMA:
        raise _refuse("not a gateway sign-in file")
    code = str(payload.get("code") or "").strip()
    base_url = str(payload.get("base_url") or "").strip().rstrip("/")
    expires_at = str(payload.get("expires_at") or "").strip()
    user_id = str(payload.get("user_id") or "").strip() if isinstance(payload.get("user_id"), str) else ""
    if not code or not base_url or not expires_at:
        raise _refuse("a field is missing")
    if not user_id:
        raise _refuse("it does not name the user who opened it (user_id)")
    # It IS our hand-over: it must not outlive this launch, whatever happens next.
    _unlink_quietly(p)
    return code, base_url, expires_at, user_id


def _unlink_quietly(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def _handover_expired(expires_at: Any) -> bool:
    """True only when ``expires_at`` is a readable time in the past (ISO 8601
    or epoch seconds). Unreadable = let the gateway decide (it enforces it)."""
    from datetime import datetime, timezone

    if expires_at in (None, ""):
        return False
    try:
        if isinstance(expires_at, (int, float)) or str(expires_at).replace(".", "", 1).isdigit():
            when = datetime.fromtimestamp(float(expires_at), tz=timezone.utc)
        else:
            when = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
    except Exception:
        return False
    return when <= datetime.now(timezone.utc)


class AssistantController:
    def __init__(self, config: Optional[Config] = None, *, data_dir: Optional[Path] = None, debug: bool = False) -> None:
        self.config = config or Config.default()
        self.debug = bool(debug)
        self.data_dir = Path(data_dir).expanduser() if data_dir is not None else (Path.home() / ".abstractassistant")
        self.connection_store = GatewayConnectionStore(self.data_dir / "gateway_connection.json")
        self.connection = self._load_connection_preferences()
        self._apply_connection_to_config(self.connection)
        self.llm_manager = LLMManager(config=self.config, debug=self.debug, data_dir=self.data_dir)
        gateway = self.llm_manager.gateway_client()
        if gateway is None:
            raise RuntimeError("AbstractAssistant requires gateway mode")
        self.gateway = gateway
        self.gateway_service = AssistantGatewayService(gateway)
        self.preferences_store = PreferencesStore(Path(self.llm_manager.data_dir) / "preferences.json")
        self.preferences = self.preferences_store.load()
        self.voice_manager = GatewayVoiceManager(llm_manager=self.llm_manager, debug_mode=self.debug)
        self.voice_manager.set_voice_mode("wait")
        self.voice_manager.set_quality_preset(getattr(self.preferences, "voice_quality", "standard"))
        self.voice_manager.set_output_device(getattr(self.preferences, "audio_output_device", ""))
        self._session_auto_approve_all: set[str] = set()
        # Which path holds each chat's "allow all" grant: "server" (the
        # gateway's session tool policy; the runtime never emits those waits)
        # or "local" (the fallback for a gateway without the capability: the
        # wait is shown and answered here). See session_tool_policy_path().
        self._session_trust_path: Dict[str, str] = {}
        self.session_tool_policy_mode: Optional[str] = None
        self.session_tool_policy_reason = ""
        # Short-lived caches so the send path and startup don't re-fetch the
        # workflow catalog + tool inventory on the GUI thread every time
        # (each was up to a 30s blocking round trip). Invalidated explicitly on
        # connection/route/tool-preference changes; warmed by prefetch().
        # An epoch counter guards against an in-flight fetch storing a result
        # that a concurrent invalidate() (e.g. a gateway switch) already
        # obsoleted.
        self._cache_ttl_s = 20.0
        self._cache_epoch = 0
        self._workflow_cache: Optional[List[WorkflowOption]] = None
        self._workflow_cache_at = 0.0
        self._tool_inventory_cache: Optional[Dict[str, Any]] = None
        self._tool_inventory_cache_at = 0.0
        self._workspace_policy_cache: Optional[Dict[str, Any]] = None
        self._workspace_policy_cache_at = 0.0
        self._model_capabilities_cache: Dict[str, tuple[float, Dict[str, Any]]] = {}
        self._execution_capabilities_cache: Dict[tuple[str, str], tuple[float, Dict[str, Any]]] = {}
        self._route_map_cache: Optional[Dict[str, CapabilityRouteRow]] = None
        self._route_map_cache_at = 0.0
        # The account's default workflow lives on the GATEWAY (round 14, GET/PUT
        # /api/gateway/accounts/me/preferences). None = not known yet; False = this gateway has no
        # such route (older than 0.13.1: the choice stays in preferences.json); True = it has.
        self._account_prefs: Optional[Dict[str, Any]] = None
        self._account_prefs_at = 0.0
        self._account_prefs_supported: Optional[bool] = None
        self._cache_lock = threading.RLock()
        # The gateway voice-default sync does a blocking capability-defaults
        # GET; it runs in prefetch() (off the GUI thread), not in __init__.

    def _cache_fresh(self, at: float) -> bool:
        return bool(at) and (time.monotonic() - float(at)) < self._cache_ttl_s

    def settings_caches_warm(self) -> bool:
        """True when every gateway-backed answer the Settings window reads on
        open is cached and fresh, so building it cannot block the GUI thread."""
        try:
            if self._workspace_policy_cache is None or not self._cache_fresh(self._workspace_policy_cache_at):
                return False
            if self._tool_inventory_cache is None or not self._cache_fresh(self._tool_inventory_cache_at):
                return False
            cache = getattr(self, "_route_map_cache", None)
            cache_at = float(getattr(self, "_route_map_cache_at", 0.0) or 0.0)
            return bool(cache) and self._cache_fresh(cache_at)
        except Exception:
            return False

    def warm_settings_caches(self) -> None:
        """Fetch (off the GUI thread) what the Settings window shows on open."""
        try:
            self.gateway_about()
        except Exception:
            pass
        for name in ("workspace_policy", "tool_inventory", "account_preferences"):
            try:
                getattr(self, name)()
            except Exception:
                pass
        try:
            self.route_map()
        except Exception:
            pass
        try:
            route = self.effective_chat_route() or {}
            model = str(route.get("model") or "").strip()
            if model:
                self.model_capabilities(model)
        except Exception:
            pass

    def gateway_about(self, *, cached_only: bool = False) -> tuple:
        """``(payload, error)`` for the About page's gateway rows.

        ``GET /api/gateway/about`` when the gateway answers it; else the
        capability report mapped to the same keys (a gateway older than the
        About route); else ``(None, reason)``. ``cached_only`` never does HTTP
        (the Settings window reads it on the GUI thread; warm_settings_caches
        fills it off-thread).
        """
        cached = getattr(self, "_gateway_about_cache", None)
        if cached_only or (cached is not None and self._cache_fresh(float(getattr(self, "_gateway_about_at", 0.0) or 0.0))):
            if cached is not None:
                return cached
            return self._gateway_about_from_capabilities()
        try:
            payload = self.gateway.gateway_about()
            result = (dict(payload), None) if isinstance(payload, dict) and payload.get("abstractgateway") else self._gateway_about_from_capabilities()
        except Exception as exc:
            status = int(getattr(exc, "status", 0) or 0)
            result = self._gateway_about_from_capabilities() if status == 404 else (None, self.gateway_service.describe_connection_issue(exc))
        self._gateway_about_cache = result
        self._gateway_about_at = time.monotonic()
        return result

    def _gateway_about_from_capabilities(self) -> tuple:
        try:
            caps = self.llm_manager.gateway_capabilities(stale_ok=True)
        except Exception as exc:
            return None, str(exc) or exc.__class__.__name__
        raw = getattr(caps, "raw", None) or {}
        if not isinstance(raw, dict) or not raw:
            return None, "not connected"
        packages: Dict[str, str] = {}
        for key in ("abstractgateway", "abstractruntime", "abstractcore", "abstractvoice", "abstractvision", "abstractmemory"):
            entry = raw.get(key)
            if isinstance(entry, dict) and entry.get("installed", True) and entry.get("version"):
                packages[key] = str(entry.get("version"))
        framework = raw.get("abstractframework")
        framework_version = framework.get("version") if isinstance(framework, dict) else None
        return {
            "abstractgateway": packages.get("abstractgateway"),
            "abstractframework": framework_version or None,
            "packages": packages,
        }, None

    def gateway_is_local(self) -> bool:
        """Does the gateway run on this machine? Folder pickers only make sense
        then: paths are resolved on the gateway's host."""
        try:
            from urllib.parse import urlsplit

            host = str(urlsplit(str(self.connection.base_url or "")).hostname or "").strip().lower()
        except Exception:
            return False
        return host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"} or host.startswith("127.")

    @staticmethod
    def _copy_inventory(inventory: Dict[str, Any]) -> Dict[str, Any]:
        # Return a defensive copy so a caller cannot mutate the cached object.
        result = dict(inventory or {})
        items = result.get("items")
        if isinstance(items, list):
            result["items"] = [dict(item) if isinstance(item, dict) else item for item in items]
        return result

    def invalidate_caches(self) -> None:
        """Drop the workflow + tool caches (call after any change that could
        move the catalog, tool inventory, or gateway connection)."""
        with self._cache_lock:
            self._cache_epoch += 1
            self._workflow_cache = None
            self._workflow_cache_at = 0.0
            self._tool_inventory_cache = None
            self._tool_inventory_cache_at = 0.0
            self._workspace_policy_cache = None
            self._workspace_policy_cache_at = 0.0
            self._model_capabilities_cache = {}
            self._execution_capabilities_cache = {}
            self._route_map_cache = None
            self._route_map_cache_at = 0.0
            self._account_prefs = None
            self._account_prefs_at = 0.0
            self._account_prefs_supported = None

    def prefetch(self) -> None:
        """Warm the workflow/tool/capabilities caches off the GUI thread.

        Safe to call from a background thread: pure network + cache writes,
        no Qt. Best-effort — failures leave the caches cold and the on-demand
        path fetches later.
        """
        try:
            self.workflow_options()
        except Exception:
            pass
        try:
            self.tool_inventory()
        except Exception:
            pass
        try:
            get_cached_assistant_capabilities(self.llm_manager.gateway_client(), voice_only=True, force=True)
            self.llm_manager.gateway_capabilities(force=True)
        except Exception:
            pass
        try:
            self._sync_gateway_voice_defaults()
        except Exception:
            pass

    @property
    def active_session_id(self) -> str:
        return str(self.llm_manager.active_session_id or "").strip()

    def session_run_id(self) -> str:
        return session_memory_run_id(self.active_session_id)

    def workflow_options(self) -> List[WorkflowOption]:
        with self._cache_lock:
            if self._workflow_cache is not None and self._cache_fresh(self._workflow_cache_at):
                return list(self._workflow_cache)
            epoch = self._cache_epoch
        options = self.gateway_service.list_workflows()
        # Never negatively-cache an empty list: list_workflows() returns [] on a
        # transient failure, and caching that would suppress runs for the TTL.
        if options:
            with self._cache_lock:
                if epoch == self._cache_epoch:
                    self._workflow_cache = list(options)
                    self._workflow_cache_at = time.monotonic()
        return list(options)

    def workflow_status(self) -> WorkflowCatalogStatus:
        error = str(getattr(self, "_workflow_choice_error", "") or "")
        if error:
            return WorkflowCatalogStatus(source="tenant_catalog", error=error)
        return self.gateway_service.workflow_status()

    def workflow_choice(self) -> Any:
        """The saved choice: ``WORKFLOW_GATEWAY_DEFAULT`` or a
        ``{bundle_id, flow_id, registry_scope}`` dict.

        Round 14: on a gateway with account preferences it is the ACCOUNT's choice for
        ``abstractassistant.agent.v1`` (null = the gateway default), shared by every device and
        app; preferences.json's ``workflow`` is ignored there (and removed by the one-time
        migration). A gateway without the route (older than 0.13.1) keeps the device choice."""
        answer = self.account_preferences()
        if answer is not None:
            return workflow_choice_from_value(self._account_workflow_row(answer).get("value"))
        if getattr(self, "_account_prefs_supported", None):
            return WORKFLOW_GATEWAY_DEFAULT  # the gateway holds it but cannot be read right now
        prefs = getattr(self, "preferences", None)
        return normalize_workflow_choice(getattr(prefs, "workflow", WORKFLOW_GATEWAY_DEFAULT))

    def workflow_choice_storage(self) -> str:
        """Where Settings → Workflow saves: ``"account"`` (the gateway) or ``"device"``."""
        self.account_preferences()
        return "account" if getattr(self, "_account_prefs_supported", None) else "device"

    def set_workflow_choice(self, choice: Any) -> str:
        """Persist the Settings → Workflow choice; applies from the next turn. Returns where it
        was saved (``"account"`` | ``"device"``). A gateway refusal raises (its sentence)."""
        choice = normalize_workflow_choice(choice)
        self.account_preferences()
        if getattr(self, "_account_prefs_supported", None):
            value = workflow_value_from_choice(choice)
            answer = self.gateway.put_account_preferences({"default_workflow": {ASSISTANT_INTERFACE: value}})
            self._store_account_preferences(answer)
            return "account"
        self.update_preferences(workflow=choice)
        return "device"

    # ------------------------------------------ the account time zone (round 16)

    def account_time_zone(self) -> Optional[Dict[str, Any]]:
        """The ``time_zone`` block of the account preferences (R16.1): ``{value|null,
        gateway_default, effective, label, help, choices}`` — the IANA names are the
        GATEWAY's, never a list guessed here. None on a gateway without it."""
        answer = self.account_preferences()
        block = answer.get("time_zone") if isinstance(answer, dict) else None
        if isinstance(block, dict) and isinstance(block.get("choices"), list) and isinstance(block.get("gateway_default"), str):
            return dict(block)
        return None

    def set_time_zone(self, value: Optional[str]) -> Dict[str, Any]:
        """``PUT /accounts/me/preferences {"time_zone": <IANA>|null}`` (null = the gateway
        default). A refusal raises with the gateway's sentence; nothing is kept locally."""
        answer = self.gateway.put_account_preferences({"time_zone": value})
        self._store_account_preferences(answer)
        block = answer.get("time_zone") if isinstance(answer, dict) else None
        return dict(block) if isinstance(block, dict) else {}

    # ------------------------------------------ the account preference (round 14)

    def account_preferences(self, *, fresh: bool = False) -> Optional[Dict[str, Any]]:
        """The gateway's ``GET /api/gateway/accounts/me/preferences`` answer (cached like the
        workflow list), or None when this gateway has no such route (404: older than 0.13.1) or
        cannot be asked now. The first successful read runs the one-time migration of a
        device-local choice."""
        with _ACCOUNT_PREFS_LOCK:
            cached = getattr(self, "_account_prefs", None)
            if not fresh and cached is not None and self._cache_fresh(float(getattr(self, "_account_prefs_at", 0.0) or 0.0)):
                return dict(cached)
            if getattr(self, "_account_prefs_supported", None) is False and not fresh:
                return None
            stale = dict(cached) if cached is not None else None
        getter = getattr(getattr(self, "gateway", None), "get_account_preferences", None)
        if not callable(getter):
            return None
        from abstractassistant.gateway.client import GatewayHttpError

        try:
            answer = getter()
        except GatewayHttpError as exc:
            if int(getattr(exc, "status", 0) or 0) == 404:
                with _ACCOUNT_PREFS_LOCK:
                    self._account_prefs_supported = False
                    self._account_prefs = None
                return None
            return stale
        except Exception:
            return stale  # not reachable now: the last answer, if any
        if not _is_account_preferences_answer(answer):
            return stale
        self._store_account_preferences(answer)
        self._migrate_device_workflow(answer)
        with _ACCOUNT_PREFS_LOCK:
            cached = getattr(self, "_account_prefs", None)
            return dict(cached) if cached is not None else None

    def _store_account_preferences(self, answer: Any) -> None:
        if not _is_account_preferences_answer(answer):
            return
        with _ACCOUNT_PREFS_LOCK:
            self._account_prefs = dict(answer)
            self._account_prefs_at = time.monotonic()
            self._account_prefs_supported = True

    @staticmethod
    def _account_workflow_row(answer: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        for row in (answer or {}).get("apps") or []:
            if isinstance(row, dict) and row.get("interface") == ASSISTANT_INTERFACE:
                return row
        return {}

    def _migrate_device_workflow(self, answer: Dict[str, Any]) -> None:
        """ONE-TIME: a workflow chosen on this device before the gateway kept it (preferences.json
        ``workflow``) is uploaded to the account when the account has none, then the device key is
        removed and never read again on this gateway. An account that already has a choice (made
        on another device) keeps it. A refusal (the workflow no longer runs) drops the device key
        too; a network failure keeps it for the next read."""
        prefs = getattr(self, "preferences", None)
        device = normalize_workflow_choice(getattr(prefs, "workflow", WORKFLOW_GATEWAY_DEFAULT))
        if device == WORKFLOW_GATEWAY_DEFAULT:
            return
        from abstractassistant.gateway.client import GatewayHttpError

        if self._account_workflow_row(answer).get("value") is None:
            try:
                uploaded = self.gateway.put_account_preferences(
                    {"default_workflow": {ASSISTANT_INTERFACE: workflow_value_from_choice(device)}}
                )
            except GatewayHttpError as exc:
                if int(getattr(exc, "status", 0) or 0) != 400:
                    return  # not a refusal: try again at the next read
                logger.warning("The workflow chosen on this device was not uploaded to your account: %s", exc)
            except Exception:
                return
            else:
                self._store_account_preferences(uploaded)
        self.update_preferences(workflow=WORKFLOW_GATEWAY_DEFAULT)

    def gateway_default_workflow(self) -> GatewayDefaultWorkflow:
        service = getattr(self, "gateway_service", None)
        getter = getattr(service, "gateway_default_workflow", None)
        return getter() if callable(getter) else GatewayDefaultWorkflow()

    def built_in_workflow(self, options: Optional[List[WorkflowOption]] = None) -> Optional[WorkflowOption]:
        """The app's own managed orchestrator (latest published version)."""
        for option in options if options is not None else self.workflow_options():
            if AssistantGatewayService.is_managed_option(option):
                return option
        return None

    def current_workflow(self) -> Optional[WorkflowSelection]:
        """The workflow the NEXT turn starts with (never changes mid-turn).

        Gateway default chosen (the default choice): when the gateway reports a
        default for ``abstractassistant.agent.v1`` the run is started with the
        sentinel ``flow_id="@default"`` + ``interface`` and the gateway
        resolves it at run start; when it reports none (``available: false``,
        or a gateway older than contract D) the built-in orchestrator runs.
        A chosen workflow runs its latest published version; if it left the
        catalog, nothing runs and ``workflow_status`` says why (no silent swap).
        """
        options = self.workflow_options()
        choice = self.workflow_choice()
        self._workflow_choice_error = ""
        if choice == WORKFLOW_GATEWAY_DEFAULT:
            default = self.gateway_default_workflow()
            if default.available:
                return WorkflowSelection(
                    bundle_id=default.bundle_id,
                    flow_id=WORKFLOW_GATEWAY_DEFAULT,
                    bundle_version=default.bundle_version,
                    registry_scope=default.registry_scope or "tenant_catalog",
                    interface=ASSISTANT_INTERFACE,
                    label=default.name or default.bundle_id,
                    source="gateway_default",
                )
            built_in = self.built_in_workflow(options)
            if built_in is None:
                # No gateway default AND no built-in orchestrator: the client
                # never picks some other workflow on its own. Say why instead.
                if options:
                    self._workflow_choice_error = self._no_workflow_reason(default)
                return None
            return self._workflow_selection_from_option(built_in, source="built_in")
        bundle_id = str(choice.get("bundle_id") or "")
        flow_id = str(choice.get("flow_id") or "")
        for option in options:
            if option.bundle_id == bundle_id and option.flow_id == flow_id:
                return self._workflow_selection_from_option(option, source="chosen")
        if options:
            self._workflow_choice_error = (
                f"The workflow chosen in Settings ({bundle_id}:{flow_id}) is not in the gateway catalog any more. "
                "Pick another one in Settings \u2192 Workflow."
            )
        return None

    def workflow_menu(self) -> List[Dict[str, Any]]:
        """Rows for Settings → Workflow: the gateway default FIRST (contract D),
        then every assistant-interface workflow at its latest version.

        Each row: ``choice`` (what is persisted), ``label``, ``detail``.
        """
        options = self.workflow_options()
        default = self.gateway_default_workflow()
        built_in = self.built_in_workflow(options)
        # Round 14: "Gateway default (<name>)", verbatim from the gateway's account preferences
        # answer when it has one (the console, the TUI and AbstractCode show the same words).
        account_row = self._account_workflow_row(self.account_preferences())
        gateway_label = (
            str(account_row.get("gateway_default_label") or "")
            if (account_row.get("gateway_default") or {}).get("available") is True
            else ""
        )
        if default.available:
            version = workflow_version_suffix(default.bundle_id, default.bundle_version)
            first_label = gateway_label or f"Gateway default ({default.name or default.bundle_id}{version})"
            detail = f"Set on the gateway (source: {default.source or 'unknown'}). A change there applies from the next turn."
        elif built_in is None:
            first_label = "Gateway default (unavailable)"
            detail = self._no_workflow_reason(default)
        else:
            version = workflow_version_suffix(built_in.bundle_id, built_in.bundle_version, named_built_in=True)
            reason = f" \u2014 gateway reports: {default.reason}" if default.reason else ""
            first_label = f"Gateway default (Built-in orchestrator{version}){reason}"
            if not default.reported:
                detail = "This gateway does not report a default workflow (it predates that setting), so the built-in orchestrator runs."
            else:
                detail = "The gateway sets no default for the assistant, so the built-in orchestrator runs."
        rows: List[Dict[str, Any]] = [{"choice": WORKFLOW_GATEWAY_DEFAULT, "label": first_label, "detail": detail}]
        for option in options:
            managed = AssistantGatewayService.is_managed_option(option)
            name = "Built-in orchestrator" if managed else (option.label or option.flow_id)
            version = workflow_version_suffix(option.bundle_id, option.bundle_version, named_built_in=managed)
            rows.append(
                {
                    "choice": {"bundle_id": option.bundle_id, "flow_id": option.flow_id, "registry_scope": option.registry_scope},
                    "label": f"{name}{version}" + ("" if managed else f" \u2014 {option.bundle_id}"),
                    "detail": (option.description or f"{option.bundle_id}:{option.flow_id}") + " \u2014 always its latest version.",
                }
            )
        return rows

    # ------------------------------------------------- Settings → Workflow: Flow

    def flow_app(self) -> Dict[str, Any]:
        """Is AbstractFlow on this gateway, served through it at ``/apps/flow/``?

        Read from ``GET /api/gateway/apps`` (the console's Apps page): the
        ``flow`` row ``installed`` and ``mounted`` (``app_path``). Answer
        ``{"available": bool, "running": bool, "app_path": str}``; raises when
        the gateway cannot be asked (the page then shows no button)."""
        payload = self.gateway.list_apps()
        apps = payload.get("apps") if isinstance(payload, dict) else None
        row = next((a for a in apps or [] if isinstance(a, dict) and a.get("id") == "flow"), None) or {}
        app_path = str(row.get("app_path") or "")
        available = row.get("installed") is True and row.get("mounted") is True and bool(app_path)
        return {"available": available, "running": row.get("running") is True, "app_path": app_path}

    def workflow_flow_ref(self, choice: Any) -> Optional[Dict[str, str]]:
        """The ``{bundle_id, version, flow_id}`` a Settings → Workflow choice
        opens in AbstractFlow: the gateway default resolves to the workflow
        the gateway reports (else the built-in orchestrator, as a turn would);
        a chosen workflow opens at its latest version (``version`` empty)."""
        choice = normalize_workflow_choice(choice)
        if choice == WORKFLOW_GATEWAY_DEFAULT:
            default = self.gateway_default_workflow()
            if default.available and default.bundle_id:
                return {"bundle_id": default.bundle_id, "version": default.bundle_version, "flow_id": default.flow_id}
            built_in = self.built_in_workflow()
            if built_in is None:
                return None
            return {"bundle_id": built_in.bundle_id, "version": built_in.bundle_version, "flow_id": built_in.flow_id}
        bundle_id = str(choice.get("bundle_id") or "")
        if not bundle_id:
            return None
        return {"bundle_id": bundle_id, "version": "", "flow_id": str(choice.get("flow_id") or "")}

    def open_workflow_in_flow_url(self, choice: Any) -> str:
        """A signed-in AbstractFlow link that opens ``choice``: ``POST
        /api/gateway/apps/flow/open`` with AbstractFlow's documented deep link
        ``/?bundle=<id>&version=<v>&flow=<flow_id>`` (abstractflow
        src/utils/bundleDeepLink.ts; the console's "Open in AbstractFlow"
        sends the same path). Raises with the gateway's sentence on refusal."""
        from urllib.parse import urlencode, urlsplit

        ref = self.workflow_flow_ref(choice)
        if ref is None:
            raise RuntimeError("No workflow to open: the gateway reports no default and the built-in orchestrator is not published.")
        query = {"bundle": ref["bundle_id"]}
        if ref.get("version"):
            query["version"] = ref["version"]
        if ref.get("flow_id"):
            query["flow"] = ref["flow_id"]
        base = str(self.gateway.config.base_url or "").rstrip("/")
        parts = urlsplit(base)
        origin = f"{parts.scheme}://{parts.netloc}"
        answer = self.gateway.open_app("flow", path="/?" + urlencode(query), origin=origin)
        open_url = str(answer.get("open_url") or "") if isinstance(answer, dict) else ""
        if not open_url:
            raise RuntimeError("The gateway did not return a link to AbstractFlow.")
        return open_url if "://" in open_url else origin + "/" + open_url.lstrip("/")

    def _no_workflow_reason(self, default: GatewayDefaultWorkflow) -> str:
        why = str(getattr(self.gateway_service.workflow_status(), "error", "") or "").strip() or "it is not in the gateway catalog"
        gateway = f" The gateway reports no default for the assistant: {default.reason}." if default.reason else (
            " The gateway sets no default workflow for the assistant." if default.reported else ""
        )
        return (
            f"The built-in orchestrator is not published on this gateway ({why}).{gateway} "
            "Pick a workflow in Settings \u2192 Workflow, or ask the gateway admin to set a default."
        )

    def last_resolved_workflow(self) -> Optional[Dict[str, Any]]:
        """``resolved_workflow`` from the gateway's answer to the last run start
        (which workflow actually ran, and whether it came from the gateway
        default), or None before the first run / on an older gateway."""
        value = getattr(getattr(self, "gateway", None), "last_resolved_workflow", None)
        return dict(value) if isinstance(value, dict) else None

    def save_preferences(self, prefs: AssistantPreferences) -> None:
        self.preferences = prefs
        self.preferences_store.save(prefs)
        try:
            self.voice_manager.set_quality_preset(getattr(prefs, "voice_quality", "standard"))
        except Exception:
            pass
        try:
            self.voice_manager.set_output_device(getattr(prefs, "audio_output_device", ""))
        except Exception:
            pass

    def _copy_preferences(self, **updates: Any) -> AssistantPreferences:
        payload = self.preferences.to_dict()
        payload.update(updates)
        return AssistantPreferences.from_dict(payload)

    def update_preferences(self, **updates: Any) -> AssistantPreferences:
        """Persist a partial preferences change, keeping every other field.

        Every settings surface must go through here (or ``save_preferences``
        with a full object): rebuilding ``AssistantPreferences`` by hand from a
        subset of fields silently wipes the fields that were left out — the
        auto-speak header toggle used to drop the model/voice overrides that way.
        """
        prefs = self._copy_preferences(**updates)
        self.save_preferences(prefs)
        return prefs

    # ------------------------------------------------------------------ run scope

    def run_scope(self) -> Dict[str, Any]:
        """Per-run pins: reasoning effort, reply streaming and the chat's workspace.

        ``stream`` is ALWAYS sent (R11.4: streaming is app-specific, so the
        gateway's own default never decides for this app): the "Stream
        replies" switch, except that ``true`` goes only to a gateway that
        advertises live replies (``capabilities.streaming.deltas``) — anything
        else gets an explicit ``false`` (an older runtime would stream
        internally with no live events and can lose usage accounting).

        ``workspace_root`` is the private workspace the gateway gave this
        SESSION's first run (remembered by the worker), so every turn of a
        conversation works in one place; blank on a chat's first run (the
        gateway mints it). Which OTHER workspaces a run may use is not a
        client pin: the gateway resolves this chat's subset > the account
        default > the gateway policy at run start (Settings → Workspace).
        """
        try:
            scope = dict(self.preferences.run_scope())
        except Exception:
            scope = {"stream": True}
        if scope.get("stream") is not False and self.live_replies_advertised(cached_only=True) is not True:
            scope["stream"] = False
        elif scope.get("stream") is not False:
            scope["stream"] = True
        try:
            session_root = str(self.llm_manager.session_workspace_root() or "").strip()
        except Exception:
            session_root = ""
        scope["workspace_root"] = session_root
        return scope

    def workspace_root_status(self) -> Dict[str, str]:
        """Where the next run's files go: {root, source} with source "session"
        (this chat's private workspace, known after its first run) or
        "gateway" (the gateway mints it on the first run)."""
        try:
            session_root = str(self.llm_manager.session_workspace_root() or "").strip()
        except Exception:
            session_root = ""
        if session_root:
            return {"root": session_root, "source": "session"}
        return {"root": "", "source": "gateway"}

    def system_prompt_for_run(self, addendum: str = "") -> str:
        """The `system` pin for a run: empty (the workflow's own baked prompt
        applies) unless an addendum is needed, in which case the workflow's
        base prompt is repeated in front of it — a bare addendum on the
        `system` pin would REPLACE the assistant's persona and tool guidance."""
        extra = str(addendum or "").strip()
        if not extra:
            return ""
        try:
            from .assistant_workflow import _BASE_SYSTEM_PROMPT

            base = str(_BASE_SYSTEM_PROMPT or "").strip()
        except Exception:
            base = ""
        return f"{base}\n\n{extra}".strip() if base else extra

    def save_tool_preference(self, name: str, mode: str) -> None:
        """Set one tool's device mode (disabled|approve|ask) keeping the others."""
        tool = str(name or "").strip()
        value = str(mode or "").strip().lower()
        if not tool or value not in {"disabled", "approve", "ask"}:
            return
        current = dict(self.preferences.tool_preferences or {})
        current[tool] = value
        self.save_tool_preferences(current)

    def reasoning_levels(self) -> List[str]:
        """The reasoning-effort ladder the gateway advertises
        (``contracts.common.runs.start.thinking_control.values``), falling
        back to the contract's known list when the gateway is unreachable."""
        try:
            caps = self.llm_manager.gateway_capabilities(stale_ok=True)
            common = getattr(caps, "common", None) or {}
            control = ((common.get("runs") or {}).get("start") or {}).get("thinking_control") or {}
            values = control.get("values") if isinstance(control, dict) else None
            cleaned = [str(v).strip().lower() for v in (values or []) if str(v or "").strip()]
            if cleaned:
                return cleaned
        except Exception:
            pass
        return list(REASONING_EFFORT_LEVELS)

    def gateway_streaming(self, *, cached_only: bool = False) -> Optional[Dict[str, Any]]:
        """The gateway's live-reply block from discovery
        (``capabilities.streaming`` = ``{deltas: bool, default: bool}``,
        contract S-2.6), or None when discovery is unavailable.

        ``cached_only`` (every turn's ``stream`` pin): read the snapshot as it
        is — no fetch and no refresh thread per message."""
        try:
            if cached_only:
                caps = self.llm_manager.peek_gateway_capabilities()
            else:
                caps = self.llm_manager.gateway_capabilities(stale_ok=True)
        except Exception:
            return None
        if caps is None or getattr(caps, "error", ""):
            return None
        raw = getattr(caps, "raw", None) or {}
        block = raw.get("streaming") if isinstance(raw, dict) else None
        return dict(block) if isinstance(block, dict) else {}

    def stream_on_but_unsupported(self) -> bool:
        """True when "Stream replies" is on but the gateway says it does not
        offer live replies (the run then carries ``stream: false``). Unknown
        (discovery unavailable) is not reported as unsupported."""
        from .preferences import normalize_stream_replies

        prefs = getattr(self, "preferences", None)
        if normalize_stream_replies(getattr(prefs, "stream_replies", None)) != "on":
            return False
        return self.live_replies_advertised(cached_only=True) is False

    def live_replies_advertised(self, *, cached_only: bool = False) -> Optional[bool]:
        """True when the gateway advertises live replies (``streaming.deltas``),
        False when it does not, None when discovery is unavailable."""
        block = self.gateway_streaming(cached_only=cached_only)
        if block is None:
            return None
        return block.get("deltas") is True

    def model_capabilities(self, model_name: str) -> Dict[str, Any]:
        """Gateway-side capability card for a model (``thinking_support``,
        ``reasoning_levels``, ...). Cached briefly; {} when unavailable."""
        name = str(model_name or "").strip()
        if not name:
            return {}
        with self._cache_lock:
            cached = self._model_capabilities_cache.get(name)
            if cached is not None and self._cache_fresh(cached[0]):
                return dict(cached[1])
        try:
            payload = self.gateway.discovery_model_capabilities(model_name=name)
        except Exception:
            return {}
        caps = payload.get("capabilities") if isinstance(payload, dict) else None
        result = dict(caps) if isinstance(caps, dict) else {}
        if result:
            with self._cache_lock:
                self._model_capabilities_cache[name] = (time.monotonic(), result)
        return dict(result)

    def execution_capabilities(self, provider: str, model: str) -> Dict[str, Any]:
        """Read-only instance-aware discovery; callers perform network work off the GUI thread."""
        key = (str(provider or "").strip(), str(model or "").strip())
        if not key[1]:
            return {}
        with self._cache_lock:
            epoch = self._cache_epoch
            cached = self._execution_capabilities_cache.get(key)
            if cached is not None and self._cache_fresh(cached[0]):
                return dict(cached[1])
        payload = self.gateway.discovery_model_capabilities(provider=key[0], model_name=key[1])
        result = dict(payload) if isinstance(payload, dict) else {}
        with self._cache_lock:
            if epoch != self._cache_epoch:
                return {}
            self._execution_capabilities_cache[key] = (time.monotonic(), result)
        return result

    def sendable_model_options(self, thinking: Any, speculation: Any) -> Tuple[str, Any]:
        """Send-time guard (the kit's ``resolveSendableModelOptions``, operator rule 2026-11-07):
        the reasoning level and MTP value the model that will serve the run can use, as
        ``(thinking, speculation)`` with "" / None meaning "send nothing".

        Reads that model's capability card only when something is set. A card that cannot be
        read sends no MTP depth (an explicit Off is kept, and so is the reasoning level: unknown
        is not unsupported). This is
        what makes a saved MTP depth harmless with a model that has no MTP (the incident: a
        saved depth sent with an endpoint model was refused on every run). Network work: call
        it off the GUI thread (the worker does)."""
        from .model_options import sendable_model_options
        from .speculation import normalize_speculation

        reasoning = str(thinking or "").strip().lower()
        try:
            wanted = normalize_speculation(speculation)
        except ValueError:
            wanted = None
        if not reasoning and wanted is None:
            return "", None
        payload: Any = None
        try:
            route = self.effective_chat_route()
            model = str(route.get("model") or "").strip()
            if model:
                payload = self.execution_capabilities(str(route.get("provider") or ""), model)
        except Exception:
            payload = None
        if not isinstance(payload, dict) or not payload or payload.get("error"):
            payload = None
        return sendable_model_options(reasoning, wanted, payload)

    def voice_defaults(self) -> Dict[str, Any]:
        """The gateway's default voice engines (``GET /voice/defaults``), as
        Settings → Voice shows them read-only: ``{"tts": {...}, "stt": {...}}``
        on success, ``{"error": str}`` when the gateway could not be asked.
        Cached like the other Settings reads (a failure is not cached)."""
        with self._cache_lock:
            cached = getattr(self, "_voice_defaults_cache", None)
            if cached is not None and cached[1] == self._cache_epoch and self._cache_fresh(cached[0]):
                return json.loads(json.dumps(cached[2]))
            epoch = self._cache_epoch
        try:
            payload = self.gateway.voice_defaults()
        except Exception as exc:
            return {"error": str(exc) or type(exc).__name__}
        result = dict(payload) if isinstance(payload, dict) else {}
        with self._cache_lock:
            if epoch == self._cache_epoch:
                self._voice_defaults_cache = (time.monotonic(), epoch, result)
        return json.loads(json.dumps(result))

    def workspace_policy(self) -> Dict[str, Any]:
        """Settings → Workspace (round 11): both levels as the gateway answers
        them — ``{"account": {"state", "error"}, "session": {"session_id",
        "state", "error"}}``; ``state`` = ``{policy, effective,
        account_default, can_edit}`` or None. The account level is
        ``GET /workspace/policy/me``; the session level is the OPEN chat's
        ``GET /sessions/{id}/workspaces``. The gateway decides everything;
        the page shows it and sends one PUT per change.
        """
        session_id = self.active_session_id
        with self._cache_lock:
            cached = self._workspace_policy_cache
            if (
                cached is not None
                and self._cache_fresh(self._workspace_policy_cache_at)
                and (cached.get("session") or {}).get("session_id") == session_id
            ):
                return json.loads(json.dumps(cached))
            epoch = self._cache_epoch
        from .ui.settings.workspace_chooser import WorkspaceAnswerError, parse_answer

        def _level(fetch) -> Dict[str, Any]:
            try:
                return {"state": parse_answer(fetch()), "error": ""}
            except WorkspaceAnswerError as exc:
                return {"state": None, "error": str(exc)}
            except Exception as exc:
                return {"state": None, "error": self.gateway_service.describe_connection_issue(exc)}

        out: Dict[str, Any] = {"account": _level(lambda: self.gateway.workspace_account_policy("me"))}
        if session_id:
            session = _level(lambda: self.gateway.session_workspaces(session_id))
        else:
            session = {"state": None, "error": "No chat is open."}
        session["session_id"] = session_id
        out["session"] = session
        if out["account"]["state"] and session["state"]:
            self._store_workspace_policy(out, epoch)
        return out

    def _store_workspace_policy(self, out: Dict[str, Any], epoch: int) -> None:
        with self._cache_lock:
            if epoch == self._cache_epoch:
                self._workspace_policy_cache = json.loads(json.dumps(out))
                self._workspace_policy_cache_at = time.monotonic()

    def put_workspace_policy(self, level: str, body: Dict[str, Any], session_id: str = "") -> Dict[str, Any]:
        """ONE PUT for one change: ``level="account"`` → ``PUT
        /workspace/policy/me``; ``level="session"`` → ``PUT
        /sessions/{id}/workspaces`` for that chat. Returns the new state; a
        refusal raises with the gateway's sentence (shown with "Not saved.").
        The cached answer is dropped (a change at the account level moves
        what the chat's "Use my default" means)."""
        from .ui.settings.workspace_chooser import parse_answer

        if level == "account":
            answer = self.gateway.put_workspace_account_policy(dict(body or {}), "me")
        elif level == "session":
            sid = str(session_id or "").strip()
            if not sid:
                raise ValueError("No chat is open.")
            answer = self.gateway.put_session_workspaces(sid, dict(body or {}))
        else:
            raise ValueError(f"unknown workspace level {level!r}")
        state = parse_answer(answer)
        with self._cache_lock:
            self._workspace_policy_cache = None
            self._workspace_policy_cache_at = 0.0
        return state

    def workspace_dry_run(self, workspace: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """An automation's workspaces (round 13, R13.2): the gateway's dry run
        for an unsaved payload (``None`` = "Use my default") → the parsed
        effective answer ``{posture, default_mode, folders, summary,
        gateway_summary}``. A refusal raises with the gateway's sentence."""
        from .ui.settings.workspace_chooser import parse_effective

        return parse_effective(self.gateway.workspace_dry_run(workspace, "me"))

    def effective_chat_route(self) -> Dict[str, str]:
        """Provider/model that will serve the next chat turn and where it comes
        from: the local override when one is saved, else the gateway default."""
        override = self.route_override("output.text") or {}
        if override.get("provider") and override.get("model"):
            return {
                "provider": str(override.get("provider") or ""),
                "model": str(override.get("model") or ""),
                "source": "override",
            }
        try:
            row = self.route_map(stale_ok=True).get("output.text")
        except Exception:
            row = None
        return {
            "provider": str(getattr(row, "provider", "") or ""),
            "model": str(getattr(row, "model", "") or ""),
            "source": "gateway",
        }

    def current_connection(self) -> GatewayConnectionPreferences:
        return self.connection

    def connection_status(self) -> Dict[str, Any]:
        try:
            payload = self.gateway.gateway_me()
        except Exception as exc:
            return {"ok": False, "detail": self.gateway_service.describe_connection_issue(exc)}
        return payload if isinstance(payload, dict) else {"ok": False, "detail": "Gateway returned an invalid status payload."}

    def save_bearer_connection(self, *, base_url: str, auth_token: str) -> None:
        if str(self.connection.auth_mode or "").strip() == "session" and str(self.connection.session_id or "").strip():
            try:
                self.gateway.session_logout()
            except Exception:
                pass
        connection = GatewayConnectionPreferences(
            base_url=self._normalize_base_url(base_url),
            auth_mode="bearer",
            auth_token=str(auth_token or "").strip(),
            user_id=self.connection.user_id,
            remember_session=self.connection.remember_session,
        )
        self._save_connection(connection)

    def login_gateway_session(self, *, base_url: str, user_id: str, token: str, remember: bool = True) -> Dict[str, Any]:
        base_url_s = self._normalize_base_url(base_url)
        client = GatewayClient(GatewayClientConfig(base_url=base_url_s, timeout_s=float(self.gateway.config.timeout_s)))
        payload = client.session_login(user_id=user_id, token=token, remember=remember)
        self._save_connection(
            GatewayConnectionPreferences(
                base_url=base_url_s,
                auth_mode="session",
                auth_token="",
                user_id=str(user_id or "").strip(),
                session_id=str(client.config.session_id or "").strip(),
                csrf_token=str(client.config.csrf_token or "").strip(),
                session_expires_at=str(client.config.session_expires_at or "").strip(),
                remember_session=bool(remember),
            )
        )
        return payload

    def redeem_desktop_handover(self, *, base_url: str, code: str) -> GatewayConnectionPreferences:
        """Trade the console's one-time launch code for a remembered session.

        The code comes from the hand-over file (see
        :meth:`redeem_desktop_handover_file`). It is redeemed once, here, and
        the resulting session is saved to ``gateway_connection.json`` so the app
        never needs the code again. Failures raise
        :class:`DesktopHandoverError` with a sentence the user can act on.
        """
        from abstractassistant.gateway.client import GatewayHttpError

        base_url_s = self._normalize_base_url(base_url or self.connection.base_url)
        client = GatewayClient(GatewayClientConfig(base_url=base_url_s, timeout_s=float(self.gateway.config.timeout_s)))
        try:
            payload = client.redeem_desktop_handover(code)
        except GatewayHttpError as exc:
            raise DesktopHandoverError.from_http(exc) from exc
        except Exception as exc:
            raise DesktopHandoverError(
                f"Could not sign in with the gateway at {base_url_s}: {exc}. "
                + DesktopHandoverError.REMEDY
            ) from exc
        cfg = client.config
        connection = GatewayConnectionPreferences(
            base_url=self._normalize_base_url(cfg.base_url or base_url_s),
            auth_mode="session",
            auth_token="",
            user_id=str(cfg.user_id or payload.get("user_id") or "").strip(),
            session_id=str(cfg.session_id or "").strip(),
            csrf_token=str(cfg.csrf_token or "").strip(),
            session_expires_at=str(cfg.session_expires_at or "").strip(),
            remember_session=True,
        )
        self._save_connection(connection)
        return connection

    def redeem_desktop_handover_file(self, path: str, *, fallback_base_url: str = "") -> "tuple[GatewayConnectionPreferences, str]":
        """Redeem the hand-over FILE the gateway console wrote for this launch.

        Contract A1 (amendment A-3): the code is never on argv or in the
        environment. The gateway writes ``{"schema", "code", "base_url",
        "expires_at"}`` into a 0600 file and passes ``--gateway-handover-file
        <path>``; see :func:`read_desktop_handover_file` for what is accepted.

        Returns ``(connection, notice)``. A hand-over never silently replaces
        another sign-in:

        * a saved session for the SAME gateway AND the SAME user (the file's
          ``user_id``) that still works is kept and the code is not redeemed,
          with no notice (the connection status already shows it);
        * a saved sign-in for another gateway or another user is replaced, its
          session logged out (best effort), and the notice says who is signed
          in now and that the previous user was signed out.
        """
        code, base_url, expires_at, file_user = read_desktop_handover_file(path)
        if _handover_expired(expires_at):
            raise DesktopHandoverError(
                "The sign-in link from the gateway console has expired (links work once, for two minutes). "
                + DesktopHandoverError.REMEDY
            )
        target = self._normalize_base_url(base_url or fallback_base_url or self.connection.base_url)
        previous = self._saved_connection()
        if (
            previous is not None
            and str(previous.auth_mode or "") == "session"
            and str(previous.session_id or "").strip()
            and self._normalize_base_url(previous.base_url) == target
            and str(previous.user_id or "").strip() == file_user
            and self._session_still_works(previous)
        ):
            if previous != self.connection:
                self._save_connection(previous)
            # Nothing to say: the window's connection status already shows the
            # gateway and the signed-in user (QA 2026-10-28 (f): the banner
            # only repeated it).
            return previous, ""
        other_user_session = bool(
            previous is not None
            and str(previous.auth_mode or "") == "session"
            and str(previous.session_id or "").strip()
            and self._normalize_base_url(previous.base_url) == target
            and str(previous.user_id or "").strip() != file_user
        )
        signed_out = False
        if other_user_session:
            # Another user's session on this gateway: sign it out BEFORE the
            # new session exists, so both are never live on this Mac at once.
            signed_out = self._logout_quietly(previous)
        connection = self.redeem_desktop_handover(base_url=target, code=code)
        notice = ""
        if previous is not None and (str(previous.session_id or "").strip() or str(previous.auth_token or "").strip()):
            other_gateway = self._normalize_base_url(previous.base_url) != self._normalize_base_url(connection.base_url)
            other_user = bool(previous.user_id) and previous.user_id != connection.user_id
            if other_gateway or other_user:
                if not other_user_session and str(previous.auth_mode or "") == "session" and str(previous.session_id or "").strip():
                    signed_out = self._logout_quietly(previous)
                was = f"{previous.user_id or 'a previous sign-in'} on {previous.base_url}"
                notice = (
                    f"Signed in as {connection.user_id or 'you'} on {connection.base_url} (was {was}"
                    + ("; that session was signed out" if signed_out else "")
                    + ")."
                )
        return connection, notice

    def _saved_connection(self) -> Optional[GatewayConnectionPreferences]:
        try:
            if self.connection_store.path.exists():
                return self.connection_store.load()
        except Exception:
            return None
        return None

    def _session_client(self, connection: GatewayConnectionPreferences) -> GatewayClient:
        return GatewayClient(
            GatewayClientConfig(
                base_url=self._normalize_base_url(connection.base_url),
                auth_mode="session",
                user_id=str(connection.user_id or ""),
                session_id=str(connection.session_id or ""),
                csrf_token=str(connection.csrf_token or ""),
                session_expires_at=str(connection.session_expires_at or ""),
                timeout_s=min(float(self.gateway.config.timeout_s), 8.0),
            )
        )

    def _session_still_works(self, connection: GatewayConnectionPreferences) -> bool:
        try:
            payload = self._session_client(connection).gateway_me()
        except Exception:
            return False
        return isinstance(payload, dict) and payload.get("ok") is not False

    def _logout_quietly(self, connection: GatewayConnectionPreferences) -> bool:
        try:
            self._session_client(connection).session_logout()
            return True
        except Exception:
            return False

    def logout_gateway_session(self) -> None:
        if str(self.connection.auth_mode or "bearer").strip() == "session" and str(self.connection.session_id or "").strip():
            try:
                self.gateway.session_logout()
            except Exception:
                pass
        self._save_connection(
            GatewayConnectionPreferences(
                base_url=self._normalize_base_url(self.connection.base_url),
                auth_mode=self.connection.auth_mode,
                auth_token="" if self.connection.auth_mode == "session" else self.connection.auth_token,
                user_id=self.connection.user_id,
                remember_session=self.connection.remember_session,
            )
        )

    def list_sessions(self) -> List[Dict[str, str]]:
        return self.llm_manager.list_sessions()

    def session_digests(self) -> List[Dict[str, Any]]:
        """The session list for the switcher: the gateway's sessions as last
        fetched, from the local cache (no network), so it is fast enough to
        call on the GUI thread. `refresh_sessions` updates it."""
        return list(self.llm_manager.session_digests() or [])

    def refresh_sessions(self) -> Dict[str, Any]:
        """Fetch the session list from the gateway (blocking: off the GUI thread)."""
        return dict(self.llm_manager.refresh_sessions_from_gateway() or {})

    def session_list_state(self) -> Dict[str, Any]:
        return dict(self.llm_manager.session_list_state() or {})


    def sync_session_from_gateway(self) -> Dict[str, Any]:
        """Replace the active session's cached transcript with the gateway's
        history (blocking: off the GUI thread)."""
        return dict(self.llm_manager.sync_session_from_gateway() or {})

    def session_problem(self) -> str:
        return str(self.llm_manager.session_problem() or "")


    def load_more_sessions(self) -> Dict[str, Any]:
        """One more page of sessions (blocking: off the GUI thread)."""
        return dict(self.llm_manager.load_more_sessions() or {})

    def switcher_tab(self) -> str:
        return str(self.llm_manager.switcher_tab())

    def set_switcher_tab(self, tab: str) -> None:
        self.llm_manager.set_switcher_tab(tab)

    def switcher_folds(self) -> Dict[str, bool]:
        """The Automations tab's folds (failed / paused / archived -> open), kept across relaunches."""
        return dict(self.llm_manager.switcher_folds())

    def set_switcher_fold(self, kind: str, open_: bool) -> None:
        self.llm_manager.set_switcher_fold(kind, open_)


    def rename_session(self, session_id: str, title: str) -> None:
        self.llm_manager.rename_session(session_id, title)

    def create_session(self) -> str:
        return self.llm_manager.create_new_session()

    def switch_session(self, session_id: str) -> None:
        self.llm_manager.switch_session(session_id)

    def backfill_session_attachments(self) -> int:
        """Restore the active session's attachments from the runtime."""
        backfill = getattr(self.llm_manager, "backfill_attachments_from_gateway", None)
        if not callable(backfill):
            return 0
        try:
            return int(backfill() or 0)
        except Exception:
            return 0

    def session_messages(self) -> List[Dict[str, Any]]:
        return self.llm_manager.session_messages()

    # ------------------------------------------------------------ automations

    def automations_client(self) -> AutomationsClient:
        """Contract-F client over the CURRENT gateway connection."""
        gateway = self.llm_manager.gateway_client()
        if gateway is None:
            raise RuntimeError("Gateway client is not configured")
        return AutomationsClient(gateway)

    def me_events_client(self) -> Optional[MeEventsClient]:
        """The person's event stream over the CURRENT gateway connection (None
        when no gateway is configured). Called at every reconnect."""
        try:
            gateway = self.llm_manager.gateway_client()
        except Exception:
            return None
        return MeEventsClient(gateway) if gateway is not None else None

    def automations_available(self) -> bool:
        """Whether the gateway advertises the Automations API (capabilities
        ``contracts.common.automations.available``). Blocking on a cold cache:
        call it off the GUI thread. Raises when the capabilities could not be
        read, so "unknown" is never shown as "absent"."""
        caps = self.llm_manager.gateway_capabilities(stale_ok=True)
        if caps is None or caps.error:
            raise RuntimeError(f"gateway capabilities unavailable: {getattr(caps, 'error', '') or 'no gateway'}")
        return caps.automations_available()

    def automation_notification_ledger_path(self) -> Path:
        """Where the already-notified attention keys live (per data dir)."""
        return Path(self.llm_manager.data_dir) / "automations_notified.json"

    def last_user_prompt(self) -> str:
        """The active conversation's last user message (the "Schedule this" seed)."""
        for message in reversed(self.session_messages() or []):
            if isinstance(message, dict) and str(message.get("role") or "") == "user":
                meta = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
                if str((meta or {}).get("kind") or "") == "operator_guidance":
                    continue
                text = str(message.get("content") or "").strip()
                if text:
                    return text
        return ""

    def answer_wait(self, *, run_id: str, wait_key: str, kind: str, answer: Any) -> Dict[str, Any]:
        """Answer a pending wait of a run this client did not start (an
        automation occurrence): the same ``resume`` command the live worker
        sends, with the payload the wait's ``kind`` accepts
        (``wait_answer_payload``). Blocking: call it off the GUI thread."""
        return self.gateway.submit_wait_response(
            run_id=run_id, wait_key=wait_key, payload=wait_answer_payload(kind, answer)
        )

    def open_gateway_session(self, session_id: str, *, run_id: str) -> None:
        """Switch to a session the gateway just created (a Discuss session),
        remembering its run so the palette can follow it like any reattach."""
        self.llm_manager.switch_session(session_id)
        self.llm_manager.replace_gateway_messages(
            list(self.llm_manager.session_messages() or []), last_run_id=str(run_id or "").strip() or None
        )

    def route_rows(self) -> List[CapabilityRouteRow]:
        return self.gateway_service.list_capability_routes()

    def route_map(self, *, stale_ok: bool = False) -> Dict[str, CapabilityRouteRow]:
        """Gateway capability defaults by route key.

        ``stale_ok`` serves a recent copy without a round trip (the send path
        runs on the GUI thread and only needs the effective chat route for
        display); settings surfaces call without it to see the live defaults.
        """
        cache = getattr(self, "_route_map_cache", None)
        cache_at = float(getattr(self, "_route_map_cache_at", 0.0) or 0.0)
        if stale_ok and isinstance(cache, dict) and cache and self._cache_fresh(cache_at):
            return dict(cache)
        rows = self.gateway_service.route_map()
        if rows:
            self._route_map_cache = dict(rows)
            self._route_map_cache_at = time.monotonic()
        return rows

    def route_override(self, route_key: str) -> Optional[Dict[str, Any]]:
        """Return the LOCAL override for a capability route, or None.

        These are the assistant's own per-app overrides of the gateway default.
        The gateway's global capability defaults are never read or written here.
        """
        key = str(route_key or "").strip()
        overrides = getattr(self.preferences, "route_overrides", None) or {}
        value = overrides.get(key)
        return dict(value) if isinstance(value, dict) else None

    def save_route_override(
        self,
        *,
        route_key: str,
        provider: str,
        model: str,
        base_url: str = "",
        options: Optional[Dict[str, Any]] = None,
        options_text: str = "",
    ) -> None:
        """Persist a LOCAL override for this app only.

        This never mutates the gateway's global capability default — the
        selection rides each run (chat) or voice call as a per-request override.
        """
        key = str(route_key or "").strip()
        if key not in LOCAL_OVERRIDE_ROUTE_KEYS:
            raise ValueError(f"Route {key!r} cannot be overridden locally by the assistant.")
        provider_s = str(provider or "").strip()
        model_s = str(model or "").strip()
        if not provider_s or not model_s:
            raise ValueError("A local override needs both a provider and a model.")
        parsed_options = dict(options) if isinstance(options, dict) else self._parse_options(options_text)
        entry: Dict[str, Any] = {"provider": provider_s, "model": model_s}
        base_url_s = str(base_url or "").strip()
        if base_url_s:
            entry["base_url"] = base_url_s
        if parsed_options:
            entry["options"] = parsed_options
        overrides = dict(getattr(self.preferences, "route_overrides", None) or {})
        overrides[key] = entry
        self._persist_route_overrides(overrides)

    def clear_route_override(self, *, route_key: str) -> None:
        """Drop the LOCAL override so the gateway default applies again."""
        key = str(route_key or "").strip()
        overrides = dict(getattr(self.preferences, "route_overrides", None) or {})
        if key not in overrides:
            return
        overrides.pop(key, None)
        self._persist_route_overrides(overrides)

    def _persist_route_overrides(self, overrides: Dict[str, Dict[str, Any]]) -> None:
        import dataclasses

        prefs = dataclasses.replace(self.preferences, route_overrides=overrides)
        self.preferences_store.save(prefs)
        self.preferences = prefs
        # Voice overrides are applied by the voice manager reading these prefs;
        # invalidate caches so any capability-derived UI refreshes.
        self.invalidate_caches()
        self._sync_gateway_voice_defaults()

    def provider_choices(self, *, route_key: str, base_url: str = ""):
        return self.gateway_service.provider_choices(route_key=route_key, base_url=base_url)

    def model_choices(self, *, route_key: str, provider: str, base_url: str = ""):
        return self.gateway_service.model_choices(route_key=route_key, provider=provider, base_url=base_url)

    def voice_choices(self, *, provider: str, model: str, base_url: str = ""):
        return self.gateway_service.voice_choices(provider=provider, model=model, base_url=base_url)

    def design_voice(self, *, description: str, name=None, language=None):
        """Create a voice from a description on the gateway (the person's own with user accounts on)."""
        return self.gateway_service.design_voice(description=description, name=name, language=language)

    def clone_voice(self, *, file_path: str, name=None, language=None, reference_text=None, provider=None):
        """Create a voice from a recording on the gateway (`provider`: the cloning engine, none = the gateway's)."""
        return self.gateway_service.clone_voice(
            file_path=file_path, name=name, language=language, reference_text=reference_text, provider=provider
        )

    def supports_tts(self) -> bool:
        return bool(self.voice_manager.supports_tts())

    def supports_stt(self) -> bool:
        return bool(self.voice_manager.supports_stt())

    def refresh_gateway_capabilities(self) -> None:
        get_cached_assistant_capabilities(self.llm_manager.gateway_client(), voice_only=True, force=True)
        self.llm_manager.gateway_capabilities(force=True)
        self._sync_gateway_voice_defaults()

    def refresh_gateway_client(self) -> None:
        self.invalidate_caches()
        self.llm_manager._gateway_client = None  # type: ignore[attr-defined]
        gateway = self.llm_manager.gateway_client()
        if gateway is None:
            raise RuntimeError("Gateway client is not configured")
        self.gateway = gateway
        self.gateway_service = AssistantGatewayService(gateway)
        self.refresh_gateway_capabilities()

    def build_chat_worker(
        self,
        *,
        prompt: str,
        attachments: Optional[List[str]] = None,
        system_prompt_extra: Optional[str] = None,
        append_user_message: bool = True,
    ) -> GatewayWorker:
        workflow = self.current_workflow()
        if workflow is None:
            detail = str(self.workflow_status().error or "No runnable gateway workflow is available.").strip()
            raise RuntimeError(detail)
        text_override = self.route_override("output.text")
        scope = self.run_scope()
        system_prompt = self.system_prompt_for_run(str(system_prompt_extra or ""))
        return GatewayWorker(
            llm_manager=self.llm_manager,
            user_text=prompt,
            attachments=list(attachments or []),
            system_prompt_extra=system_prompt or None,
            allowed_tools=self.allowed_tools_for_run(),
            tool_policy=self.tool_policy_for_run(),
            append_user_message=bool(append_user_message),
            bundle_id=workflow.bundle_id,
            flow_id=workflow.flow_id,
            bundle_version=workflow.bundle_version,
            registry_scope=workflow.registry_scope,
            interface=workflow.interface if workflow.is_gateway_default else "",
            primary_image_artifact=self.latest_image_artifact(),
            provider_override=str((text_override or {}).get("provider") or "") or None,
            model_override=str((text_override or {}).get("model") or "") or None,
            base_url_override=str((text_override or {}).get("base_url") or "") or None,
            media_overrides=self.media_route_overrides() or None,
            thinking=str(scope.get("thinking") or ""),
            speculation=scope.get("speculation"),
            # Applied by the worker, off the GUI thread, right before the run starts.
            model_options_guard=self.sendable_model_options,
            stream=scope.get("stream"),
            workspace_root=str(scope.get("workspace_root") or ""),
            debug=self.debug,
        )

    def media_route_overrides(self) -> Dict[str, Dict[str, Any]]:
        """Local media route overrides ({route_key: {provider, model}}) for
        this app's runs. Voice routes are excluded (they ride the TTS/STT
        calls, not the workflow input); text rides its own dedicated kwargs."""
        out: Dict[str, Dict[str, Any]] = {}
        for route_key in MEDIA_OVERRIDE_INPUT_KEYS:
            override = self.route_override(route_key)
            if isinstance(override, dict) and override.get("provider") and override.get("model"):
                out[route_key] = {
                    "provider": str(override.get("provider") or "").strip(),
                    "model": str(override.get("model") or "").strip(),
                }
        sound = self.route_override("output.sound")
        if isinstance(sound, dict) and sound.get("provider") and sound.get("model"):
            out["output.sound"] = {
                "provider": str(sound.get("provider") or "").strip(),
                "model": str(sound.get("model") or "").strip(),
            }
        return out

    def probe_reattach_candidate(self, *, stale_after_s: float = 600.0) -> Optional[Dict[str, Any]]:
        """Off-thread: decide whether the active session's last run should be
        reattached on launch. Returns {run_id, status, waiting} or None.

        Reattach when the last run is (a) still running/waiting and updated
        within `stale_after_s` (a live run to follow), or (b) terminal but its
        answer never reached the local transcript (recover a run that finished
        while the app was closed). Stale/zombie running runs are skipped so the
        UI is not wedged busy following a dead run.
        """
        run_id = str(self.last_run_id() or "").strip()
        if not run_id:
            return None
        try:
            summary = self.gateway.get_run(run_id=run_id)
        except Exception:
            return None
        if not isinstance(summary, dict):
            return None
        status = str(summary.get("status") or "").strip().lower()
        waiting = summary.get("waiting") if isinstance(summary.get("waiting"), dict) else None
        if status == "waiting":
            # A run parked on the user (approval / ask) does not refresh
            # updated_at while it waits — "quit with a pending approval, come
            # back after lunch" must still reattach, so no staleness gate here.
            return {"run_id": run_id, "status": status, "waiting": waiting}
        if status == "running":
            if self._run_updated_within(summary, stale_after_s):
                return {"run_id": run_id, "status": status, "waiting": waiting}
            return None
        if status in {"completed", "failed", "cancelled"}:
            if not self._session_has_answer_for_run(run_id):
                return {"run_id": run_id, "status": status, "waiting": None}
        return None

    @staticmethod
    def _run_updated_within(summary: Dict[str, Any], stale_after_s: float) -> bool:
        raw = str(summary.get("updated_at") or summary.get("updatedAt") or "").strip()
        if not raw:
            return True  # No timestamp: don't treat as stale.
        try:
            from datetime import datetime, timezone

            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - dt).total_seconds()
            return age <= float(stale_after_s)
        except Exception:
            return True

    def _session_has_answer_for_run(self, run_id: str) -> bool:
        rid = str(run_id or "").strip()
        messages = self.session_messages()
        any_run_stamp = False
        for message in messages:
            if not isinstance(message, dict):
                continue
            if str(message.get("role") or "") != "assistant":
                continue
            if not str(message.get("content") or "").strip():
                continue
            meta = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
            stamp = str((meta or {}).get("run_id") or message.get("run_id") or "").strip()
            if stamp:
                any_run_stamp = True
                if stamp == rid:
                    return True
        # Only assume "seen" when NO assistant message carries a run stamp
        # (a legacy/unstamped transcript). If OTHER runs are stamped but not
        # this one, the answer for this run is genuinely missing → recover it.
        if any_run_stamp:
            return False
        return any(
            isinstance(m, dict)
            and str(m.get("role") or "") == "assistant"
            and str(m.get("content") or "").strip()
            for m in messages
        )

    def build_attach_worker(self, run_id: str) -> GatewayWorker:
        """Build a worker that follows an existing run instead of starting one.

        Reattach needs no workflow-catalog lookup: the entrypoint is only
        resolved on the start path, never on the attach path.
        """
        return GatewayWorker(
            llm_manager=self.llm_manager,
            user_text="",
            attachments=[],
            append_user_message=False,
            bundle_id="",
            flow_id="",
            registry_scope="tenant_catalog",
            attach_run_id=str(run_id or "").strip(),
            debug=self.debug,
        )

    def tool_inventory(self) -> Dict[str, Any]:
        with self._cache_lock:
            if self._tool_inventory_cache is not None and self._cache_fresh(self._tool_inventory_cache_at):
                return self._copy_inventory(self._tool_inventory_cache)
            epoch = self._cache_epoch
        result = self._compute_tool_inventory()
        # Only cache a real inventory (with items); an empty result usually
        # means the discovery call failed and must not be pinned for the TTL.
        if result.get("items"):
            with self._cache_lock:
                if epoch == self._cache_epoch:
                    self._tool_inventory_cache = result
                    self._tool_inventory_cache_at = time.monotonic()
        return self._copy_inventory(result)

    def _compute_tool_inventory(self) -> Dict[str, Any]:
        items: List[Dict[str, str]] = []
        tool_mode = ""
        note = ""
        try:
            payload = self.gateway.discovery_tools()
        except Exception as exc:
            payload = {"items": [], "error": str(exc)}
        raw_items = payload.get("items") if isinstance(payload, dict) else []
        tool_mode = str((payload or {}).get("tool_mode") or "").strip().lower() if isinstance(payload, dict) else ""
        raw_sandbox = (payload or {}).get("command_sandbox") if isinstance(payload, dict) else None
        command_sandbox = dict(raw_sandbox) if isinstance(raw_sandbox, dict) else {}
        error = str((payload or {}).get("error") or "").strip() if isinstance(payload, dict) else ""

        if isinstance(raw_items, list):
            for raw in raw_items:
                if not isinstance(raw, dict):
                    continue
                name = str(raw.get("name") or "").strip()
                if not name:
                    continue
                item: Dict[str, Any] = {
                    "name": name,
                    "description": str(raw.get("description") or "").strip(),
                    "toolset": str(raw.get("toolset") or raw.get("toolset_id") or raw.get("toolsetId") or "").strip().lower(),
                    "when_to_use": str(raw.get("when_to_use") or raw.get("whenToUse") or "").strip(),
                    # The gateway's own availability + risk classification. The
                    # assistant displays these; it never re-derives them.
                    "available": raw.get("enabled") is not False and raw.get("available") is not False,
                    "approval_default": str(raw.get("approval_default") or "").strip().lower(),
                    "risk_tier": str(raw.get("risk_tier") or "").strip().lower(),
                    "tier": str(raw.get("tier") or "").strip(),
                }
                for flag in (
                    "mutating",
                    "destructive_capable",
                    "remote_write_capable",
                    "captures_environment",
                    "comms_send",
                    "standing_effect",
                    "grantable",
                    # The model picks where it reaches (a recipient, a URL): group
                    # Auto leaves it alone (ui-kit tool_plan.ts bulkAutoReaches).
                    "model_controlled_destination",
                ):
                    if isinstance(raw.get(flag), bool):
                        item[flag] = bool(raw.get(flag))
                # Why the gateway does not offer a tool, in its words (gateway
                # tool_catalog.py `why_disabled`). Its `enable_gate` (an
                # environment variable's name) is not words for a person (ADR
                # 0043): without a served reason the row reads "Not offered by
                # the gateway." (the kit falls back to the gate; raised to the kit).
                if item["available"] is False:
                    why = str(raw.get("why_disabled") or "").strip()
                    if why:
                        item["why_disabled"] = why
                if isinstance(raw.get("risk_rank"), int):
                    item["risk_rank"] = int(raw.get("risk_rank"))
                # Process-spawning tools (R12.1): the gateway's command-sandbox
                # state for this tool, shown verbatim on its card.
                if isinstance(raw.get("sandboxed"), bool) and str(raw.get("sandbox") or "").strip():
                    item["sandboxed"] = bool(raw.get("sandboxed"))
                    item["sandbox"] = str(raw.get("sandbox")).strip()
                if isinstance(raw.get("parameters"), dict):
                    item["parameters"] = dict(raw.get("parameters"))
                items.append(item)

        if error:
            note = error

        # The gateway's `approval_default` is the policy of record; the local
        # ToolApprovalPolicy lists are only the fallback for a gateway that
        # predates the field (a thin client must not out-vote its server).
        policy = ToolApprovalPolicy()
        safe = set(policy.auto_approve_tools)
        require = set(policy.require_approval_tools)
        saved = dict(self.preferences.tool_preferences or {})
        enriched: List[Dict[str, Any]] = []
        seen: set[str] = set()
        for item in sorted(items, key=lambda entry: (str(entry.get("toolset") or ""), str(entry.get("name") or ""))):
            name = str(item.get("name") or "").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            gateway_default = str(item.get("approval_default") or "").strip().lower()
            if gateway_default == "auto":
                policy_default = "approve"
            elif gateway_default == "ask":
                policy_default = "ask"
            elif name in require:
                policy_default = "ask"
            elif name in safe:
                policy_default = "approve"
            else:
                policy_default = "ask"
            if saved.get(name) in {"disabled", "approve", "ask"}:
                selected_mode = saved[name]
            else:
                selected_mode = policy_default
            enriched.append(
                {
                    **item,
                    "default_mode": policy_default,
                    "selected_mode": selected_mode,
                    "policy_default": policy_default,
                    "policy_source": "gateway" if gateway_default in {"auto", "ask"} else "local",
                }
            )
        return {"items": enriched, "tool_mode": tool_mode or "", "note": note, "command_sandbox": command_sandbox}

    def tool_inventory_by_name(self) -> Dict[str, Dict[str, Any]]:
        """{tool_name: inventory item} for risk badges on approval cards."""
        out: Dict[str, Dict[str, Any]] = {}
        try:
            inventory = self.tool_inventory()
        except Exception:
            return out
        for item in inventory.get("items") or []:
            if isinstance(item, dict) and str(item.get("name") or "").strip():
                out[str(item.get("name")).strip()] = dict(item)
        return out

    def save_tool_preferences(self, statuses: Dict[str, str]) -> None:
        cleaned = {
            str(name).strip(): str(mode).strip().lower()
            for name, mode in (statuses or {}).items()
            if str(name).strip() and str(mode).strip().lower() in {"disabled", "approve", "ask"}
        }
        self.save_preferences(self._copy_preferences(tool_preferences=cleaned))
        # Saved per-tool modes change the inventory's selected_mode.
        self.invalidate_caches()

    def allowed_tools_for_run(self) -> List[str]:
        inventory = self.tool_inventory()
        out: List[str] = []
        for item in inventory.get("items") or []:
            if not isinstance(item, dict):
                continue
            if str(item.get("selected_mode") or "ask").strip().lower() == "disabled":
                continue
            if item.get("available") is False:
                # Disabled on the gateway: offering it would only produce a
                # refused call. The Tools settings show it as unavailable.
                continue
            name = str(item.get("name") or "").strip()
            if name:
                out.append(name)
        return out

    # Default ceiling for the tier-limited API. The approval menu uses exact
    # session tool selectors instead (grant_session_tools_auto_approval).
    TRUST_MAX_RISK_RANK = 2

    @staticmethod
    def _tool_risk_rank(item: Dict[str, Any]) -> int:
        try:
            from .core.tool_risk import risk_rank

            return int(risk_rank(item))
        except Exception:
            return 0

    def _tool_trustable(self, item: Dict[str, Any], ceiling: int) -> bool:
        """May this chat's grant auto-approve this tool? Only up to the tier
        the grant was made on; a tool with no tier keeps the plain grant."""
        return self._tool_risk_rank(item) <= max(0, int(ceiling))

    def tool_policy_for_run(self) -> Dict[str, List[str]]:
        inventory = self.tool_inventory()
        auto: List[str] = []
        require: List[str] = []
        # Only a LOCAL grant widens the run-start auto list; a server-held
        # grant is applied by the runtime at decision time (and is live for
        # runs already in flight), so the run keeps asking for the rest.
        trust_ceiling = self.session_trust_rank()
        named = self._local_session_tool_names()
        if trust_ceiling and self.session_trust_path() != "local":
            trust_ceiling = 0
        for item in inventory.get("items") or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            mode = str(item.get("selected_mode") or "ask").strip().lower()
            if mode == "disabled" or item.get("available") is False:
                continue
            if mode == "approve" or name in named or (trust_ceiling and self._tool_trustable(item, trust_ceiling)):
                auto.append(name)
            else:
                require.append(name)
        return {
            "auto_approve_tools": auto,
            "require_approval_tools": require,
        }

    # Provenance label the gateway records on the session tool policy.
    SESSION_TOOL_POLICY_CLIENT = "abstractassistant-desktop"

    def session_tool_policy_path(self) -> str:
        """Where a NEW chat-wide grant goes:

        - ``"server"``: the gateway advertises
          ``capabilities.session_tool_policy.supported`` — the grant is the
          gateway's session tool policy; covered calls never produce a wait.
        - ``"local"``: the gateway ANSWERED discovery without the capability
          (an older gateway, or ``supported`` not true) — the explicit
          fallback: the wait arrives and this app answers it.
        - ``"unavailable"``: discovery could not be read (an error or no
          gateway). Nothing is known, so no grant is made at all (never a
          silent local grant in place of the server one).

        The resolved path is kept in ``session_tool_policy_mode`` (its reason
        in ``session_tool_policy_reason``) and logged whenever it changes."""
        try:
            caps = self.llm_manager.gateway_capabilities(stale_ok=True)
        except Exception as exc:  # noqa: BLE001 - "unknown", reported as such
            caps, error = None, f"{type(exc).__name__}: {exc}"
        else:
            error = str(getattr(caps, "error", "") or "") if caps is not None else "no gateway"
        if caps is None or error:
            path, reason = "unavailable", f"gateway capabilities unavailable ({error or 'no answer'})"
        elif caps.session_tool_policy_supported():
            path, reason = "server", ""
        else:
            path, reason = "local", "this gateway does not offer a chat tool policy"
        if path != getattr(self, "session_tool_policy_mode", None):
            if path == "server":
                logger.info("Chat-wide tool approval: gateway session tool policy (server path)")
            elif path == "local":
                logger.warning(
                    "Chat-wide tool approval: LOCAL fallback (%s) — waits are shown and answered by this app",
                    reason,
                )
            else:
                logger.warning("Chat-wide tool approval: %s — no chat-wide grant can be made", reason)
        self.session_tool_policy_mode = path
        self.session_tool_policy_reason = reason
        return path

    def session_trust_path(self, *, session_id: Optional[str] = None) -> str:
        """Which path holds this chat's grant ("server" / "local"), or "" when
        the chat has none."""
        sid = str(session_id or self.active_session_id or "").strip()
        if not self.session_tool_auto_approval_active(session_id=sid):
            return ""
        paths = getattr(self, "_session_trust_path", None) or {}
        return str(paths.get(sid) or "local")

    def _explicit_ask_tools(self) -> List[str]:
        """Tools the person set to Ask BY NAME (a saved per-tool mode, not the
        gateway's default): they keep asking under a chat-wide grant."""
        prefs = getattr(getattr(self, "preferences", None), "tool_preferences", None) or {}
        return sorted(str(name).strip() for name, mode in dict(prefs).items() if str(name).strip() and str(mode).strip().lower() == "ask")[:512]

    def session_tool_policy_grant_body(self, *, max_rank: int) -> Dict[str, Any]:
        """The POST body for "allow all enabled tools in this chat" up to the
        risk rank the person saw (contract v1 §3)."""
        body: Dict[str, Any] = {
            "approve": {"all": True, "max_risk_rank": max(1, min(4, int(max_rank)))},
            "client": self.SESSION_TOOL_POLICY_CLIENT,
        }
        ask = self._explicit_ask_tools()
        if ask:
            body["ask"] = ask
        return body

    def _mirror_session_trust(self, sid: str, rank: int, path: str) -> None:
        self._session_auto_approve_all.add(sid)
        ranks = getattr(self, "_session_trust_rank", None)
        if not isinstance(ranks, dict):
            ranks = {}
            self._session_trust_rank = ranks
        ranks[sid] = max(int(ranks.get(sid, 0)), int(rank))
        paths = getattr(self, "_session_trust_path", None)
        if not isinstance(paths, dict):
            paths = {}
            self._session_trust_path = paths
        paths[sid] = path

    def _forget_session_trust(self, sid: str) -> None:
        self._session_auto_approve_all.discard(sid)
        for attr in ("_session_trust_rank", "_session_trust_path", "_session_trust_tools"):
            table = getattr(self, attr, None)
            if isinstance(table, dict):
                table.pop(sid, None)

    def _local_session_tool_names(self, *, session_id: Optional[str] = None) -> set[str]:
        sid = str(session_id or self.active_session_id or "").strip()
        if self.session_trust_path(session_id=sid) != "local":
            return set()
        return set((getattr(self, "_session_trust_tools", None) or {}).get(sid, ()))

    def grant_session_tools_auto_approval(
        self, tool_names: Optional[List[str]] = None, *, session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Approve named tools, or all currently enabled tools, for this session.

        Expand against the current user selection before writing exact selectors.
        This explicit session choice supersedes saved Ask defaults for these names;
        it never enables a disabled tool or changes a persistent preference.
        """
        sid = str(session_id or self.active_session_id or "").strip()
        if not sid:
            raise ValueError("A session is required to save tool approval")
        enabled = {
            str(row.get("name") or "").strip()
            for row in self.tool_inventory().get("items") or []
            if isinstance(row, dict)
            and row.get("available") is not False
            and row.get("enabled") is not False
            and row.get("selected_mode") != "disabled"
            and str(row.get("name") or "").strip()
        }
        names = sorted(enabled if tool_names is None else set(tool_names))
        if not names or any(name not in enabled for name in names):
            raise ValueError("Session approval requires known, enabled tools")
        if len(names) > 512:
            raise ValueError("Session approval supports at most 512 tools")
        path = self.session_tool_policy_path()
        if path == "unavailable":
            raise RuntimeError(self.session_tool_policy_reason)
        policy = None
        clamped = []
        if path == "server":
            answer = self.gateway.post_session_tool_policy(
                sid,
                {
                    "approve": {"tools": names},
                    "client": self.SESSION_TOOL_POLICY_CLIENT,
                },
            )
            policy = answer.get("policy") if isinstance(answer, dict) else None
            if (
                not isinstance(policy, dict)
                or policy.get("session_id") != sid
                or not isinstance(policy.get("approve"), dict)
            ):
                raise RuntimeError("the gateway did not return this session's tool policy")
            clamped = [dict(c) for c in policy.get("clamped") or [] if isinstance(c, dict)]
            # Existing Gateway deny/ask rules still take precedence after a merge.
            missing = set(names) - set(policy.get("approve") or {})
            reported = {c.get("name") for c in clamped}
            clamped.extend(
                {"name": name, "reason": "not_covered"} for name in sorted(missing - reported)
            )
        rank = self.session_trust_rank(session_id=sid)
        self._mirror_session_trust(sid, rank, path)
        table = getattr(self, "_session_trust_tools", None)
        if not isinstance(table, dict):
            table = self._session_trust_tools = {}
        table.setdefault(sid, set()).update(names)
        return {
            "path": path,
            "session_id": sid,
            "reason": self.session_tool_policy_reason,
            "clamped": clamped,
            "policy": policy,
        }

    def grant_session_tool_auto_approval(
        self, *, session_id: Optional[str] = None, max_rank: Optional[int] = None
    ) -> Dict[str, Any]:
        """Trust this chat's enabled tools up to ``max_rank``.

        The ceiling is the loudest risk tier the user actually saw when they
        granted it: approving a batch of file reads never buys blanket trust
        for a later destructive call, but granting it ON a destructive batch
        does. The approval menu uses grant_session_tools_auto_approval instead,
        so its named/all-enabled choices are not limited by the current batch.

        Server path: POSTs ``{approve: {all, max_risk_rank}, ask, client}`` to
        the gateway's session tool policy; a refusal RAISES (no silent local
        grant). Local path (older gateway): the in-memory grant this app
        answers waits with. Returns ``{path, session_id, max_risk_rank,
        clamped, policy}`` — ``clamped`` lists what the gateway dropped.
        """
        sid = str(session_id or self.active_session_id or "").strip()
        if not sid:
            return {"path": "", "session_id": "", "max_risk_rank": 0, "clamped": [], "policy": None}
        wanted = self.TRUST_MAX_RISK_RANK if max_rank is None else int(max_rank)
        wanted = max(1, min(4, wanted))
        # A grant never narrows: "allow all" on a quieter batch later keeps
        # the wider rank this chat already has (the gateway's POST merges the
        # same way), so the body always matches the local mirror.
        wanted = max(wanted, self.session_trust_rank(session_id=sid))
        path = self.session_tool_policy_path()
        if path == "unavailable":
            raise RuntimeError(self.session_tool_policy_reason)
        policy: Optional[Dict[str, Any]] = None
        clamped: List[Dict[str, Any]] = []
        if path == "server":
            answer = self.gateway.post_session_tool_policy(sid, self.session_tool_policy_grant_body(max_rank=wanted))
            policy = answer.get("policy") if isinstance(answer, dict) else None
            if not isinstance(policy, dict):
                raise RuntimeError("the gateway did not return the chat's tool policy")
            clamped = [dict(c) for c in (policy.get("clamped") or []) if isinstance(c, dict)]
            logger.info(
                "Chat-wide tool approval saved on the gateway for %s (revision %s, max_risk_rank %s, %d tools)",
                sid,
                policy.get("revision"),
                wanted,
                len(policy.get("approve") or {}),
            )
            if clamped:
                logger.warning("The gateway did not cover %d requested tool selector(s) for %s: %s", len(clamped), sid, clamped)
        self._mirror_session_trust(sid, wanted, path)
        return {
            "path": path,
            "reason": self.session_tool_policy_reason,
            "session_id": sid,
            "max_risk_rank": wanted,
            "clamped": clamped,
            "policy": policy,
        }

    def revoke_session_tool_auto_approval(self, *, session_id: Optional[str] = None) -> None:
        """Remove this chat's temporary grant; keep saved tool defaults intact.
        A server-held grant is reset with DELETE first; a refusal raises and
        the grant stays shown (it is still in force on the gateway)."""
        sid = str(session_id or self.active_session_id or "").strip()
        if sid and self.session_trust_path(session_id=sid) == "server":
            self.gateway.delete_session_tool_policy(sid)
            logger.info("Chat-wide tool approval reset on the gateway for %s", sid)
        self._forget_session_trust(sid)

    def sync_session_tool_policy(self, *, session_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Mirror the gateway's stored policy for this chat into the local
        grant state, so a grant made before a restart (or by this account in
        another session of the app) is shown and can be reset. Blocking (one
        GET): call it off the GUI thread. Returns the stored policy (None when
        the chat has none, or on the local path)."""
        sid = str(session_id or self.active_session_id or "").strip()
        if not sid or self.session_tool_policy_path() != "server":
            return None
        answer = self.gateway.get_session_tool_policy(sid)
        policy = answer.get("policy") if isinstance(answer, dict) else None
        if isinstance(policy, dict) and policy.get("approve"):
            request = policy.get("request") if isinstance(policy.get("request"), dict) else {}
            approve = request.get("approve") if isinstance(request.get("approve"), dict) else {}
            try:
                rank = int(approve.get("max_risk_rank") or 4) if approve.get("all") else 0
            except Exception:
                rank = 4
            self._mirror_session_trust(sid, max(0, min(4, rank)), "server")
            return policy
        if self.session_trust_path(session_id=sid) == "server":
            self._forget_session_trust(sid)
        return policy if isinstance(policy, dict) else None

    def session_tool_auto_approval_active(self, *, session_id: Optional[str] = None) -> bool:
        sid = str(session_id or self.active_session_id or "").strip()
        return bool(sid and sid in self._session_auto_approve_all)

    def session_trust_rank(self, *, session_id: Optional[str] = None) -> int:
        """How far this chat's blanket grant reaches (0 when there is none)."""
        if not self.session_tool_auto_approval_active(session_id=session_id):
            return 0
        sid = str(session_id or self.active_session_id or "").strip()
        ranks = getattr(self, "_session_trust_rank", None)
        if isinstance(ranks, dict) and sid in ranks:
            return int(ranks[sid])
        return int(self.TRUST_MAX_RISK_RANK)

    def should_auto_approve_tool_batch(self, tool_calls: Any, *, session_id: Optional[str] = None) -> bool:
        """A per-chat trust grant auto-approves a batch only when every call is
        an enabled tool the grant may cover: a tool set to Auto by name, or one
        at or below the tier the grant was made on. A batch louder than the
        grant still asks.

        LOCAL fallback only: when the grant is held by the gateway's session
        tool policy, the runtime never emits a wait for a covered call, so a
        wait that does arrive is a genuine question and is shown."""
        if self.session_trust_path(session_id=session_id) != "local":
            return False
        ceiling = self.session_trust_rank(session_id=session_id)
        named = self._local_session_tool_names(session_id=session_id)
        if not ceiling and not named:
            return False
        if not isinstance(tool_calls, list) or not tool_calls:
            return False
        inventory = self.tool_inventory()
        by_name: Dict[str, Dict[str, Any]] = {}
        for item in inventory.get("items") or []:
            if isinstance(item, dict) and str(item.get("name") or "").strip():
                by_name[str(item.get("name")).strip()] = item
        if not by_name:
            return False
        for call in tool_calls:
            if not isinstance(call, dict):
                return False
            name = str(call.get("name") or "").strip()
            item = by_name.get(name)
            if not name or item is None:
                return False
            mode = str(item.get("selected_mode") or "ask").strip().lower()
            if mode == "disabled" or item.get("available") is False:
                return False
            if mode != "approve" and name not in named and not (ceiling and self._tool_trustable(item, ceiling)):
                return False
        return True

    def latest_image_artifact(self) -> Optional[Dict[str, Any]]:
        for message in reversed(self.session_messages()):
            if not isinstance(message, dict):
                continue
            metadata = message.get("metadata")
            if not isinstance(metadata, dict):
                continue
            for key in ("image_artifact", "artifact", "media_artifact"):
                candidate = metadata.get(key)
                if not isinstance(candidate, dict) or not str(candidate.get("$artifact") or "").strip():
                    continue
                if key == "image_artifact" or self._artifact_is_image(candidate):
                    return dict(candidate)
            generated_media = metadata.get("generated_media")
            if isinstance(generated_media, dict):
                candidate = generated_media.get("image_artifact")
                if isinstance(candidate, dict) and str(candidate.get("$artifact") or "").strip():
                    return dict(candidate)
        return None

    def download_artifact(self, *, run_id: str, artifact: Dict[str, Any]) -> Path:
        local_path = str(artifact.get("local_path") or artifact.get("path") or "").strip()
        if local_path:
            candidate = Path(local_path).expanduser()
            if candidate.exists():
                return candidate

        artifact_id = str(artifact.get("$artifact") or artifact.get("artifact_id") or "").strip()
        if not artifact_id:
            if local_path:
                # An attachment the user picked from disk with no gateway copy:
                # there is nothing to download, the file itself is gone (a
                # screenshot dragged out of the macOS screenshot UI lives in a
                # temp folder macOS empties).
                raise FileNotFoundError(f"{Path(local_path).name} is no longer on disk")
            raise ValueError("artifact_id is required")
        # The artifact download route is scoped to the run that OWNS the
        # artifact. An uploaded attachment belongs to the session's own upload
        # run, not to the chat run that carried it, so its recorded run_id wins.
        rid = str(artifact.get("run_id") or run_id or "").strip()
        if not rid:
            raise ValueError("run_id is required")

        downloads_dir = Path(self.llm_manager.data_dir) / "downloads"
        downloads_dir.mkdir(parents=True, exist_ok=True)
        filename = self._artifact_cache_filename(artifact_id=artifact_id, artifact=artifact)
        path = downloads_dir / filename
        try:
            if path.exists() and path.stat().st_size > 0 and path.suffix:
                return path
        except Exception:
            pass

        raw, content_type = self.gateway.download_run_artifact_content(
            run_id=rid,
            artifact_id=artifact_id,
            max_bytes=50_000_000,
            timeout_s=300.0,
        )
        resolved = downloads_dir / self._artifact_cache_filename(
            artifact_id=artifact_id,
            artifact=artifact,
            content_type_override=str(content_type or "").strip(),
        )
        resolved.write_bytes(raw)
        if resolved != path and path.exists():
            try:
                path.unlink()
            except Exception:
                pass
        return resolved

    def append_user_message(self, content: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Append the user's turn; returns its message_id so a turn whose run
        never started can be withdrawn again."""
        result = self.llm_manager.append_message(role="user", content=content, metadata=metadata)
        return str(result or "")

    def merge_message_metadata(self, message_id: str, metadata: Dict[str, Any]) -> bool:
        merger = getattr(self.llm_manager, "merge_message_metadata", None)
        if not callable(merger):
            return False
        try:
            return bool(merger(message_id, metadata))
        except Exception:
            return False

    def remove_message(self, message_id: str) -> bool:
        remover = getattr(self.llm_manager, "remove_message", None)
        if not callable(remover):
            return False
        try:
            return bool(remover(message_id))
        except Exception:
            return False

    def last_run_id(self) -> Optional[str]:
        return self.llm_manager.get_last_run_id()

    def cancel_run(self, run_id: str) -> bool:
        """Submit a durable, tree-wide gateway cancel for the given run.

        Returns True when the command was accepted. The follower is stopped
        separately by interrupting the worker thread.
        """
        rid = str(run_id or "").strip()
        if not rid:
            return False
        try:
            self.gateway.submit_command(
                command={
                    "command_id": f"cancel_{int(time.time() * 1000)}",
                    "run_id": rid,
                    "type": "cancel",
                    "payload": {},
                    "client_id": "abstractassistant",
                }
            )
            return True
        except Exception as exc:
            warnings.warn(f"#FALLBACK: failed to cancel run via gateway: {exc}")
            return False

    def pause_run(self, run_id: str) -> bool:
        """Submit a durable, tree-wide gateway pause for the given run.

        Takes effect at the run's next step boundary (an in-flight LLM/tool
        call finishes first). Returns True when the command was accepted.
        """
        rid = str(run_id or "").strip()
        if not rid:
            return False
        try:
            self.gateway.submit_command(
                command={
                    "command_id": f"pause_{int(time.time() * 1000)}",
                    "run_id": rid,
                    "type": "pause",
                    "payload": {"reason": "Paused by user"},
                    "client_id": "abstractassistant",
                }
            )
            return True
        except Exception as exc:
            warnings.warn(f"#FALLBACK: failed to pause run via gateway: {exc}")
            return False

    def resume_run(self, run_id: str) -> bool:
        """Resume a previously paused run (tree-wide)."""
        rid = str(run_id or "").strip()
        if not rid:
            return False
        try:
            self.gateway.submit_command(
                command={
                    "command_id": f"resume_{int(time.time() * 1000)}",
                    "run_id": rid,
                    "type": "resume",
                    "payload": {},
                    "client_id": "abstractassistant",
                }
            )
            return True
        except Exception as exc:
            warnings.warn(f"#FALLBACK: failed to resume run via gateway: {exc}")
            return False

    def inject_guidance(self, run_id: str, guidance: str) -> bool:
        """Steer a running agent without cancelling it.

        The guidance lands in the durable inbox of the run (and its
        descendants) and folds into the agent's next reasoning cycle as a
        durable transcript message. Returns True when the command was accepted.
        """
        rid = str(run_id or "").strip()
        text = str(guidance or "").strip()
        if not rid or not text:
            return False
        try:
            self.gateway.submit_command(
                command={
                    "command_id": f"steer_{int(time.time() * 1000)}",
                    "run_id": rid,
                    "type": "inject_guidance",
                    "payload": {"guidance": text},
                    "client_id": "abstractassistant",
                }
            )
            return True
        except Exception as exc:
            warnings.warn(f"#FALLBACK: failed to inject guidance via gateway: {exc}")
            return False

    @staticmethod
    def _message_run_id_candidates(message: Dict[str, Any]) -> List[str]:
        if not isinstance(message, dict):
            return []
        metadata = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
        stats = metadata.get("_assistant_stats") if isinstance(metadata.get("_assistant_stats"), dict) else {}
        repl = metadata.get("_repl") if isinstance(metadata.get("_repl"), dict) else {}
        repl_stats = repl.get("stats") if isinstance(repl.get("stats"), dict) else {}
        candidates = [
            message.get("run_id"),
            metadata.get("run_id"),
            stats.get("run_id"),
            repl.get("run_id"),
            repl_stats.get("run_id"),
            metadata.get("sub_run_id"),
            stats.get("sub_run_id"),
            repl.get("sub_run_id"),
            repl_stats.get("sub_run_id"),
        ]
        out: List[str] = []
        for candidate in candidates:
            rid = str(candidate or "").strip()
            if rid and rid not in out:
                out.append(rid)
        return out

    def tool_call_details_for_run(self, *, run_id: str, include_subruns: bool = True) -> List[Dict[str, Any]]:
        root = str(run_id or "").strip()
        if not root:
            raise ValueError("run_id is required")
        pending: List[str] = [root]
        seen_runs: set[str] = set()
        seen_calls: set[str] = set()
        out: List[Dict[str, Any]] = []

        while pending:
            rid = pending.pop(0)
            if not rid or rid in seen_runs:
                continue
            seen_runs.add(rid)
            after = 0
            while True:
                page = self.gateway.get_ledger(run_id=rid, after=after, limit=2000)
                items = page.get("items") if isinstance(page, dict) else []
                if not isinstance(items, list) or not items:
                    break
                if include_subruns:
                    for item in items:
                        record = ledger_record_from_item(item)
                        for sub_run_id in extract_sub_run_ids_from_record(record):
                            if sub_run_id not in seen_runs and sub_run_id not in pending:
                                pending.append(sub_run_id)

                for call in extract_tool_call_details_from_ledger_items(items, run_id=rid):
                    # Dedupe guards against an overlapping ledger page, so it keys on
                    # the call's UNIQUE identity. It used to key on `call_id`, the
                    # model's per-response number: three calls all numbered "0" were
                    # "duplicates", and the dialog listed one tool under "tools : 3".
                    key = str(call.get("call_uid") or "").strip() or f"{rid}:{len(out)}:{call.get('name')}"
                    if key in seen_calls:
                        continue
                    seen_calls.add(key)
                    out.append(call)

                next_after_raw = page.get("next_after") if isinstance(page, dict) else None
                try:
                    next_after = int(next_after_raw)
                except Exception:
                    next_after = after + len(items)
                if next_after <= after:
                    next_after = after + len(items)
                if next_after <= after:
                    break
                after = next_after
        return out

    def tool_call_details_for_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        metadata = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
        run_ids = self._message_run_id_candidates(message)
        scratchpad_calls = extract_tool_call_details_from_scratchpad(
            metadata.get("scratchpad"),
            run_id=run_ids[0] if run_ids else "",
        )

        errors: List[str] = []
        if run_ids:
            for run_id in run_ids:
                try:
                    calls = self.tool_call_details_for_run(run_id=run_id, include_subruns=True)
                except Exception as exc:
                    errors.append(f"{run_id}: {exc}")
                    continue
                if calls:
                    return {"tool_calls": calls, "source": "ledger", "run_ids": [run_id], "error": ""}
        elif not scratchpad_calls:
            return {"tool_calls": [], "source": "missing_run_id", "run_ids": [], "error": "No run_id is attached to this message."}

        if scratchpad_calls:
            return {
                "tool_calls": scratchpad_calls,
                "source": "scratchpad",
                "run_ids": run_ids,
                "error": "; ".join(errors),
            }
        return {"tool_calls": [], "source": "ledger", "run_ids": run_ids, "error": "; ".join(errors)}

    def submission_plan(self, *, prompt: str, attachments: Optional[List[str]] = None) -> Dict[str, Any]:
        workflow = self.current_workflow()
        plan: Dict[str, Any] = {
            "path": "workflow_chat",
            "mode": "assistant",
            "reason": "All assistant turns run through the published gateway workflow.",
            "needs_tools": False,
            "system_prompt_extra": "",
            "ready": workflow is not None,
            "detail": "",
        }
        if workflow is None:
            plan["detail"] = str(self.workflow_status().error or "No runnable assistant workflow is available.").strip()
        return plan

    def parse_options(self, options_text: str) -> Dict[str, Any]:
        return self._parse_options(options_text)

    def _load_connection_preferences(self) -> GatewayConnectionPreferences:
        """The connection by the documented order (config.py, docs/api.md):
        the launch's URL (`--gateway-url` or its env alias), else the saved
        sign-in, else `default_gateway_url()` -- consulted only in that last
        case, so a failing gateway rule cannot block a launch that names its
        gateway or a saved sign-in."""
        gateway = getattr(self.config, "gateway", None)
        # Tier 1: `config.gateway.url` is non-empty only when the launch named a URL.
        launch_url = str(getattr(gateway, "url", "") or "").strip().rstrip("/")
        runtime = GatewayConnectionPreferences(
            base_url=launch_url,
            auth_mode=str(getattr(gateway, "auth_mode", "bearer") or "bearer").strip() or "bearer",
            auth_token=str(getattr(gateway, "auth_token", "") or "").strip(),
            user_id=str(getattr(gateway, "user_id", "") or "").strip(),
            session_id=str(getattr(gateway, "session_id", "") or "").strip(),
            csrf_token=str(getattr(gateway, "csrf_token", "") or "").strip(),
            session_expires_at=str(getattr(gateway, "session_expires_at", "") or "").strip(),
        )
        if not self.connection_store.path.exists():
            return dataclasses.replace(runtime, base_url=launch_url or default_gateway_url())

        stored = self.connection_store.load()
        runtime_has_auth = any(
            (
                runtime.auth_token,
                runtime.session_id,
                runtime.csrf_token,
                runtime.user_id,
            )
        )
        if not (runtime_has_auth or launch_url):
            return self._saved_sign_in_connection(stored)
        if not runtime_has_auth and launch_url == str(stored.base_url or "").rstrip("/"):
            # `--gateway-url <url>` alone (how the gateway console launches us)
            # names the gateway we already have a saved sign-in for: keep it.
            return stored
        # Credentials from the launch: its URL, else the saved sign-in's, else the rule.
        base_url = launch_url or str(stored.base_url or "").rstrip("/") or default_gateway_url()

        if runtime.auth_mode == "session":
            return GatewayConnectionPreferences(
                base_url=base_url,
                auth_mode="session",
                auth_token="",
                user_id=runtime.user_id,
                session_id=runtime.session_id,
                csrf_token=runtime.csrf_token,
                session_expires_at=runtime.session_expires_at,
                remember_session=stored.remember_session,
            )

        return GatewayConnectionPreferences(
            base_url=base_url,
            auth_mode="bearer",
            auth_token=runtime.auth_token,
            user_id=stored.user_id,
            session_id="",
            csrf_token="",
            session_expires_at="",
            remember_session=stored.remember_session,
        )

    def _saved_sign_in_connection(self, stored: GatewayConnectionPreferences) -> GatewayConnectionPreferences:
        """Tier 2. A saved file naming no gateway takes the rule's URL, and a sign-in
        saved against the built-in 127.0.0.1:8080 follows this computer's gateway
        when the rule finds it elsewhere (the installer moves it off a busy 8080);
        any other saved URL is kept as chosen."""
        saved_url = str(stored.base_url or "").rstrip("/")
        if not saved_url or saved_url == BUILTIN_GATEWAY_URL:
            return dataclasses.replace(stored, base_url=default_gateway_url())
        return stored

    def _save_connection(self, connection: GatewayConnectionPreferences) -> None:
        self.connection = connection
        self.connection_store.save(connection)
        self._apply_connection_to_config(connection)
        self.invalidate_caches()
        self.refresh_gateway_client()

    def _apply_connection_to_config(self, connection: GatewayConnectionPreferences) -> None:
        gateway = getattr(self.config, "gateway", None)
        if gateway is None:
            return
        gateway.url = self._normalize_base_url(connection.base_url)
        gateway.auth_mode = str(connection.auth_mode or "bearer").strip() or "bearer"
        gateway.auth_token = str(connection.auth_token or "").strip()
        gateway.user_id = str(connection.user_id or "").strip()
        gateway.session_id = str(connection.session_id or "").strip()
        gateway.csrf_token = str(connection.csrf_token or "").strip()
        gateway.session_expires_at = str(connection.session_expires_at or "").strip()

    def _workflow_selection_from_option(self, option: WorkflowOption, *, source: str = "") -> WorkflowSelection:
        return WorkflowSelection(
            bundle_id=option.bundle_id,
            flow_id=option.flow_id,
            bundle_version=option.bundle_version,
            registry_scope=option.registry_scope,
            interface=ASSISTANT_INTERFACE,
            label=str(getattr(option, "label", "") or ""),
            source=source,
        )

    def _artifact_is_image(self, artifact: Dict[str, Any]) -> bool:
        content_type = str(artifact.get("content_type") or "").strip().lower()
        modality = str(artifact.get("modality") or "").strip().lower()
        return content_type.startswith("image/") or modality == "image"

    def _artifact_cache_filename(self, *, artifact_id: str, artifact: Dict[str, Any], content_type_override: str = "") -> str:
        raw_name = str(artifact.get("filename") or "").strip()
        content_type = str(content_type_override or artifact.get("content_type") or "").strip().lower()
        safe_id = re.sub(r"[^A-Za-z0-9._-]+", "_", str(artifact_id or "").strip())[:24] or "artifact"

        suffix = Path(raw_name).suffix if raw_name else ""
        if not suffix and content_type:
            guessed = mimetypes.guess_extension(content_type, strict=False)
            if not guessed:
                guessed = {
                    "audio/wav": ".wav",
                    "audio/x-wav": ".wav",
                    "audio/mpeg": ".mp3",
                    "audio/mp3": ".mp3",
                    "audio/mp4": ".m4a",
                    "audio/x-m4a": ".m4a",
                    "audio/flac": ".flac",
                    "audio/ogg": ".ogg",
                    "video/mp4": ".mp4",
                    "video/quicktime": ".mov",
                    "image/jpeg": ".jpg",
                    "image/png": ".png",
                    "image/webp": ".webp",
                }.get(content_type)
            if guessed:
                suffix = guessed

        stem = Path(raw_name).stem if raw_name else safe_id
        safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "artifact"
        safe_suffix = re.sub(r"[^A-Za-z0-9.]+", "", suffix or "")
        if safe_suffix and not safe_suffix.startswith("."):
            safe_suffix = f".{safe_suffix}"
        return f"{safe_id}-{safe_stem}{safe_suffix}"

    def _sync_gateway_voice_defaults(self) -> None:
        """Apply the LOCAL voice/STT overrides onto the voice manager.

        Only a local override is pushed as an explicit provider/model/voice; an
        empty value means "let the gateway default resolve" (the voice manager
        already falls back to gateway capabilities when these are blank). We
        never read the gateway's global default here and pin it as if it were
        the user's choice — that would freeze a moving default and mask offline
        breakage.
        """
        tts_override = self.route_override("output.voice") or {}
        stt_override = self.route_override("input.voice") or {}
        tts_provider = str(tts_override.get("provider") or "").strip()
        tts_model = str(tts_override.get("model") or "").strip()
        tts_options = tts_override.get("options") if isinstance(tts_override.get("options"), dict) else {}
        # `options.voice` (what Settings saves) travels as the request's
        # `voice`: the gateway resolves it as a stored clone OR an engine
        # profile (abstractvoice api.md: "voice: base voice/profile id or
        # cloned voice id"). Sending it as `profile` broke every clone: a
        # Qwen3-TTS Base clone sent as a profile is refused before any audio
        # ("model type 'base' is a cloning checkpoint"), and the stream lane's
        # unpinned retry then read the reply in the gateway's default voice
        # (operator QA 2026-10-28: supertonic instead of hal9000-qwen2).
        # Only an explicit `options.profile` is sent as a profile.
        voice_id = str(tts_options.get("voice") or "").strip()
        profile_id = str(tts_options.get("profile") or "").strip()
        setattr(self.llm_manager, "current_tts_provider", tts_provider)
        setattr(self.llm_manager, "current_tts_model", tts_model)
        setattr(self.llm_manager, "current_tts_voice", voice_id or profile_id)
        setattr(self.llm_manager, "current_tts_voice_mode", "voice" if voice_id else "profile")
        # Both may be set (options edited by hand): the profile still travels.
        setattr(self.llm_manager, "current_tts_profile", profile_id)
        setattr(self.llm_manager, "current_stt_model", str(stt_override.get("model") or "").strip())
        setattr(self.llm_manager, "current_stt_provider", str(stt_override.get("provider") or "").strip())

    def _normalize_base_url(self, value: str) -> str:
        return str(value or "").strip().rstrip("/") or default_gateway_url()

    def _parse_options(self, options_text: str) -> Dict[str, Any]:
        text = str(options_text or "").strip()
        if not text:
            return {}
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("Options must be a JSON object")
        return parsed
