"""
Gateway HTTP client for AbstractAssistant (thin-client mode).

This mirrors the `abstractcode/web` GatewayClient and exposes the same API
surface so the tray UI can drive runs via the gateway control plane.
"""

from __future__ import annotations

from dataclasses import dataclass
from http.cookies import SimpleCookie
import json
import mimetypes
import os
import socket
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import quote, urlencode
import urllib.error
import urllib.parse
import urllib.request
import urllib.response
import warnings

from .sse_parser import SseParser
from .types import LedgerStreamEvent
from .live_deltas import LIVE_EVENTS as LIVE_DELTA_EVENTS


@dataclass(frozen=True)
class GatewayClientConfig:
    """Configuration for gateway HTTP client."""

    base_url: str
    auth_token: str = ""
    auth_mode: str = "bearer"
    user_id: str = ""
    session_id: str = ""
    csrf_token: str = ""
    session_expires_at: str = ""
    timeout_s: float = 30.0


class GatewayHttpError(RuntimeError):
    """HTTP error returned by the gateway."""

    def __init__(self, message: str, *, status: int, retry_after_s: Optional[float] = None, body_text: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.retry_after_s = retry_after_s
        self.body_text = body_text


class GatewayCodedError(GatewayHttpError):
    """A gateway refusal with its own `code` (the `{detail, code}` body or the
    `X-Gateway-Error-Code` header; "" without one) and its own sentence (`detail`).

    Clients branch on `status` + `code`, never on the sentence (the `@entity` mention door:
    409 `in_another_conversation`, 404 `entity_not_found`, 503 `entity_cannot_answer`, 422
    `repeat_of_unknown`; an uncoded 404/405 is a gateway without the route)."""

    def __init__(
        self,
        message: str,
        *,
        status: int,
        code: str = "",
        detail: str = "",
        retry_after_s: Optional[float] = None,
        body_text: str = "",
    ) -> None:
        super().__init__(message, status=status, retry_after_s=retry_after_s, body_text=body_text)
        self.code = str(code or "").strip()
        self.detail = str(detail or "").strip()


#: An `@entity` mention is a model turn of the entity (through its visit door): the gateway bounds
#: it; this only stops a request that never returns.
MENTION_TIMEOUT_S = 600.0


def _coded_error(e: urllib.error.HTTPError, *, label: str) -> GatewayCodedError:
    """The gateway's refusal as a GatewayCodedError: `code` from the header, else the body's `code`;
    `detail` = the body's sentence (`detail` string, or `detail.message`), else its text."""
    status = int(getattr(e, "code", 0) or 0)
    headers = {str(k).lower(): str(v) for k, v in dict(e.headers or {}).items()}
    code = headers.get("x-gateway-error-code", "").strip()
    try:
        raw = e.read() or b""
    except Exception:
        raw = b""
    text = _decode_bytes(raw, label=label).strip()
    detail = ""
    if text.startswith("{"):
        try:
            body = json.loads(text)
        except Exception:
            body = None
        if isinstance(body, dict):
            d = body.get("detail")
            if isinstance(d, str):
                detail = d.strip()
            elif isinstance(d, dict):
                detail = str(d.get("message") or d.get("detail") or json.dumps(d)).strip()
                code = code or str(d.get("reason_code") or "").strip()
            elif isinstance(body.get("message"), str):
                detail = str(body.get("message")).strip()
            if not code and isinstance(body.get("code"), str):
                code = str(body.get("code")).strip()
    if not detail:
        detail = text
    return GatewayCodedError(
        f"{label}: {detail or f'HTTP {status}'}",
        status=status,
        code=code,
        detail=detail,
        retry_after_s=_retry_after_s(dict(e.headers or {})),
        body_text=detail,
    )


# Contract A1 (missions 2026-09-25, amendment A-3): the gateway console launches
# the desktop app with `--gateway-url <url> --gateway-handover-file <path>`; the
# app reads + deletes that file and trades its code here, on loopback, for a
# remembered session.
DESKTOP_HANDOVER_PATH = "/api/gateway/apps/desktop-handover"


class GatewayStreamIdle(RuntimeError):
    """SSE ledger stream idle timeout (client reconnect)."""


def _join(base_url: str, path: str) -> str:
    base = str(base_url or "").strip().rstrip("/")
    if not base:
        raise ValueError("Gateway base_url is required")
    p = str(path or "").strip()
    if not p.startswith("/"):
        p = "/" + p
    return f"{base}{p}"


def _auth_headers(token: str | None) -> Dict[str, str]:
    t = str(token or "").strip()
    return {"Authorization": f"Bearer {t}"} if t else {}


def _retry_after_s(headers: Dict[str, str]) -> Optional[float]:
    lowered = {str(k).lower(): str(v) for k, v in headers.items()}
    ra = lowered.get("retry-after")
    if not ra:
        return None
    try:
        n = float(ra)
    except Exception:
        return None
    return n if n > 0 else None


def _runner_warning(out: Dict[str, Any]) -> Optional[str]:
    """`runner_warning` of a `POST runs/start` answer (gateways that send none: None)."""
    text = out.get("runner_warning") if isinstance(out, dict) else None
    return text.strip() if isinstance(text, str) and text.strip() else None


def _decode_bytes(raw: bytes, *, label: str) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        warnings.warn(f"#FALLBACK: {label} response was not utf-8; decoding with replacement")
        return raw.decode("utf-8", errors="replace")


def _parse_json(text: str, *, label: str) -> Dict[str, Any]:
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except Exception:
        warnings.warn(f"#FALLBACK: {label} response was not JSON; returning empty object")
        return {}


def _read_error(resp: urllib.response.addinfourl, *, label: str) -> str:
    try:
        raw = resp.read() or b""
    except Exception:
        return label
    text = _decode_bytes(raw, label=label).strip()
    if not text:
        return label
    if text.startswith("{") or text.startswith("["):
        parsed = _parse_json(text, label=label)
        if isinstance(parsed, dict):
            detail = parsed.get("detail") or parsed.get("error") or parsed.get("message")
            if isinstance(detail, str) and detail.strip():
                return detail.strip()
            return json.dumps(parsed)
    return text


def _request_json(
    *,
    method: str,
    url: str,
    headers: Dict[str, str],
    body: Optional[Dict[str, Any]] = None,
    timeout_s: float,
    label: str,
) -> Dict[str, Any]:
    data = None
    h = dict(headers)
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method.upper(), headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            raw = resp.read() or b""
            text = _decode_bytes(raw, label=label)
            if not text.strip():
                return {}
            return _parse_json(text, label=label)
    except urllib.error.HTTPError as e:
        body_text = _read_error(e, label=label)
        raise GatewayHttpError(f"{label}: {body_text}", status=int(getattr(e, "code", 0) or 0), retry_after_s=_retry_after_s(dict(e.headers)), body_text=body_text)


def _apply_optional_fields(body: Dict[str, Any], optional: Dict[str, Any]) -> None:
    for key, value in optional.items():
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        body[key] = value


def _merge_media_options(body: Dict[str, Any], options: Optional[Dict[str, Any]], *, allowed_keys: Tuple[str, ...]) -> None:
    if not isinstance(options, dict):
        return
    for key in allowed_keys:
        if key not in options:
            continue
        value = options.get(key)
        if value is None:
            continue
        if isinstance(value, str):
            value = value.strip()
            if not value:
                continue
        body[key] = value


def _encode_multipart(
    *,
    fields: Dict[str, str],
    files: List[Tuple[str, str, str, bytes]],
) -> Tuple[bytes, str]:
    boundary = f"----abstractassistant-{os.urandom(12).hex()}"
    lines: List[bytes] = []
    for k, v in fields.items():
        lines.append(f"--{boundary}".encode("utf-8"))
        lines.append(f'Content-Disposition: form-data; name="{k}"'.encode("utf-8"))
        lines.append(b"")
        lines.append(str(v).encode("utf-8"))
    for field, filename, content_type, data in files:
        lines.append(f"--{boundary}".encode("utf-8"))
        lines.append(
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"'.encode("utf-8")
        )
        lines.append(f"Content-Type: {content_type}".encode("utf-8"))
        lines.append(b"")
        lines.append(data)
    lines.append(f"--{boundary}--".encode("utf-8"))
    lines.append(b"")
    body = b"\r\n".join(lines)
    content_type_header = f"multipart/form-data; boundary={boundary}"
    return body, content_type_header


WAIT_KINDS = ("ask_user", "tool_approval", "event")


def wait_answer_payload(kind: str, answer: Any) -> Dict[str, Any]:
    """The resume payload a wait of this ``kind`` accepts (decision D1): chosen
    by the wait's declared kind, never from its text. ``ask_user`` →
    ``{response}``; ``tool_approval`` → ``{approved}`` (a bool); ``event`` →
    ``{payload: <JSON value>}`` (the runtime's ``ANSWER_PAYLOADS`` and the
    ui-kit's ``WaitAnswer``). An unknown or missing kind raises:
    answering a wait the client cannot type would approve or answer nothing."""
    if kind == "ask_user":
        return {"response": str(answer if answer is not None else "")}
    if kind == "tool_approval":
        if not isinstance(answer, bool):
            raise ValueError("wait_answer_payload: a tool approval is answered with True or False")
        return {"approved": answer}
    if kind == "event":
        try:
            json.dumps(answer)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"wait_answer_payload: an event payload must be JSON ({exc})") from None
        return {"payload": answer}
    raise ValueError(f"wait_answer_payload: unknown wait kind {kind!r}")


def wait_response_command(*, run_id: str, wait_key: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """The command that answers a run's pending wait: ``resume`` with
    ``{wait_key, payload}`` on the WAITING run."""
    rid = str(run_id or "").strip()
    key = str(wait_key or "").strip()
    if not rid or not key:
        raise ValueError("wait_response_command: run_id and wait_key are required")
    return {
        # Approval keys include the unique effect invocation. Other wait keys
        # may repeat when a workflow loops, so cannot identify a retry.
        "command_id": "resume_" + uuid.uuid5(
            uuid.NAMESPACE_URL,
            json.dumps([rid, key, payload or {}], sort_keys=True, separators=(",", ":")),
        ).hex if key.startswith("tool_approval:") else "resume_" + uuid.uuid4().hex,
        "run_id": rid,
        "type": "resume",
        "payload": {"wait_key": key, "payload": dict(payload or {})},
        "client_id": "abstractassistant",
    }


class GatewayClient:
    """HTTP client wrapper for the gateway control plane."""

    #: ``resolved_workflow`` of the last successful ``start_run`` (contract D).
    last_resolved_workflow: Optional[Dict[str, Any]] = None
    #: ``runner_warning`` of the last successful start (``start_run`` / ``start_run_with_mentions``):
    #: the gateway's sentence when the run was accepted but may not start now (execution paused,
    #: or no runner ticks its data dir); None when it said nothing. Never parsed: the pause
    #: itself is read from the run streams' structured ``event: host``.
    last_runner_warning: Optional[str] = None

    def __init__(self, cfg: GatewayClientConfig) -> None:
        self._cfg = GatewayClientConfig(
            base_url=str(cfg.base_url or "").strip(),
            auth_token=str(cfg.auth_token or "").strip(),
            auth_mode=str(cfg.auth_mode or "bearer").strip() or "bearer",
            user_id=str(cfg.user_id or "").strip(),
            session_id=str(cfg.session_id or "").strip(),
            csrf_token=str(cfg.csrf_token or "").strip(),
            session_expires_at=str(cfg.session_expires_at or "").strip(),
            timeout_s=float(cfg.timeout_s),
        )

    def _url(self, path: str, query: Optional[Dict[str, Any]] = None) -> str:
        url = _join(self._cfg.base_url, path)
        if query:
            url = f"{url}?{urlencode(query)}"
        return url

    @property
    def config(self) -> GatewayClientConfig:
        return self._cfg

    def _session_auth_active(self) -> bool:
        return str(self._cfg.auth_mode or "bearer").strip() == "session" and bool(str(self._cfg.session_id or "").strip())

    def _headers(self, *, mutating: bool = False, extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        headers: Dict[str, str] = {}
        if self._session_auth_active():
            headers["X-AbstractGateway-Session"] = str(self._cfg.session_id or "").strip()
            if mutating:
                csrf_token = str(self._cfg.csrf_token or "").strip()
                if not csrf_token:
                    raise ValueError("Gateway session auth requires csrf_token for mutating requests")
                headers["X-AbstractGateway-CSRF"] = csrf_token
        token = str(self._cfg.auth_token or "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if extra:
            headers.update(extra)
        return headers

    def _request_json(
        self,
        *,
        method: str,
        url: str,
        body: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
        label: str,
    ) -> Dict[str, Any]:
        method_s = str(method or "GET").upper()
        return _request_json(
            method=method_s,
            url=url,
            headers=self._headers(mutating=method_s not in {"GET", "HEAD", "OPTIONS"}),
            body=body,
            timeout_s=self._cfg.timeout_s if timeout_s is None else float(timeout_s),
            label=label,
        )

    def gateway_me(self) -> Dict[str, Any]:
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/me"),
            label="gateway_me failed",
        )

    def gateway_about(self) -> Dict[str, Any]:
        """Public ``GET /api/gateway/about`` (contract B):
        ``{abstractframework, abstractgateway, packages}``."""
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/about"),
            label="gateway_about failed",
            timeout_s=min(float(self._cfg.timeout_s), 8.0),
        )

    def openapi_document(self) -> Dict[str, Any]:
        return self._request_json(
            method="GET",
            url=self._url("/openapi.json"),
            label="openapi_document failed",
        )

    def session_login(
        self,
        *,
        user_id: str,
        token: str,
        remember: bool = True,
        forwarded_proto: Optional[str] = None,
    ) -> Dict[str, Any]:
        user_id_s = str(user_id or "").strip()
        token_s = str(token or "").strip()
        if not user_id_s:
            raise ValueError("session_login: user_id is required")
        if not token_s:
            raise ValueError("session_login: token is required")
        data = json.dumps({"user_id": user_id_s, "token": token_s, "remember": bool(remember)}).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        proto = str(forwarded_proto or "").strip()
        if proto:
            headers["X-Forwarded-Proto"] = proto
        req = urllib.request.Request(
            self._url("/api/gateway/session/login"),
            data=data,
            method="POST",
            headers=headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=self._cfg.timeout_s) as resp:
                raw = resp.read() or b""
                payload = _parse_json(_decode_bytes(raw, label="session_login"), label="session_login")
                session_id, csrf_token = self._extract_session_tokens(resp.headers)
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="session_login failed")
            raise GatewayHttpError(
                f"session_login failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )
        if not session_id or not csrf_token:
            raise RuntimeError("session_login failed: gateway did not return session cookies")
        self._cfg = GatewayClientConfig(
            base_url=self._cfg.base_url,
            auth_token="",
            auth_mode="session",
            user_id=user_id_s,
            session_id=session_id,
            csrf_token=csrf_token,
            session_expires_at=str(payload.get("session", {}).get("expires_at") or "").strip() if isinstance(payload.get("session"), dict) else "",
            timeout_s=self._cfg.timeout_s,
        )
        return payload

    def session_logout(self) -> Dict[str, Any]:
        payload = self._request_json(
            method="POST",
            url=self._url("/api/gateway/session/logout"),
            label="session_logout failed",
        )
        self._cfg = GatewayClientConfig(
            base_url=self._cfg.base_url,
            auth_token="",
            auth_mode="session",
            user_id=str(self._cfg.user_id or "").strip(),
            session_id="",
            csrf_token="",
            session_expires_at="",
            timeout_s=self._cfg.timeout_s,
        )
        return payload

    def redeem_desktop_handover(self, code: str) -> Dict[str, Any]:
        """Trade the one-time code from the gateway console's hand-over file
        for a remembered gateway session (contract A1).

        ``POST /api/gateway/apps/desktop-handover {"code"}`` answers
        ``{base_url, session_id, csrf_token, user_id, expires_at}``. The code
        works once, for two minutes, from this machine only. Any refusal is
        raised as :class:`GatewayHttpError` (410 = expired or already used);
        a success without a session is raised too, never papered over.
        """
        code_s = str(code or "").strip()
        if not code_s:
            raise ValueError("redeem_desktop_handover: code is required")
        payload = _request_json(
            method="POST",
            url=self._url(DESKTOP_HANDOVER_PATH),
            headers={},
            body={"code": code_s},
            timeout_s=min(float(self._cfg.timeout_s), 15.0),
            label="desktop handover failed",
        )
        session_id = str(payload.get("session_id") or "").strip()
        csrf_token = str(payload.get("csrf_token") or "").strip()
        if not session_id or not csrf_token:
            raise RuntimeError(
                "desktop handover failed: the gateway answered without a session "
                f"(keys: {sorted(payload)})"
            )
        base_url = str(payload.get("base_url") or "").strip().rstrip("/") or str(self._cfg.base_url or "").strip().rstrip("/")
        self._cfg = GatewayClientConfig(
            base_url=base_url,
            auth_token="",
            auth_mode="session",
            user_id=str(payload.get("user_id") or "").strip(),
            session_id=session_id,
            csrf_token=csrf_token,
            session_expires_at=str(payload.get("expires_at") or "").strip(),
            timeout_s=self._cfg.timeout_s,
        )
        return payload

    def _extract_session_tokens(self, headers: Any) -> Tuple[str, str]:
        cookie_headers: List[str] = []
        get_all = getattr(headers, "get_all", None)
        if callable(get_all):
            cookie_headers = [str(item) for item in get_all("Set-Cookie") or []]
        if not cookie_headers:
            get_list = getattr(headers, "get_list", None)
            if callable(get_list):
                cookie_headers = [str(item) for item in get_list("set-cookie") or []]
        if not cookie_headers:
            raw = headers.get("Set-Cookie") if hasattr(headers, "get") else None
            if raw:
                cookie_headers = [str(raw)]
        cookie = SimpleCookie()
        for item in cookie_headers:
            try:
                cookie.load(item)
            except Exception:
                continue
        session_id = str(cookie.get("abstractgateway_session").value if cookie.get("abstractgateway_session") else "").strip()
        csrf_token = str(cookie.get("abstractgateway_csrf").value if cookie.get("abstractgateway_csrf") else "").strip()
        return session_id, csrf_token

    def start_run(
        self,
        *,
        flow_id: Optional[str],
        input_data: Dict[str, Any],
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        session_id: Optional[str] = None,
        registry_scope: Optional[str] = None,
        interface: Optional[str] = None,
    ) -> str:
        """Start a run; returns its id.

        ``flow_id="@default"`` with ``interface`` asks the gateway to run its
        stored default for that agent interface (contract D; ``interface`` is
        mandatory with ``@default``). The gateway's ``resolved_workflow`` (which
        workflow actually ran) is kept on ``last_resolved_workflow``.
        """
        if str(flow_id or "").strip() == "@default" and not str(interface or "").strip():
            raise ValueError("start_run: flow_id '@default' requires an interface")
        body: Dict[str, Any] = {"input_data": input_data or {}}
        if interface:
            body["interface"] = str(interface)
        if bundle_id:
            body["bundle_id"] = str(bundle_id)
        if bundle_version:
            body["bundle_version"] = str(bundle_version)
        if flow_id:
            body["flow_id"] = str(flow_id)
        if session_id:
            body["session_id"] = str(session_id)
        if registry_scope:
            body["registry_scope"] = str(registry_scope)
        out = self._request_json(
            method="POST",
            url=self._url("/api/gateway/runs/start"),
            body=body,
            label="start_run failed",
        )
        run_id = out.get("run_id")
        if not isinstance(run_id, str) or not run_id.strip():
            raise RuntimeError("start_run: missing run_id")
        resolved = out.get("resolved_workflow")
        self.last_resolved_workflow = dict(resolved) if isinstance(resolved, dict) else None
        self.last_runner_warning = _runner_warning(out)
        return run_id.strip()

    def _request_json_coded(
        self,
        *,
        method: str,
        url: str,
        body: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
        label: str,
    ) -> Dict[str, Any]:
        """`_request_json` whose refusals keep the gateway's `code` (GatewayCodedError)."""
        method_s = str(method or "GET").upper()
        h = self._headers(mutating=method_s not in {"GET", "HEAD", "OPTIONS"})
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, method=method_s, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=self._cfg.timeout_s if timeout_s is None else float(timeout_s)) as resp:
                text = _decode_bytes(resp.read() or b"", label=label)
        except urllib.error.HTTPError as e:
            raise _coded_error(e, label=label) from None
        if not text.strip():
            return {}
        try:
            parsed = json.loads(text)
        except Exception:
            raise RuntimeError(f"{label}: the gateway's answer was not JSON.") from None
        if not isinstance(parsed, dict):
            raise RuntimeError(f"{label}: the gateway's answer was not an object.")
        return parsed

    def start_run_with_mentions(
        self,
        *,
        mentions: List[str],
        flow_id: Optional[str],
        input_data: Dict[str, Any],
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        session_id: Optional[str] = None,
        registry_scope: Optional[str] = None,
        interface: Optional[str] = None,
    ) -> Dict[str, Any]:
        """`POST runs/start` for a message with `@` chips (`mentions`: entity slugs and the reserved
        "agent", core.mentions.start_run_mentions). Returns `{agent, run_id, turn_id}`:

        - `agent: "started"`: the agent's run started (`run_id`; an older gateway sends no `agent`
          and is read as started);
        - `agent: "not_addressed"`: the message names entities and not `@agent`: no agent run; the
          gateway kept the words as a turn of the session (`turn_id`), which the mentions name as
          `repeat_of`.

        A start answer without the id it needs raises with a sentence. Refusals raise
        GatewayCodedError (an unknown entity chip is 404 `entity_not_found`). Never retried here."""
        if str(flow_id or "").strip() == "@default" and not str(interface or "").strip():
            raise ValueError("start_run: flow_id '@default' requires an interface")
        chips = [str(m).strip() for m in (mentions or []) if str(m or "").strip()]
        if not chips:
            raise ValueError("start_run_with_mentions: a message without chips uses start_run")
        if not str(session_id or "").strip():
            raise ValueError("start_run_with_mentions: a session_id is required (the answers are its turns)")
        body: Dict[str, Any] = {"input_data": input_data or {}, "mentions": chips, "session_id": str(session_id).strip()}
        for key, value in (
            ("interface", interface),
            ("bundle_id", bundle_id),
            ("bundle_version", bundle_version),
            ("flow_id", flow_id),
            ("registry_scope", registry_scope),
        ):
            if value:
                body[key] = str(value)
        out = self._request_json_coded(
            method="POST",
            url=self._url("/api/gateway/runs/start"),
            body=body,
            label="The message could not be sent",
        )
        agent = str(out.get("agent") or "").strip() or "started"
        if agent == "not_addressed":
            turn_id = str(out.get("turn_id") or "").strip()
            if not turn_id:
                raise RuntimeError("The gateway kept the message for the entities but returned no turn id.")
            self.last_resolved_workflow = None
            self.last_runner_warning = None
            return {"agent": agent, "run_id": "", "turn_id": turn_id}
        if agent != "started":
            raise RuntimeError(f"The gateway answered the message with an unknown routing {agent!r}.")
        run_id = str(out.get("run_id") or "").strip()
        if not run_id:
            raise RuntimeError("The gateway accepted the message but returned no run id.")
        resolved = out.get("resolved_workflow")
        self.last_resolved_workflow = dict(resolved) if isinstance(resolved, dict) else None
        self.last_runner_warning = _runner_warning(out)
        return {"agent": agent, "run_id": run_id, "turn_id": str(out.get("turn_id") or "").strip() or run_id}

    def list_entities(self) -> Dict[str, Any]:
        """`GET entities`: the entities this account may see (`{entities: [...]}`), for `@` mentions
        (core.mentions.EntityRoster reads `slug`, `name`, `identity.avatar`, `state`, `error`).
        An answer without the `entities` list raises with a sentence (never an empty list)."""
        out = self._request_json_coded(
            method="GET",
            url=self._url("/api/gateway/entities"),
            label="The entities could not be listed",
        )
        if not isinstance(out.get("entities"), list):
            raise RuntimeError("The gateway's entity list has no `entities` list.")
        return out

    def post_mention(self, session_id: str, payload: Dict[str, Any], *, timeout_s: Optional[float] = None) -> Dict[str, Any]:
        """`POST sessions/{session_id}/mentions {entity, text, mention_index, mention_id, repeat_of?}`:
        one `@entity` mention of this conversation (AbstractGateway's mention door). 200 = the
        entity's answer as a turn of the session (`run_id`, `author`, `reply`, `notices`, `mirrors`).
        Refusals raise GatewayCodedError with the gateway's `code` (core.mentions.mention_refusal
        maps them). Never retried here (a resend carries the same `mention_id`)."""
        sid = str(session_id or "").strip()
        if not sid:
            raise ValueError("post_mention: a session_id is required")
        body = dict(payload or {})
        entity = str(body.get("entity") or "").strip()
        if not entity:
            raise ValueError("post_mention: the payload names no entity")
        out = self._request_json_coded(
            method="POST",
            url=self._url(f"/api/gateway/sessions/{quote(sid, safe='')}/mentions"),
            body=body,
            timeout_s=MENTION_TIMEOUT_S if timeout_s is None else timeout_s,
            label=f"The mention of {entity}",
        )
        if not str(out.get("run_id") or "").strip():
            raise RuntimeError(f"The gateway answered the mention of {entity} without its turn.")
        return out

    def get_run(self, run_id: str) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("get_run: run_id is required")
        return self._request_json(method="GET", url=self._url(f"/api/gateway/runs/{rid}"), label="get_run failed")

    def get_run_input_data(self, *, run_id: str, timeout_s: Optional[float] = None) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("get_run_input_data: run_id is required")
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/runs/{rid}/input_data"),
            label="get_run_input_data failed",
            timeout_s=timeout_s,
        )

    # The regular session list's kinds (contract F): automation and occurrence
    # sessions are listed under their automation, never as chats.
    REGULAR_SESSION_KINDS_QUERY = "chat,discussion"

    @staticmethod
    def session_listing_path(limit: int, *, offset: int = 0, session_kind_filter: bool = False) -> str:
        """The exact query the session list sends — PINNED by a test.

        The same query AbstractCode's session board sends
        (`abstractcode/tui/src/gateway/mod.rs` `session_listing_path`):
        `root_only=true` because a session's turns are its root runs, and
        `include_ledger_len=false` because that field costs the gateway a read
        of every listed run's ledger and nothing here reads it. The gateway
        REFUSES unknown query parameters with a 400 (`routes/gateway.py`
        `list_runs`), so a renamed or added parameter does not degrade — it
        empties the list. Nothing else may be added here — except
        ``session_kind=chat,discussion``, sent ONLY when the gateway lists
        ``session_kind`` among its advertised ``runs.list.filters``
        (``session_kind_filter=True``): without it, automation occurrences
        (turn roots too) would eat the page budget of the chats.
        """
        path = (
            f"/api/gateway/runs?limit={max(1, int(limit))}&offset={max(0, int(offset))}"
            "&root_only=true&include_ledger_len=false"
        )
        if session_kind_filter:
            path += f"&session_kind={GatewayClient.REGULAR_SESSION_KINDS_QUERY}"
        return path

    def list_session_runs(
        self, *, limit: int, offset: int = 0, timeout_s: Optional[float] = None, session_kind_filter: bool = False
    ) -> Dict[str, Any]:
        """One page of turn roots, newest first, for the session list."""
        return self._request_json(
            method="GET",
            url=_join(
                self._cfg.base_url,
                self.session_listing_path(limit, offset=offset, session_kind_filter=session_kind_filter),
            ),
            label="list_session_runs failed",
            timeout_s=timeout_s,
        )

    def session_reads(self, run_ids: List[str]) -> Dict[str, Any]:
        ids = sorted(set(str(x) for x in run_ids if x))
        if not ids:
            return {"items": [], "more": False}
        if len(ids) > 100:
            raise ValueError("Read filters are limited to 100 turns")
        query = urlencode([("limit", "1000")] + [("run_id", rid) for rid in ids])
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/me/session-reads") + "?" + query,
            timeout_s=8,
            label="Read status unavailable",
        )

    def mark_session_reads(self, receipts: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not 1 <= len(receipts) <= 100:
            raise ValueError("Read batches contain 1–100 revisions")
        return self._request_json(
            method="POST",
            url=self._url("/api/gateway/me/session-reads"),
            body={"receipts": receipts},
            timeout_s=8,
            label="Read status could not be saved",
        )

    def archive_session(self, session_id: str) -> Dict[str, Any]:
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/sessions/{quote(str(session_id), safe='')}/archive"),
            body={},
            timeout_s=8,
            label="Conversation could not be archived",
        )

    def list_runs(self, *, limit: int = 50, status: str = "", session_id: str = "", root_only: bool = False) -> Dict[str, Any]:
        query: Dict[str, Any] = {"limit": max(1, int(limit))}
        if status:
            query["status"] = status
        if session_id:
            query["session_id"] = session_id
        if root_only:
            query["root_only"] = "true"
        return self._request_json(method="GET", url=self._url("/api/gateway/runs", query=query), label="list_runs failed")

    def get_run_history_bundle(
        self,
        *,
        run_id: str,
        include_subruns: bool = True,
        include_session: bool = True,
        session_turn_limit: int = 50,
        ledger_mode: str = "tail",
        ledger_max_items: int = 2000,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("get_run_history_bundle: run_id is required")
        query: Dict[str, Any] = {
            "include_subruns": "true" if include_subruns else "false",
            "include_session": "true" if include_session else "false",
        }
        if session_turn_limit:
            query["session_turn_limit"] = max(1, int(session_turn_limit))
        if ledger_mode:
            query["ledger_mode"] = str(ledger_mode)
        if ledger_max_items:
            query["ledger_max_items"] = max(1, int(ledger_max_items))
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/runs/{rid}/history_bundle", query=query),
            label="get_run_history_bundle failed",
            timeout_s=timeout_s,
        )

    def get_ledger(self, *, run_id: str, after: int, limit: int) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("get_ledger: run_id is required")
        query = {"after": int(after), "limit": int(limit)}
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/runs/{rid}/ledger", query=query),
            label="get_ledger failed",
        )

    def stream_ledger(
        self,
        *,
        run_id: str,
        after: int,
        on_step: Callable[[LedgerStreamEvent], Optional[bool]],
        stop_signal: Optional[Any] = None,
        timeout_s: Optional[float] = None,
        max_idle_s: Optional[float] = None,
        on_delta: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        on_open: Optional[Callable[[], None]] = None,
    ) -> None:
        """Follow a run's ledger over SSE.

        ``on_step`` receives each durable ``step`` event (``{cursor, record}``);
        the cursor lives in that payload, so the caller's resume point only
        ever comes from durable rows. ``on_delta(event_name, data)`` receives
        the volatile live-reply events ``llm.delta`` / ``llm.delta_end``
        (contract S). They carry no ``id:`` and no cursor, never touch the
        resume point, and are dropped when no ``on_delta`` is given. Either
        kind of event counts as stream activity for ``max_idle_s``: a long
        generation streams deltas with no ledger row for a while.
        ``on_open()`` runs once the stream is connected, before any event is
        read: a reconnect must drop live text before the snapshots arrive.
        """
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("stream_ledger: run_id is required")
        url = self._url(f"/api/gateway/runs/{rid}/ledger/stream", query={"after": int(after)})
        headers = self._headers(extra={"Accept": "text/event-stream"})
        req = urllib.request.Request(url, headers=headers, method="GET")
        timeout = self._cfg.timeout_s if timeout_s is None else float(timeout_s)
        last_step_at = time.monotonic()
        bad_delta_reported = False
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if on_open is not None:
                    on_open()
                parser = SseParser()
                for raw in resp:
                    if stop_signal is not None and bool(getattr(stop_signal, "is_set", lambda: False)()):
                        return
                    text = _decode_bytes(raw, label="stream_ledger")
                    for ev in parser.push(text):
                        if ev.event in LIVE_DELTA_EVENTS:
                            if on_delta is None or not ev.data:
                                continue
                            try:
                                delta = json.loads(ev.data)
                            except Exception:
                                # Reported once per connection; the stream goes on.
                                if not bad_delta_reported:
                                    bad_delta_reported = True
                                    warnings.warn(
                                        f"#FALLBACK: stream_ledger {ev.event} data was not JSON; skipping "
                                        "(further malformed live frames on this connection are skipped silently)"
                                    )
                                continue
                            last_step_at = time.monotonic()
                            on_delta(ev.event, delta)
                            continue
                        if ev.event != "step" or not ev.data:
                            continue
                        try:
                            parsed = json.loads(ev.data)
                        except Exception:
                            warnings.warn("#FALLBACK: stream_ledger event data was not JSON; dropping")
                            continue
                        if isinstance(parsed, dict) and isinstance(parsed.get("cursor"), int) and parsed.get("record"):
                            last_step_at = time.monotonic()
                            keep_going = on_step(parsed)  # type: ignore[arg-type]
                            if keep_going is False:
                                return
                    if max_idle_s is not None and (time.monotonic() - last_step_at) >= max_idle_s:
                        raise GatewayStreamIdle(f"stream_ledger idle for {max_idle_s:.0f}s")
        except socket.timeout:
            raise GatewayStreamIdle("stream_ledger socket timeout")
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="stream_ledger failed")
            raise GatewayHttpError(
                f"stream_ledger failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )
        except urllib.error.URLError as e:
            if isinstance(getattr(e, "reason", None), socket.timeout):
                raise GatewayStreamIdle("stream_ledger socket timeout")
            raise

    # The replay view (AbstractGateway 0.17.0, AbstractRuntime `replay_view_v1`).
    REPLAY_VIEW_PATH = "/api/gateway/runs/{run_id}/view"
    REPLAY_VIEW_STREAM_PATH = "/api/gateway/runs/{run_id}/view/stream"

    def supports_replay_view(self) -> bool:
        """Whether this gateway serves the replay view routes (discovery: its OpenAPI paths).

        Gateways before 0.17.0 do not; the caller then takes the legacy ledger path and says so
        (never a silent fallback). The answer is remembered per client. A failed discovery
        raises: it is not read as "no"."""
        cached = getattr(self, "_replay_view_supported", None)
        if cached is not None:
            return bool(cached)
        doc = self.openapi_document()
        paths = doc.get("paths") if isinstance(doc, dict) else None
        if not isinstance(paths, dict):
            raise GatewayHttpError("openapi_document has no paths: cannot tell whether the replay view is served", status=0)
        ok = self.REPLAY_VIEW_PATH in paths and self.REPLAY_VIEW_STREAM_PATH in paths
        self._replay_view_supported = ok
        return ok

    def get_run_view(
        self,
        *,
        run_id: str,
        etag: Optional[str] = None,
        at: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> Tuple[int, str, Optional[Dict[str, Any]]]:
        """``GET /runs/{run_id}/view``: ``(status, etag, view)``.

        ``etag`` (the view's cursor token, quoted as the gateway sends it) is sent as
        ``If-None-Match``: an unchanged view answers ``(304, etag, None)``. ``at`` asks for the
        view as the ledger stood at that cursor token."""
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("get_run_view: run_id is required")
        query = {"at": str(at)} if at else None
        url = self._url(self.REPLAY_VIEW_PATH.format(run_id=rid), query=query)
        extra = {"Accept": "application/json"}
        if etag:
            extra["If-None-Match"] = str(etag)
        req = urllib.request.Request(url, headers=self._headers(extra=extra), method="GET")
        timeout = self._cfg.timeout_s if timeout_s is None else float(timeout_s)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                tag = str(resp.headers.get("ETag") or "")
                raw = resp.read()
                try:
                    body = json.loads(_decode_bytes(raw, label="get_run_view"))
                except Exception as exc:
                    raise GatewayHttpError(f"get_run_view failed: the view is not JSON ({exc})", status=int(resp.status or 0))
                if not isinstance(body, dict):
                    raise GatewayHttpError("get_run_view failed: the view is not a JSON object", status=int(resp.status or 0))
                return int(resp.status or 200), tag, body
        except urllib.error.HTTPError as e:
            if int(getattr(e, "code", 0) or 0) == 304:
                return 304, str(e.headers.get("ETag") or etag or ""), None
            body_text = _read_error(e, label="get_run_view failed")
            raise GatewayHttpError(
                f"get_run_view failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )

    def stream_run_view(
        self,
        *,
        run_id: str,
        on_frame: Callable[[str, str, Dict[str, Any]], Optional[bool]],
        last_event_id: Optional[str] = None,
        stop_signal: Optional[Any] = None,
        timeout_s: Optional[float] = None,
        max_idle_s: Optional[float] = None,
        on_open: Optional[Callable[[], None]] = None,
    ) -> None:
        """Follow ``GET /runs/{run_id}/view/stream`` (SSE).

        ``on_frame(event, id, data)`` receives ``view`` (the whole view), ``delta`` (``id`` =
        the cursor token after it), ``done`` and ``host`` (the gateway-wide pause,
        ``{paused: bool, paused_at, paused_by, reason}``, ``id`` empty; older gateways never send
        it); returning False stops. ``last_event_id`` is
        sent as ``Last-Event-ID`` (resume: the gateway sends nothing, one delta, or the whole
        view). Keep-alive comments count as activity for ``max_idle_s``. ``on_open()`` runs once the
        stream is connected (a reconnect that only gets keep-alives is still back online). A frame
        that is not JSON raises ``GatewayStreamIdle`` (reconnect from the copy's cursor)."""
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("stream_run_view: run_id is required")
        url = self._url(self.REPLAY_VIEW_STREAM_PATH.format(run_id=rid))
        extra = {"Accept": "text/event-stream"}
        if last_event_id:
            extra["Last-Event-ID"] = str(last_event_id)
        req = urllib.request.Request(url, headers=self._headers(extra=extra), method="GET")
        timeout = self._cfg.timeout_s if timeout_s is None else float(timeout_s)
        last_activity = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if on_open is not None:
                    on_open()
                parser = SseParser()
                for raw in resp:
                    if stop_signal is not None and bool(getattr(stop_signal, "is_set", lambda: False)()):
                        return
                    last_activity = time.monotonic()
                    text = _decode_bytes(raw, label="stream_run_view")
                    for ev in parser.push(text):
                        if ev.event == "host":
                            # The gateway-wide pause (`{paused, paused_at, paused_by, reason}`, no
                            # `id:`): sent on open while paused and on every change. It is not part
                            # of the view, so a frame we cannot read is skipped, never a reconnect.
                            try:
                                host = json.loads(ev.data) if ev.data else None
                            except Exception:
                                host = None
                            if not isinstance(host, dict) or not isinstance(host.get("paused"), bool):
                                warnings.warn(f"#FALLBACK: stream_run_view: unreadable host frame {ev.data!r}; skipped")
                                continue
                            if on_frame("host", "", host) is False:
                                return
                            continue
                        if ev.event not in {"view", "delta", "done"}:
                            continue
                        try:
                            data = json.loads(ev.data) if ev.data else {}
                        except Exception as exc:
                            # A frame we cannot read leaves the client's copy behind the
                            # gateway's: stop, and let the follower reconnect from its cursor.
                            raise GatewayStreamIdle(f"stream_run_view: {ev.event} frame is not JSON ({exc}); reconnecting")
                        if on_frame(ev.event, ev.id, data if isinstance(data, dict) else {}) is False:
                            return
                    if max_idle_s is not None and (time.monotonic() - last_activity) >= max_idle_s:
                        raise GatewayStreamIdle(f"stream_run_view idle for {max_idle_s:.0f}s")
        except socket.timeout:
            raise GatewayStreamIdle("stream_run_view socket timeout")
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="stream_run_view failed")
            raise GatewayHttpError(
                f"stream_run_view failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )
        except urllib.error.URLError as e:
            if isinstance(getattr(e, "reason", None), socket.timeout):
                raise GatewayStreamIdle("stream_run_view socket timeout")
            raise

    def list_bundles(self) -> Dict[str, Any]:
        return self._request_json(method="GET", url=self._url("/api/gateway/bundles"), label="list_bundles failed")

    def executable_bundles(self, interface: str) -> Dict[str, Any]:
        """``GET /bundles?executable_for=<interface>``: the workflows declaring
        ``interface`` that the signed-in principal may run (the gateway applies
        the admin's availability rules and adds the principal's own)."""
        iface = str(interface or "").strip()
        if not iface:
            raise ValueError("executable_bundles needs the interface the app runs.")
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/bundles", query={"executable_for": iface}),
            label="executable_bundles failed",
        )

    def get_bundle(self, bundle_id: str) -> Dict[str, Any]:
        """``GET /bundles/{bundle_id}``: the latest version's manifest summary
        (``bundle_version``, ``default_entrypoint``, ``flows``)."""
        bid = str(bundle_id or "").strip()
        if not bid:
            raise ValueError("get_bundle: bundle_id is required")
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/bundles/{quote(bid, safe='')}"),
            label="get_bundle failed",
        )

    def get_bundle_flow(self, bundle_id: str, flow_id: str, *, bundle_version: str) -> Dict[str, Any]:
        """``GET /bundles/{bundle_id}/flows/{flow_id}``: one VisualFlow of that
        bundle version, as packed (``{"flow": {...}}``)."""
        bid, fid, ver = str(bundle_id or "").strip(), str(flow_id or "").strip(), str(bundle_version or "").strip()
        if not (bid and fid and ver):
            raise ValueError("get_bundle_flow: bundle_id, flow_id and bundle_version are required")
        return self._request_json(
            method="GET",
            url=self._url(
                f"/api/gateway/bundles/{quote(bid, safe='')}/flows/{quote(fid, safe='')}",
                query={"bundle_version": ver},
            ),
            label="get_bundle_flow failed",
        )

    def workflow_catalog(self, *, scope: str = "tenant_catalog") -> Dict[str, Any]:
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/workflow-catalog", query={"scope": str(scope or "tenant_catalog")}),
            label="workflow_catalog failed",
        )

    def promote_workflow_catalog_bundle(
        self,
        *,
        bundle_id: str,
        bundle_version: Optional[str] = None,
        scope: str = "tenant_catalog",
        tenant_id: Optional[str] = None,
        make_default: bool = False,
        acl: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        bundle_id_s = str(bundle_id or "").strip()
        if not bundle_id_s:
            raise ValueError("promote_workflow_catalog_bundle: bundle_id is required")
        body: Dict[str, Any] = {
            "bundle_id": bundle_id_s,
            "scope": str(scope or "tenant_catalog").strip() or "tenant_catalog",
            "make_default": bool(make_default),
        }
        if bundle_version is not None and str(bundle_version).strip():
            body["bundle_version"] = str(bundle_version).strip()
        if tenant_id is not None and str(tenant_id).strip():
            body["tenant_id"] = str(tenant_id).strip()
        if isinstance(acl, dict) and acl:
            body["acl"] = dict(acl)
        return self._request_json(
            method="POST",
            url=self._url("/api/gateway/admin/workflow-catalog/promote"),
            body=body,
            label="promote_workflow_catalog_bundle failed",
        )

    def list_visualflows(self) -> List[Dict[str, Any]]:
        payload = self._request_json(
            method="GET",
            url=self._url("/api/gateway/visualflows"),
            label="list_visualflows failed",
        )
        # The endpoint returns a bare ARRAY; _parse_json wraps non-dict JSON
        # as {"value": ...}. Without this unwrap the method returned [] on
        # every real gateway — the managed-workflow reconcile then never saw
        # the stored flow and re-created a duplicate on each fresh catalog.
        if isinstance(payload, dict) and isinstance(payload.get("value"), list):
            return [item for item in payload["value"] if isinstance(item, dict)]
        return payload if isinstance(payload, list) else []

    def create_visualflow(
        self,
        *,
        name: str,
        description: str = "",
        interfaces: Optional[List[str]] = None,
        nodes: Optional[List[Dict[str, Any]]] = None,
        edges: Optional[List[Dict[str, Any]]] = None,
        entry_node: Optional[str] = None,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "name": str(name or "").strip(),
            "description": str(description or "").strip(),
            "interfaces": list(interfaces or []),
            "nodes": list(nodes or []),
            "edges": list(edges or []),
            "entryNode": str(entry_node or "").strip() or None,
        }
        if not body["name"]:
            raise ValueError("create_visualflow: name is required")
        return self._request_json(
            method="POST",
            url=self._url("/api/gateway/visualflows"),
            body=body,
            label="create_visualflow failed",
        )

    def get_visualflow(self, *, flow_id: str) -> Dict[str, Any]:
        flow_id_s = str(flow_id or "").strip()
        if not flow_id_s:
            raise ValueError("get_visualflow: flow_id is required")
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/visualflows/{flow_id_s}"),
            label="get_visualflow failed",
        )

    def update_visualflow(
        self,
        *,
        flow_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        interfaces: Optional[List[str]] = None,
        nodes: Optional[List[Dict[str, Any]]] = None,
        edges: Optional[List[Dict[str, Any]]] = None,
        entry_node: Optional[str] = None,
    ) -> Dict[str, Any]:
        flow_id_s = str(flow_id or "").strip()
        if not flow_id_s:
            raise ValueError("update_visualflow: flow_id is required")
        body: Dict[str, Any] = {}
        if name is not None:
            body["name"] = str(name).strip()
        if description is not None:
            body["description"] = str(description).strip()
        if interfaces is not None:
            body["interfaces"] = list(interfaces or [])
        if nodes is not None:
            body["nodes"] = list(nodes or [])
        if edges is not None:
            body["edges"] = list(edges or [])
        if entry_node is not None:
            body["entryNode"] = str(entry_node).strip() or None
        return self._request_json(
            method="PUT",
            url=self._url(f"/api/gateway/visualflows/{flow_id_s}"),
            body=body,
            label="update_visualflow failed",
        )

    def publish_visualflow(
        self,
        *,
        flow_id: str,
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        overwrite: bool = False,
        reload_gateway: bool = True,
    ) -> Dict[str, Any]:
        flow_id_s = str(flow_id or "").strip()
        if not flow_id_s:
            raise ValueError("publish_visualflow: flow_id is required")
        body: Dict[str, Any] = {
            "bundle_id": str(bundle_id or "").strip() or None,
            "bundle_version": str(bundle_version or "").strip() or None,
            "overwrite": bool(overwrite),
            "reload_gateway": bool(reload_gateway),
        }
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/visualflows/{flow_id_s}/publish"),
            body=body,
            label="publish_visualflow failed",
        )

    def list_apps(self) -> Dict[str, Any]:
        """``GET /api/gateway/apps``: the gateway's apps (``apps: [{id, installed,
        running, mounted, app_path, …}]``), as the console's Apps page reads them."""
        return self._request_json(method="GET", url=self._url("/api/gateway/apps"), label="list_apps failed")

    def get_account_preferences(self) -> Dict[str, Any]:
        """``GET /api/gateway/accounts/me/preferences`` (gateway 0.13.1+, round 14): the signed-in
        account's client preferences — ``preferences.default_workflow`` {interface: value|null}
        and ``apps`` [{interface, value, state, reason, gateway_default_label, choices, …}].
        An older gateway answers 404 (GatewayHttpError.status == 404)."""
        return self._request_json(method="GET", url=self._url("/api/gateway/accounts/me/preferences"), label="account preferences")

    def put_account_preferences(self, changes: Dict[str, Any]) -> Dict[str, Any]:
        """``PUT /api/gateway/accounts/me/preferences`` with e.g. ``{"default_workflow":
        {"abstractassistant.agent.v1": "bundle:flow" | None}}`` → the new GET answer. A refusal
        is a 400 whose ``detail.message`` is the gateway's sentence."""
        return self._request_json(
            method="PUT",
            url=self._url("/api/gateway/accounts/me/preferences"),
            body=dict(changes or {}),
            label="account preferences",
        )

    def open_app(self, app_id: str, *, path: str, origin: str) -> Dict[str, Any]:
        """``POST /api/gateway/apps/{id}/open`` → ``{open_url, …}``: a one-time
        sign-in link (relative to this gateway) landing at ``path`` inside the
        app — the door the console's "Open in AbstractFlow" uses."""
        app = quote(str(app_id or "").strip(), safe="")
        if not app:
            raise ValueError("open_app needs an app id")
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/apps/{app}/open"),
            body={"path": str(path or "/"), "origin": str(origin or "")},
            label="open_app failed",
        )

    def discovery_capabilities(self) -> Dict[str, Any]:
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/discovery/capabilities"),
            label="discovery_capabilities failed",
        )

    def discovery_voice_capabilities(self) -> Dict[str, Any]:
        # Older Gateways ignore this query and return the full compatible envelope.
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/discovery/capabilities", query={"scope": "voice"}),
            label="voice capabilities failed",
        )

    def discovery_providers(self, *, include_models: bool = False) -> Dict[str, Any]:
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/discovery/providers", query={"include_models": "true" if include_models else "false"}),
            label="discovery_providers failed",
        )

    def discovery_provider_models(
        self,
        *,
        provider_name: str,
        capability_route: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        prov = str(provider_name or "").strip()
        if not prov:
            raise ValueError("discovery_provider_models: provider_name is required")
        query: Dict[str, Any] = {}
        if capability_route:
            query["capability_route"] = str(capability_route)
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/discovery/providers/{prov}/models", query=query or None),
            label="discovery_provider_models failed",
        )

    def voice_voices(
        self,
        *,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        compact: bool = False,
        providers_only: bool = False,
        base_url: Optional[str] = None,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if provider:
            query["provider"] = str(provider)
        if model:
            query["model"] = str(model)
        if language:
            # AbstractGateway 0.16.0: the voices that speak it, native speakers first.
            query["language"] = str(language)
        if compact:
            query["compact"] = "true"
        if providers_only:
            query["providers_only"] = "true"
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/voice/voices", query=query or None),
            label="voice_voices failed",
        )

    # -- The voice library (AbstractGateway 0.16.0, routes/voice_library.py) ------------------

    def voice_languages(self, *, kind: Optional[str] = None, provider: Optional[str] = None) -> Dict[str, Any]:
        """``GET /voice/languages``: ``{languages: {kind: {provider: {languages, open, declared}}}}``."""
        query = {k: v for k, v in (("kind", kind), ("provider", provider)) if v}
        return self._request_json(method="GET", url=self._url("/api/gateway/voice/languages", query=query or None), label="voice_languages failed")

    def voice_clones(self, *, provider: Optional[str] = None, language: Optional[str] = None) -> Dict[str, Any]:
        """``GET /voice/clones``: ``{voices: [...], count}`` — the account's own voices and the
        library's (``params.meta.scope``: ``personal`` | ``library``; built-in: ``tags.builtin``)."""
        query = {k: v for k, v in (("provider", provider), ("language", language)) if v}
        return self._request_json(method="GET", url=self._url("/api/gateway/voice/clones", query=query or None), label="voice_clones failed")

    def voice_design(
        self, *, description: str, name: Optional[str] = None, language: Optional[str] = None, text: Optional[str] = None
    ) -> Dict[str, Any]:
        """``POST /voice/design``: a voice from a written description; answers its stored record."""
        body: Dict[str, Any] = {"description": str(description)}
        for key, value in (("name", name), ("language", language), ("text", text)):
            if value:
                body[key] = str(value)
        # Rendering a reference and cloning it takes seconds to a minute on first use.
        return self._request_json(method="POST", url=self._url("/api/gateway/voice/design"), body=body, timeout_s=600.0, label="voice_design failed")

    def voice_clone_create(
        self,
        *,
        file_path: str,
        name: Optional[str] = None,
        language: Optional[str] = None,
        reference_text: Optional[str] = None,
        provider: Optional[str] = None,
        timeout_s: float = 600.0,
    ) -> Dict[str, Any]:
        """``POST /voice/clones`` (multipart): a voice from a recording; answers its stored record."""
        p = str(file_path or "").strip()
        if not p:
            raise ValueError("voice_clone_create: file_path is required")
        with open(p, "rb") as f:
            data = f.read()
        filename = os.path.basename(p) or "reference.wav"
        ctype = mimetypes.guess_type(filename)[0] or "audio/wav"
        fields = {k: str(v) for k, v in (("name", name), ("language", language), ("reference_text", reference_text), ("provider", provider)) if v}
        body, content_type_header = _encode_multipart(fields=fields, files=[("file", filename, ctype, data)])
        headers = self._headers(mutating=True, extra={"Content-Type": content_type_header})
        req = urllib.request.Request(self._url("/api/gateway/voice/clones"), data=body, method="POST", headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=float(timeout_s)) as resp:
                text = _decode_bytes(resp.read() or b"", label="voice_clone_create")
                return _parse_json(text, label="voice_clone_create")
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="voice_clone_create failed")
            raise GatewayHttpError(
                f"voice_clone_create failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )

    def voice_clone_update(self, voice_id: str, *, name: Optional[str] = None, reference_text: Optional[str] = None) -> Dict[str, Any]:
        """``PATCH /voice/clones/{id}``: rename and/or replace the transcript (own voices only)."""
        vid = urllib.parse.quote(str(voice_id or "").strip(), safe="")
        body = {k: str(v) for k, v in (("name", name), ("reference_text", reference_text)) if v is not None}
        return self._request_json(method="PATCH", url=self._url(f"/api/gateway/voice/clones/{vid}"), body=body, label="voice_clone_update failed")

    def voice_clone_delete(self, voice_id: str) -> Dict[str, Any]:
        """``DELETE /voice/clones/{id}``: delete one of the account's own voices."""
        vid = urllib.parse.quote(str(voice_id or "").strip(), safe="")
        return self._request_json(method="DELETE", url=self._url(f"/api/gateway/voice/clones/{vid}"), label="voice_clone_delete failed")

    def voice_defaults(self) -> Dict[str, Any]:
        """``GET /voice/defaults`` (round 6): the gateway's effective voice
        routes, ``{tts: {route, configured, provider, model, voice[, note]},
        stt: {route, configured, provider, model[, note]}, source}`` — the
        one answer every app shows as "Gateway default · provider / model"."""
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/voice/defaults"),
            label="voice_defaults failed",
        )

    def audio_speech_models(
        self,
        *,
        provider: Optional[str] = None,
        providers_only: bool = False,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if provider:
            query["provider"] = str(provider)
        if providers_only:
            query["providers_only"] = "true"
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/audio/speech/models", query=query or None),
            label="audio_speech_models failed",
        )

    def audio_transcription_models(
        self,
        *,
        provider: Optional[str] = None,
        providers_only: bool = False,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if provider:
            query["provider"] = str(provider)
        if providers_only:
            query["providers_only"] = "true"
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/audio/transcriptions/models", query=query or None),
            label="audio_transcription_models failed",
        )

    def audio_music_providers(
        self,
        *,
        task: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if task:
            query["task"] = str(task)
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/audio/music/providers", query=query or None),
            label="audio_music_providers failed",
        )

    def audio_music_models(
        self,
        *,
        task: Optional[str] = None,
        provider: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if task:
            query["task"] = str(task)
        if provider:
            query["provider"] = str(provider)
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/audio/music/models", query=query or None),
            label="audio_music_models failed",
        )

    def vision_provider_models(
        self,
        *,
        task: Optional[str] = None,
        provider: Optional[str] = None,
        providers_only: bool = False,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if task:
            query["task"] = str(task)
        if provider:
            query["provider"] = str(provider)
        if providers_only:
            query["providers_only"] = "true"
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/vision/provider_models", query=query or None),
            label="vision_provider_models failed",
        )

    def vision_adapters(
        self,
        *,
        model: Optional[str] = None,
        task: Optional[str] = None,
        provider: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        query: Dict[str, Any] = {}
        if model:
            query["model"] = str(model)
        if task:
            query["task"] = str(task)
        if provider:
            query["provider"] = str(provider)
        if base_url:
            query["base_url"] = str(base_url)
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/vision/adapters", query=query or None),
            label="vision_adapters failed",
        )

    def vision_models(self) -> Dict[str, Any]:
        return self._request_json(method="GET", url=self._url("/api/gateway/vision/models"), label="vision_models failed")

    def discovery_model_capabilities(self, *, model_name: str, provider: str = "") -> Dict[str, Any]:
        name = str(model_name or "").strip()
        if not name:
            raise ValueError("discovery_model_capabilities: model_name is required")
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/discovery/models/capabilities", query={"model_name": name, **({"provider": provider} if provider else {})}),
            label="discovery_model_capabilities failed",
        )

    def discovery_tools(self) -> Dict[str, Any]:
        return self._request_json(method="GET", url=self._url("/api/gateway/discovery/tools"), label="discovery_tools failed")

    def workflow_input_schema(self, bundle_id: str, flow_id: str, bundle_version: str = "") -> Dict[str, Any]:
        from urllib.parse import quote
        return self._request_json(method="GET", url=self._url(
            f"/api/gateway/bundles/{quote(bundle_id, safe='')}/flows/{quote(flow_id, safe='')}/input_schema",
            query={"bundle_version": bundle_version} if bundle_version else None,
        ), label="workflow input schema failed")

    def workspace_policy(self) -> Dict[str, Any]:
        """Operator-configured server workspace policy (read-only, thin-client safe)."""
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/workspace/policy"),
            label="workspace_policy failed",
        )

    def workspace_account_policy(self, account: str = "me") -> Dict[str, Any]:
        """``GET /workspace/policy/{account}`` (round 11; ``me`` = the caller):
        ``{account, configured, posture, default_mode, folders: [{path, mode}]}``."""
        from urllib.parse import quote

        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/workspace/policy/{quote(str(account or 'me'), safe='')}"),
            label="workspaces failed",
        )

    def put_workspace_account_policy(self, body: Dict[str, Any], account: str = "me") -> Dict[str, Any]:
        """``PUT /workspace/policy/{account}`` with ``{configured, posture,
        default_mode, folders}`` or ``{configured: false}``. A refused change
        raises GatewayHttpError whose ``body_text`` is the gateway's sentence."""
        from urllib.parse import quote

        return self._request_json(
            method="PUT",
            url=self._url(f"/api/gateway/workspace/policy/{quote(str(account or 'me'), safe='')}"),
            body=dict(body or {}),
            label="workspaces not saved",
        )

    def session_workspaces(self, session_id: str) -> Dict[str, Any]:
        """``GET /sessions/{id}/workspaces`` (round 11): the conversation's own
        subset, same shape as the account level (configured false = the
        account default)."""
        from urllib.parse import quote

        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/sessions/{quote(str(session_id), safe='')}/workspaces"),
            label="chat workspaces failed",
        )

    def put_session_workspaces(self, session_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
        """``PUT /sessions/{id}/workspaces``; stored by the gateway on the session."""
        from urllib.parse import quote

        return self._request_json(
            method="PUT",
            url=self._url(f"/api/gateway/sessions/{quote(str(session_id), safe='')}/workspaces"),
            body=dict(body or {}),
            label="chat workspaces not saved",
        )

    def _session_tool_policy_url(self, session_id: str) -> str:
        sid = str(session_id or "").strip()
        if not sid:
            raise ValueError("session tool policy needs a session id")
        return self._url(f"/api/gateway/sessions/{urllib.parse.quote(sid, safe='')}/tool-policy")

    def get_session_tool_policy(self, session_id: str) -> Dict[str, Any]:
        """``GET /sessions/{id}/tool-policy``: ``{session_id, policy}`` (policy
        null when the chat has none)."""
        return self._request_json(
            method="GET", url=self._session_tool_policy_url(session_id), label="chat tool policy failed"
        )

    def put_session_tool_policy(self, session_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
        """``PUT /sessions/{id}/tool-policy``: REPLACE the chat's policy."""
        return self._request_json(
            method="PUT",
            url=self._session_tool_policy_url(session_id),
            body=dict(body or {}),
            label="chat tool policy not saved",
        )

    def post_session_tool_policy(self, session_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
        """``POST /sessions/{id}/tool-policy``: MERGE into the chat's policy.
        The answer is the stored policy, with any ``clamped`` selectors."""
        return self._request_json(
            method="POST",
            url=self._session_tool_policy_url(session_id),
            body=dict(body or {}),
            label="chat tool policy not saved",
        )

    def delete_session_tool_policy(self, session_id: str) -> Dict[str, Any]:
        """``DELETE /sessions/{id}/tool-policy``: reset (no chat policy)."""
        return self._request_json(
            method="DELETE", url=self._session_tool_policy_url(session_id), label="chat tool policy not reset"
        )

    def workspace_effective(self, account: str = "me", session_id: str = "") -> Dict[str, Any]:
        """``GET /workspace/effective/{account}[?session=<id>]``: what applies,
        with each row's cap, ``summary`` and ``gateway_summary``."""
        from urllib.parse import quote

        sid = str(session_id or "").strip()
        return self._request_json(
            method="GET",
            url=self._url(
                f"/api/gateway/workspace/effective/{quote(str(account or 'me'), safe='')}",
                {"session": sid} if sid else None,
            ),
            label="effective workspaces failed",
        )

    def workspace_dry_run(self, workspace: Optional[Dict[str, Any]], account: str = "me") -> Dict[str, Any]:
        """``POST /workspace/effective/{account} {workspace}`` (round 11 dry
        run): what a run with this payload would get (``null`` = what a run
        gets without one: session > account > gateway), nothing stored. A
        refused payload raises GatewayHttpError whose ``body_text`` carries the
        gateway's sentence (``detail.message``)."""
        from urllib.parse import quote

        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/workspace/effective/{quote(str(account or 'me'), safe='')}"),
            body={"workspace": dict(workspace) if isinstance(workspace, dict) else None},
            label="workspaces refused",
        )

    def get_capability_defaults(self) -> Dict[str, Any]:
        return self._request_json(
            method="GET",
            url=self._url("/api/gateway/config/capability-defaults"),
            label="get_capability_defaults failed",
        )

    def set_capability_default(
        self,
        *,
        route_key: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        key = str(route_key or "").strip()
        if not key:
            raise ValueError("set_capability_default: route_key is required")
        parts = [part.strip() for part in key.split(".") if part.strip()]
        if len(parts) not in {2, 3}:
            raise ValueError("set_capability_default: route_key must be kind.modality or kind.modality.task")
        body = {
            "provider": str(provider or "").strip() or None,
            "model": str(model or "").strip() or None,
            "base_url": str(base_url or "").strip() or None,
            "options": dict(options or {}) if isinstance(options, dict) else {},
        }
        suffix = f"/{parts[2]}" if len(parts) == 3 else ""
        return self._request_json(
            method="PUT",
            url=self._url(f"/api/gateway/config/capability-defaults/{parts[0]}/{parts[1]}{suffix}"),
            body=body,
            label="set_capability_default failed",
        )

    def clear_capability_default(self, *, route_key: str) -> Dict[str, Any]:
        key = str(route_key or "").strip()
        if not key:
            raise ValueError("clear_capability_default: route_key is required")
        parts = [part.strip() for part in key.split(".") if part.strip()]
        if len(parts) not in {2, 3}:
            raise ValueError("clear_capability_default: route_key must be kind.modality or kind.modality.task")
        suffix = f"/{parts[2]}" if len(parts) == 3 else ""
        return self._request_json(
            method="DELETE",
            url=self._url(f"/api/gateway/config/capability-defaults/{parts[0]}/{parts[1]}{suffix}"),
            label="clear_capability_default failed",
        )

    def sandbox_generate(
        self,
        *,
        provider: str,
        model: str,
        prompt: str,
        capability: str = "output.text",
        system_prompt: Optional[str] = None,
        messages: Optional[List[Dict[str, Any]]] = None,
        attachments: Optional[List[Dict[str, Any]]] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        provider_s = str(provider or "").strip()
        model_s = str(model or "").strip()
        prompt_s = str(prompt or "").strip()
        if not provider_s or not model_s:
            raise ValueError("sandbox_generate: provider and model are required")
        if not prompt_s:
            raise ValueError("sandbox_generate: prompt is required")
        body: Dict[str, Any] = {
            "capability": str(capability or "output.text").strip() or "output.text",
            "provider": provider_s,
            "model": model_s,
            "prompt": prompt_s,
        }
        if system_prompt:
            body["system_prompt"] = str(system_prompt)
        if isinstance(messages, list) and messages:
            body["messages"] = [dict(item) for item in messages if isinstance(item, dict)]
        if isinstance(attachments, list) and attachments:
            body["attachments"] = [dict(item) for item in attachments if isinstance(item, dict)]
        if temperature is not None:
            body["temperature"] = float(temperature)
        if max_tokens is not None:
            body["max_tokens"] = int(max_tokens)
        return self._request_json(
            method="POST",
            url=self._url("/api/gateway/sandbox/generate"),
            body=body,
            timeout_s=timeout_s,
            label="sandbox_generate failed",
        )

    def submit_command(self, *, command: Dict[str, Any]) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "command_id": str(command.get("command_id") or "").strip(),
            "run_id": str(command.get("run_id") or "").strip(),
            "type": str(command.get("type") or "").strip(),
            "payload": command.get("payload") if isinstance(command.get("payload"), dict) else {},
        }
        if not body["command_id"] or not body["run_id"] or not body["type"]:
            raise ValueError("submit_command: command_id, run_id, and type are required")
        for k in ("ts", "client_id"):
            v = command.get(k)
            if isinstance(v, str) and v.strip():
                body[k] = v.strip()
        return self._request_json(
            method="POST",
            url=self._url("/api/gateway/commands"),
            body=body,
            label="submit_command failed",
        )

    def submit_wait_response(self, *, run_id: str, wait_key: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Answer a run's pending wait: a ``resume`` command carrying
        ``{wait_key, payload}`` on the WAITING run (the one path every wait
        answer takes — tool approvals, ask-user, and waits of automation
        occurrences the Assistant never started)."""
        command = wait_response_command(run_id=run_id, wait_key=wait_key, payload=payload)
        receipt = self.submit_command(command=command)
        if not isinstance(receipt, dict) or not (
            receipt.get("accepted") is True or receipt.get("duplicate") is True
        ):
            raise RuntimeError("The gateway did not acknowledge the wait answer")
        if receipt.get("command_id") and receipt["command_id"] != command["command_id"]:
            raise RuntimeError("The gateway acknowledged a different command")
        return receipt

    def _submit_run_command(self, *, run_id: str, type_: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError(f"{type_}: run_id is required")
        return self.submit_command(
            command={
                "command_id": uuid.uuid4().hex,
                "run_id": rid,
                "type": type_,
                "payload": dict(payload or {}),
            }
        )

    def pause_run(self, *, run_id: str, reason: str = "") -> Dict[str, Any]:
        """Pause a run (tree-wide, durable). Takes effect at the next step boundary."""
        payload = {"reason": reason} if str(reason or "").strip() else {}
        return self._submit_run_command(run_id=run_id, type_="pause", payload=payload)

    def resume_run(self, *, run_id: str) -> Dict[str, Any]:
        """Resume a previously paused run (tree-wide)."""
        return self._submit_run_command(run_id=run_id, type_="resume")

    def cancel_run(self, *, run_id: str, reason: str = "") -> Dict[str, Any]:
        """Cancel a run (tree-wide, terminal)."""
        payload = {"reason": reason} if str(reason or "").strip() else {}
        return self._submit_run_command(run_id=run_id, type_="cancel", payload=payload)

    def inject_guidance(self, *, run_id: str, guidance: str) -> Dict[str, Any]:
        """Steer a running agent: the guidance lands in the durable inbox of the run
        (and its descendants) and folds into the next reasoning cycle."""
        text = str(guidance or "").strip()
        if not text:
            raise ValueError("inject_guidance: guidance is required")
        return self._submit_run_command(run_id=run_id, type_="inject_guidance", payload={"guidance": text})

    def attachments_ingest(self, *, session_id: str, path: str, scope: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        sid = str(session_id or "").strip()
        p = str(path or "").strip()
        if not sid:
            raise ValueError("attachments_ingest: session_id is required")
        if not p:
            raise ValueError("attachments_ingest: path is required")
        body: Dict[str, Any] = {"session_id": sid, "path": p}
        if scope and isinstance(scope, dict):
            body.update({k: v for k, v in scope.items() if isinstance(v, str) and v.strip()})
        return self._request_json(
            method="POST",
            url=self._url("/api/gateway/attachments/ingest"),
            body=body,
            label="attachments_ingest failed",
        )

    def attachments_upload(
        self,
        *,
        session_id: str,
        file_path: str,
        filename: Optional[str] = None,
        content_type: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        sid = str(session_id or "").strip()
        if not sid:
            raise ValueError("attachments_upload: session_id is required")
        p = str(file_path or "").strip()
        if not p:
            raise ValueError("attachments_upload: file_path is required")
        with open(p, "rb") as f:
            data = f.read()
        name = filename or os.path.basename(p) or "upload.bin"
        ctype = content_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
        if not content_type:
            warnings.warn("#FALLBACK: attachments_upload content_type missing; using application/octet-stream")
        body, content_type_header = _encode_multipart(
            fields={"session_id": sid},
            files=[("file", name, ctype, data)],
        )
        headers = self._headers(mutating=True, extra={"Content-Type": content_type_header})
        req = urllib.request.Request(self._url("/api/gateway/attachments/upload"), data=body, method="POST", headers=headers)
        timeout = self._cfg.timeout_s if timeout_s is None else float(timeout_s)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read() or b""
                text = _decode_bytes(raw, label="attachments_upload")
                return _parse_json(text, label="attachments_upload")
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="attachments_upload failed")
            raise GatewayHttpError(
                f"attachments_upload failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )

    def audio_transcribe(
        self,
        *,
        run_id: str,
        audio_artifact: Dict[str, Any],
        request_id: Optional[str] = None,
        language: Optional[str] = None,
        model: Optional[str] = None,
        provider: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("audio_transcribe: run_id is required")
        body: Dict[str, Any] = {"audio_artifact": audio_artifact}
        if request_id:
            body["request_id"] = str(request_id)
        if language:
            body["language"] = str(language)
        if model:
            body["model"] = str(model)
        if provider:
            body["provider"] = str(provider)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/audio/transcribe"),
            body=body,
            timeout_s=timeout_s,
            label="audio_transcribe failed",
        )

    def voice_tts(
        self,
        *,
        run_id: str,
        text: str,
        provider: Optional[str] = None,
        voice: Optional[str] = None,
        fmt: Optional[str] = None,
        request_id: Optional[str] = None,
        model: Optional[str] = None,
        profile: Optional[str] = None,
        quality_preset: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("voice_tts: run_id is required")
        body: Dict[str, Any] = {"text": str(text or "")}
        if provider:
            body["provider"] = str(provider)
        if voice:
            body["voice"] = str(voice)
        if fmt:
            body["format"] = str(fmt)
        if request_id:
            body["request_id"] = str(request_id)
        if model:
            body["model"] = str(model)
        if profile:
            body["profile"] = str(profile)
        if quality_preset:
            body["quality_preset"] = str(quality_preset)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/voice/tts"),
            body=body,
            timeout_s=timeout_s,
            label="voice_tts failed",
        )

    def voice_tts_stream(
        self,
        *,
        run_id: str,
        text: str,
        provider: Optional[str] = None,
        voice: Optional[str] = None,
        fmt: Optional[str] = None,
        request_id: Optional[str] = None,
        model: Optional[str] = None,
        profile: Optional[str] = None,
        quality_preset: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ):
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("voice_tts_stream: run_id is required")
        body: Dict[str, Any] = {"text": str(text or "")}
        if provider:
            body["provider"] = str(provider)
        if voice:
            body["voice"] = str(voice)
        if fmt:
            body["format"] = str(fmt)
        if request_id:
            body["request_id"] = str(request_id)
        if model:
            body["model"] = str(model)
        if profile:
            body["profile"] = str(profile)
        if quality_preset:
            body["quality_preset"] = str(quality_preset)

        data = json.dumps(body).encode("utf-8")
        headers = self._headers()
        headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            self._url(f"/api/gateway/runs/{rid}/voice/tts/stream"),
            data=data,
            method="POST",
            headers=headers,
        )

        def _events():
            try:
                with urllib.request.urlopen(req, timeout=float(timeout_s or self._cfg.timeout_s)) as resp:
                    for raw_line in resp:
                        line = _decode_bytes(bytes(raw_line or b""), label="voice_tts_stream failed").strip()
                        if not line:
                            continue
                        parsed = _parse_json(line, label="voice_tts_stream failed")
                        if isinstance(parsed, dict):
                            yield parsed
            except urllib.error.HTTPError as e:
                body_text = _read_error(e, label="voice_tts_stream failed")
                raise GatewayHttpError(
                    f"voice_tts_stream failed: {body_text}",
                    status=int(getattr(e, "code", 0) or 0),
                    retry_after_s=_retry_after_s(dict(e.headers)),
                    body_text=body_text,
                )

        return _events()

    def image_generate(
        self,
        *,
        run_id: str,
        prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        image_provider: Optional[str] = None,
        image_model: Optional[str] = None,
        size: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        fmt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
        seed: Optional[int] = None,
        steps: Optional[int] = None,
        guidance_scale: Optional[float] = None,
        guidance_2: Optional[float] = None,
        count: Optional[int] = None,
        n: Optional[int] = None,
        seeds: Optional[List[int]] = None,
        lora_adapters: Optional[List[Dict[str, Any]]] = None,
        quality: Optional[str] = None,
        style: Optional[str] = None,
        request_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        options: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("image_generate: run_id is required")
        body: Dict[str, Any] = {"prompt": str(prompt or "")}
        optional: Dict[str, Any] = {
            "provider": provider,
            "model": model,
            "image_provider": image_provider,
            "image_model": image_model,
            "size": size,
            "width": width,
            "height": height,
            "negative_prompt": negative_prompt,
            "seed": seed,
            "steps": steps,
            "guidance_scale": guidance_scale,
            "guidance_2": guidance_2,
            "count": count,
            "n": n,
            "seeds": seeds,
            "lora_adapters": lora_adapters,
            "quality": quality,
            "style": style,
            "request_id": request_id,
            "extra": extra,
        }
        _apply_optional_fields(body, optional)
        _merge_media_options(
            body,
            options,
            allowed_keys=(
                "size",
                "width",
                "height",
                "format",
                "negative_prompt",
                "seed",
                "steps",
                "guidance_scale",
                "guidance_2",
                "count",
                "n",
                "seeds",
                "lora_adapters",
                "quality",
                "style",
                "extra",
            ),
        )
        if fmt is not None:
            body["format"] = str(fmt)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/images/generate"),
            body=body,
            timeout_s=max(float(self._cfg.timeout_s), 180.0) if timeout_s is None else float(timeout_s),
            label="image_generate failed",
        )

    def image_edit(
        self,
        *,
        run_id: str,
        prompt: str,
        image_artifact: Dict[str, Any],
        mask_artifact: Optional[Dict[str, Any]] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        image_provider: Optional[str] = None,
        image_model: Optional[str] = None,
        strength: Optional[float] = None,
        fmt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
        seed: Optional[int] = None,
        steps: Optional[int] = None,
        guidance_scale: Optional[float] = None,
        guidance_2: Optional[float] = None,
        count: Optional[int] = None,
        n: Optional[int] = None,
        seeds: Optional[List[int]] = None,
        lora_adapters: Optional[List[Dict[str, Any]]] = None,
        request_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        options: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("image_edit: run_id is required")
        body: Dict[str, Any] = {
            "prompt": str(prompt or ""),
            "image_artifact": dict(image_artifact or {}),
        }
        optional: Dict[str, Any] = {
            "mask_artifact": dict(mask_artifact or {}) if isinstance(mask_artifact, dict) else None,
            "provider": provider,
            "model": model,
            "image_provider": image_provider,
            "image_model": image_model,
            "strength": strength,
            "negative_prompt": negative_prompt,
            "seed": seed,
            "steps": steps,
            "guidance_scale": guidance_scale,
            "guidance_2": guidance_2,
            "count": count,
            "n": n,
            "seeds": seeds,
            "lora_adapters": lora_adapters,
            "request_id": request_id,
            "extra": extra,
        }
        _apply_optional_fields(body, optional)
        _merge_media_options(
            body,
            options,
            allowed_keys=(
                "format",
                "strength",
                "negative_prompt",
                "seed",
                "steps",
                "guidance_scale",
                "guidance_2",
                "count",
                "n",
                "seeds",
                "lora_adapters",
                "extra",
            ),
        )
        if fmt is not None:
            body["format"] = str(fmt)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/images/edit"),
            body=body,
            timeout_s=max(float(self._cfg.timeout_s), 180.0) if timeout_s is None else float(timeout_s),
            label="image_edit failed",
        )

    def image_upscale(
        self,
        *,
        run_id: str,
        image_artifact: Dict[str, Any],
        image_provider: Optional[str] = None,
        image_model: Optional[str] = None,
        resolution: Optional[str] = None,
        softness: Optional[float] = None,
        quantize: Optional[int] = None,
        vae_tiling: Optional[bool] = None,
        fmt: Optional[str] = None,
        request_id: Optional[str] = None,
        options: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("image_upscale: run_id is required")
        body: Dict[str, Any] = {
            "image_artifact": dict(image_artifact or {}),
        }
        optional: Dict[str, Any] = {
            "image_provider": image_provider,
            "image_model": image_model,
            "resolution": resolution,
            "softness": softness,
            "quantize": quantize,
            "vae_tiling": vae_tiling,
            "request_id": request_id,
        }
        _apply_optional_fields(body, optional)
        _merge_media_options(
            body,
            options,
            allowed_keys=("format", "resolution", "softness", "quantize", "vae_tiling"),
        )
        if fmt is not None:
            body["format"] = str(fmt)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/images/upscale"),
            body=body,
            timeout_s=max(float(self._cfg.timeout_s), 180.0) if timeout_s is None else float(timeout_s),
            label="image_upscale failed",
        )

    def video_generate(
        self,
        *,
        run_id: str,
        prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        video_provider: Optional[str] = None,
        video_model: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        frames: Optional[int] = None,
        fps: Optional[int] = None,
        fmt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
        seed: Optional[int] = None,
        steps: Optional[int] = None,
        guidance_scale: Optional[float] = None,
        guidance_2: Optional[float] = None,
        flow_shift: Optional[float] = None,
        count: Optional[int] = None,
        n: Optional[int] = None,
        seeds: Optional[List[int]] = None,
        lora_adapters: Optional[List[Dict[str, Any]]] = None,
        request_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        options: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("video_generate: run_id is required")
        body: Dict[str, Any] = {"prompt": str(prompt or "")}
        optional: Dict[str, Any] = {
            "provider": provider,
            "model": model,
            "video_provider": video_provider,
            "video_model": video_model,
            "width": width,
            "height": height,
            "frames": frames,
            "fps": fps,
            "negative_prompt": negative_prompt,
            "seed": seed,
            "steps": steps,
            "guidance_scale": guidance_scale,
            "guidance_2": guidance_2,
            "flow_shift": flow_shift,
            "count": count,
            "n": n,
            "seeds": seeds,
            "lora_adapters": lora_adapters,
            "request_id": request_id,
            "extra": extra,
        }
        _apply_optional_fields(body, optional)
        _merge_media_options(
            body,
            options,
            allowed_keys=(
                "width",
                "height",
                "frames",
                "fps",
                "format",
                "negative_prompt",
                "seed",
                "steps",
                "guidance_scale",
                "guidance_2",
                "flow_shift",
                "count",
                "n",
                "seeds",
                "lora_adapters",
                "extra",
            ),
        )
        if fmt is not None:
            body["format"] = str(fmt)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/videos/generate"),
            body=body,
            timeout_s=max(float(self._cfg.timeout_s), 180.0) if timeout_s is None else float(timeout_s),
            label="video_generate failed",
        )

    def video_from_image(
        self,
        *,
        run_id: str,
        prompt: str,
        image_artifact: Dict[str, Any],
        provider: Optional[str] = None,
        model: Optional[str] = None,
        video_provider: Optional[str] = None,
        video_model: Optional[str] = None,
        width: Optional[int] = None,
        height: Optional[int] = None,
        frames: Optional[int] = None,
        fps: Optional[int] = None,
        fmt: Optional[str] = None,
        negative_prompt: Optional[str] = None,
        seed: Optional[int] = None,
        steps: Optional[int] = None,
        guidance_scale: Optional[float] = None,
        guidance_2: Optional[float] = None,
        flow_shift: Optional[float] = None,
        strength: Optional[float] = None,
        count: Optional[int] = None,
        n: Optional[int] = None,
        seeds: Optional[List[int]] = None,
        lora_adapters: Optional[List[Dict[str, Any]]] = None,
        request_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        options: Optional[Dict[str, Any]] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("video_from_image: run_id is required")
        body: Dict[str, Any] = {
            "prompt": str(prompt or ""),
            "image_artifact": dict(image_artifact or {}),
        }
        optional: Dict[str, Any] = {
            "provider": provider,
            "model": model,
            "video_provider": video_provider,
            "video_model": video_model,
            "width": width,
            "height": height,
            "frames": frames,
            "fps": fps,
            "negative_prompt": negative_prompt,
            "seed": seed,
            "steps": steps,
            "guidance_scale": guidance_scale,
            "guidance_2": guidance_2,
            "flow_shift": flow_shift,
            "strength": strength,
            "count": count,
            "n": n,
            "seeds": seeds,
            "lora_adapters": lora_adapters,
            "request_id": request_id,
            "extra": extra,
        }
        _apply_optional_fields(body, optional)
        _merge_media_options(
            body,
            options,
            allowed_keys=(
                "width",
                "height",
                "frames",
                "fps",
                "format",
                "negative_prompt",
                "seed",
                "steps",
                "guidance_scale",
                "guidance_2",
                "flow_shift",
                "strength",
                "count",
                "n",
                "seeds",
                "lora_adapters",
                "extra",
            ),
        )
        if fmt is not None:
            body["format"] = str(fmt)
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/videos/from_image"),
            body=body,
            timeout_s=max(float(self._cfg.timeout_s), 180.0) if timeout_s is None else float(timeout_s),
            label="video_from_image failed",
        )

    def music_generate(
        self,
        *,
        run_id: str,
        prompt: str,
        task: str = "text_to_music",
        music_provider: Optional[str] = None,
        music_model: Optional[str] = None,
        fmt: str = "wav",
        request_id: Optional[str] = None,
        lyrics: Optional[str] = None,
        timeout_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("music_generate: run_id is required")
        body: Dict[str, Any] = {
            "prompt": str(prompt or ""),
            "task": str(task or "text_to_music"),
            "format": str(fmt or "wav"),
        }
        optional: Dict[str, Any] = {
            "music_provider": music_provider,
            "music_model": music_model,
            "request_id": request_id,
            "lyrics": lyrics,
        }
        for key, value in optional.items():
            if value is None:
                continue
            if isinstance(value, str) and not value.strip():
                continue
            body[key] = value
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/runs/{rid}/music/generate"),
            body=body,
            timeout_s=max(float(self._cfg.timeout_s), 180.0) if timeout_s is None else float(timeout_s),
            label="music_generate failed",
        )

    def session_prompt_cache_status(
        self,
        *,
        session_id: str,
        provider: str,
        model: str,
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        flow_id: Optional[str] = None,
        template_id: Optional[str] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        sid = str(session_id or "").strip()
        if not sid:
            raise ValueError("session_prompt_cache_status: session_id is required")
        query: Dict[str, Any] = {
            "provider": str(provider or "").strip(),
            "model": str(model or "").strip(),
            "version": int(version or 1),
        }
        if not query["provider"] or not query["model"]:
            raise ValueError("session_prompt_cache_status: provider and model are required")
        for key, value in {
            "bundle_id": bundle_id,
            "bundle_version": bundle_version,
            "flow_id": flow_id,
            "template_id": template_id,
        }.items():
            if isinstance(value, str) and value.strip():
                query[key] = value.strip()
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/sessions/{sid}/prompt_cache/status", query=query),
            label="session_prompt_cache_status failed",
        )

    def session_prompt_cache_prepare(
        self,
        *,
        session_id: str,
        provider: str,
        model: str,
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        flow_id: Optional[str] = None,
        template_id: Optional[str] = None,
        modules: Optional[List[Dict[str, Any]]] = None,
        system_prompt: Optional[str] = None,
        workflow_instructions: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        pinned_attachments: Optional[List[Dict[str, Any]]] = None,
        make_default: bool = False,
        ttl_s: Optional[float] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        body = self._session_prompt_cache_body(
            provider=provider,
            model=model,
            bundle_id=bundle_id,
            bundle_version=bundle_version,
            flow_id=flow_id,
            template_id=template_id,
            modules=modules,
            system_prompt=system_prompt,
            workflow_instructions=workflow_instructions,
            tools=tools,
            pinned_attachments=pinned_attachments,
            make_default=make_default,
            ttl_s=ttl_s,
            version=version,
        )
        return self._session_prompt_cache_post(
            session_id=session_id,
            operation="prepare",
            body=body,
            label="session_prompt_cache_prepare failed",
        )

    def session_prompt_cache_clear(
        self,
        *,
        session_id: str,
        provider: str,
        model: str,
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        flow_id: Optional[str] = None,
        template_id: Optional[str] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        body = self._session_prompt_cache_body(
            provider=provider,
            model=model,
            bundle_id=bundle_id,
            bundle_version=bundle_version,
            flow_id=flow_id,
            template_id=template_id,
            version=version,
        )
        return self._session_prompt_cache_post(
            session_id=session_id,
            operation="clear",
            body=body,
            label="session_prompt_cache_clear failed",
        )

    def session_prompt_cache_rebuild(
        self,
        *,
        session_id: str,
        provider: str,
        model: str,
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        flow_id: Optional[str] = None,
        template_id: Optional[str] = None,
        modules: Optional[List[Dict[str, Any]]] = None,
        system_prompt: Optional[str] = None,
        workflow_instructions: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        pinned_attachments: Optional[List[Dict[str, Any]]] = None,
        make_default: bool = False,
        ttl_s: Optional[float] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        body = self._session_prompt_cache_body(
            provider=provider,
            model=model,
            bundle_id=bundle_id,
            bundle_version=bundle_version,
            flow_id=flow_id,
            template_id=template_id,
            modules=modules,
            system_prompt=system_prompt,
            workflow_instructions=workflow_instructions,
            tools=tools,
            pinned_attachments=pinned_attachments,
            make_default=make_default,
            ttl_s=ttl_s,
            version=version,
        )
        return self._session_prompt_cache_post(
            session_id=session_id,
            operation="rebuild",
            body=body,
            label="session_prompt_cache_rebuild failed",
        )

    def _session_prompt_cache_body(
        self,
        *,
        provider: str,
        model: str,
        bundle_id: Optional[str] = None,
        bundle_version: Optional[str] = None,
        flow_id: Optional[str] = None,
        template_id: Optional[str] = None,
        modules: Optional[List[Dict[str, Any]]] = None,
        system_prompt: Optional[str] = None,
        workflow_instructions: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
        pinned_attachments: Optional[List[Dict[str, Any]]] = None,
        make_default: bool = False,
        ttl_s: Optional[float] = None,
        version: int = 1,
    ) -> Dict[str, Any]:
        body: Dict[str, Any] = {
            "provider": str(provider or "").strip(),
            "model": str(model or "").strip(),
            "version": int(version or 1),
        }
        if not body["provider"] or not body["model"]:
            raise ValueError("session prompt-cache: provider and model are required")
        optional: Dict[str, Any] = {
            "bundle_id": bundle_id,
            "bundle_version": bundle_version,
            "flow_id": flow_id,
            "template_id": template_id,
            "modules": modules,
            "system_prompt": system_prompt,
            "workflow_instructions": workflow_instructions,
            "tools": tools,
            "pinned_attachments": pinned_attachments,
            "make_default": bool(make_default),
            "ttl_s": ttl_s,
        }
        for key, value in optional.items():
            if value is None:
                continue
            if isinstance(value, str) and not value.strip():
                continue
            if isinstance(value, list) and not value:
                continue
            if key == "make_default" and value is False:
                continue
            body[key] = value
        return body

    def _session_prompt_cache_post(
        self,
        *,
        session_id: str,
        operation: str,
        body: Dict[str, Any],
        label: str,
    ) -> Dict[str, Any]:
        sid = str(session_id or "").strip()
        op = str(operation or "").strip()
        if not sid:
            raise ValueError(f"{label}: session_id is required")
        if op not in {"prepare", "clear", "rebuild"}:
            raise ValueError(f"{label}: invalid operation")
        return self._request_json(
            method="POST",
            url=self._url(f"/api/gateway/sessions/{sid}/prompt_cache/{op}"),
            body=body,
            label=label,
        )

    def list_run_artifacts(self, *, run_id: str, limit: int = 200) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("list_run_artifacts: run_id is required")
        query = {"limit": max(1, int(limit))}
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/runs/{rid}/artifacts", query=query),
            label="list_run_artifacts failed",
        )

    def get_run_artifact_metadata(self, *, run_id: str, artifact_id: str) -> Dict[str, Any]:
        rid = str(run_id or "").strip()
        aid = str(artifact_id or "").strip()
        if not rid:
            raise ValueError("get_run_artifact_metadata: run_id is required")
        if not aid:
            raise ValueError("get_run_artifact_metadata: artifact_id is required")
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/runs/{rid}/artifacts/{aid}"),
            label="get_run_artifact_metadata failed",
        )

    def download_run_artifact_content(
        self,
        *,
        run_id: str,
        artifact_id: str,
        max_bytes: int = 25_000_000,
        timeout_s: Optional[float] = None,
    ) -> Tuple[bytes, str]:
        rid = str(run_id or "").strip()
        aid = str(artifact_id or "").strip()
        if not rid:
            raise ValueError("download_run_artifact_content: run_id is required")
        if not aid:
            raise ValueError("download_run_artifact_content: artifact_id is required")
        url = self._url(f"/api/gateway/runs/{rid}/artifacts/{aid}/content")
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        timeout = self._cfg.timeout_s if timeout_s is None else float(timeout_s)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read() or b""
                if int(max_bytes) > 0 and len(raw) > int(max_bytes):
                    raise RuntimeError(f"Artifact too large ({len(raw)} bytes > {int(max_bytes)} bytes)")
                content_type = str(resp.headers.get("content-type") or "").strip() or "application/octet-stream"
                return raw, content_type
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="download_run_artifact_content failed")
            raise GatewayHttpError(
                f"download_run_artifact_content failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )

    def get_run_workspace(self, *, run_id: str, timeout_s: Optional[float] = None) -> Dict[str, Any]:
        """``GET /runs/{id}/workspace``: the run's folder on the gateway host
        (``workspace_root``), whether it ``exists`` and whether this caller sits
        on that host (``host.caller_is_this_machine``)."""
        rid = str(run_id or "").strip()
        if not rid:
            raise ValueError("get_run_workspace: run_id is required")
        return self._request_json(
            method="GET",
            url=self._url(f"/api/gateway/runs/{quote(rid, safe='')}/workspace"),
            label="get_run_workspace failed",
            timeout_s=timeout_s,
        )

    def download_run_workspace_file(
        self,
        *,
        run_id: str,
        path: str,
        max_bytes: int = 25_000_000,
        timeout_s: Optional[float] = None,
    ) -> Tuple[bytes, str]:
        """``GET /runs/{id}/workspace/content?path=``: one file of the run's
        workspace (``path`` relative to it), for a client on another machine."""
        rid = str(run_id or "").strip()
        rel = str(path or "").strip()
        if not rid:
            raise ValueError("download_run_workspace_file: run_id is required")
        if not rel:
            raise ValueError("download_run_workspace_file: path is required")
        url = self._url(f"/api/gateway/runs/{quote(rid, safe='')}/workspace/content", query={"path": rel})
        req = urllib.request.Request(url, headers=self._headers(), method="GET")
        timeout = self._cfg.timeout_s if timeout_s is None else float(timeout_s)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                limit = int(max_bytes)
                raw = resp.read(limit + 1 if limit > 0 else -1) or b""
                if limit > 0 and len(raw) > limit:
                    raise RuntimeError(f"Workspace file too large (over {limit} bytes)")
                content_type = str(resp.headers.get("content-type") or "").strip() or "application/octet-stream"
                return raw, content_type
        except urllib.error.HTTPError as e:
            body_text = _read_error(e, label="download_run_workspace_file failed")
            raise GatewayHttpError(
                f"download_run_workspace_file failed: {body_text}",
                status=int(getattr(e, "code", 0) or 0),
                retry_after_s=_retry_after_s(dict(e.headers)),
                body_text=body_text,
            )
