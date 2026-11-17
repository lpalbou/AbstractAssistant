"""
Gateway worker for AbstractAssistant.

Runs gateway ledger replay + streaming in a background QThread.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import warnings
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

try:
    from PyQt5.QtCore import QThread, pyqtSignal
except Exception:  # pragma: no cover - Qt binding fallback
    try:
        from PySide2.QtCore import QThread, Signal as pyqtSignal
    except Exception:
        from PyQt6.QtCore import QThread, pyqtSignal

from ..core.mentions import (
    Mention,
    MentionAnswer,
    MentionDelivery,
    MentionRequest,
    MentionResend,
    MentionsSummary,
    deliver_mentions,
    mention_answer_from,
    mention_answer_metadata,
    mention_message_key,
    mention_resend,
    mentioned_entities,
    pending_mentions,
    start_run_mentions,
    view_agent_not_addressed,
)
from ..gateway import build_run_input_data
from ..gateway.client import wait_answer_payload, wait_response_command
from ..gateway.history_seed import seed_messages_from_history_bundle
from ..gateway.live_deltas import ASSISTANT_DELTA
from ..gateway.replay_view import (
    ViewProjector,
    final_fallback_event,
    finished_llm_calls,
    follow_run,
    stats_from_view,
)

logger = logging.getLogger(__name__)


class GatewayWorker(QThread):
    """Worker thread that drives a gateway-first run.

    The run is read as AbstractRuntime's replay view (served by the gateway, or folded here
    from its ledger on a gateway before 0.17.0) and projected onto the palette's events
    (`gateway.replay_view`); the reply being written comes from the live text stream."""

    event_emitted = pyqtSignal(object)  # dict payloads
    # Fatal: the follower is finished. The palette tears the worker down.
    error_occurred = pyqtSignal(str)
    # Non-fatal: something the user should know (a wait answer that did not
    # reach the gateway) while the follower keeps running. Never tear down.
    warning_occurred = pyqtSignal(str)
    # `@entity` mentions (core/mentions.py has the whole API and its order), for one message:
    # mention_asked(Mention) -> mention_answered(Mention, MentionAnswer) | mention_skipped(Mention,
    # sentence) per entity, in order; then mentions_done(MentionsSummary) once, before `finished`.
    mention_asked = pyqtSignal(object)
    mention_answered = pyqtSignal(object, object)
    mention_skipped = pyqtSignal(object, str)
    mentions_done = pyqtSignal(object)
    # Class-level default so a worker built via __new__ (tests) still reads
    # "gateway default" (nothing sent).
    _stream: Optional[bool] = None
    # The composer's chips for this message (`set_mentions`); none = today's send.
    _mentions: Tuple[Mention, ...] = ()
    _mention_resend: Optional[MentionResend] = None

    def __init__(
        self,
        *,
        llm_manager,
        user_text: str,
        attachments: Optional[List[str]] = None,
        system_prompt_extra: Optional[str] = None,
        allowed_tools: Optional[List[str]] = None,
        tool_policy: Optional[Dict[str, Any]] = None,
        append_user_message: bool = True,
        bundle_id: str,
        flow_id: str,
        bundle_version: str = "",
        registry_scope: str = "",
        interface: str = "",
        attach_run_id: Optional[str] = None,
        primary_image_artifact: Optional[Dict[str, Any]] = None,
        provider_override: Optional[str] = None,
        model_override: Optional[str] = None,
        base_url_override: Optional[str] = None,
        media_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
        thinking: str = "",
        speculation: Any = None,
        model_options_guard: Optional[Callable[[str, Any], Tuple[str, Any]]] = None,
        stream: Optional[bool] = None,
        workspace_root: str = "",
        debug: bool = False,
    ) -> None:
        super().__init__()
        self._llm_manager = llm_manager
        self._gateway = None
        self._user_text = str(user_text or "")
        self._attachments = list(attachments or [])
        self._system_prompt_extra = str(system_prompt_extra) if system_prompt_extra else ""
        self._allowed_tools = list(allowed_tools) if allowed_tools is not None else None
        self._tool_policy = dict(tool_policy) if isinstance(tool_policy, dict) else None
        self._append_user_message = bool(append_user_message)
        self._bundle_id = str(bundle_id or "").strip()
        self._flow_id = str(flow_id or "").strip()
        self._bundle_version = str(bundle_version or "").strip()
        self._registry_scope = str(registry_scope or "").strip()
        # Set with flow_id "@default": the gateway resolves its default for
        # this agent interface at run start (contract D).
        self._interface = str(interface or "").strip()
        # LOCAL provider/model override for the chat text route (never a gateway
        # mutation): both must be set to take effect (a half-pin is dropped).
        self._provider_override = str(provider_override or "").strip()
        self._model_override = str(model_override or "").strip()
        self._base_url_override = str(base_url_override or "").strip()
        # LOCAL media route overrides ({route_key: {provider, model}}) — ride
        # the managed workflow's media input pins per run.
        self._media_overrides = dict(media_overrides) if isinstance(media_overrides, dict) else None
        # Run scope: reasoning effort (`_runtime.thinking`) and the local
        # workspace grant; blanks are omitted from the run input.
        self._thinking = str(thinking or "").strip().lower()
        from abstractassistant.speculation import normalize_speculation
        self._speculation = normalize_speculation(speculation)
        # The send-time guard (controller.sendable_model_options): keeps only the reasoning
        # level and MTP value the run's model can use. Network work, so it runs in `run()`.
        self._model_options_guard = model_options_guard
        # Live replies (`_runtime.stream`): None = the gateway's default
        # (nothing sent), True/False = this app's explicit choice.
        if stream is not None and not isinstance(stream, bool):
            raise ValueError(f"stream must be None, True or False, not {stream!r}")
        self._stream = stream
        self._workspace_root = str(workspace_root or "").strip()
        self._debug = bool(debug)
        self._attach_run_id = str(attach_run_id or "").strip()
        self._primary_image_artifact = (
            dict(primary_image_artifact)
            if isinstance(primary_image_artifact, dict) and str(primary_image_artifact.get("$artifact") or "").strip()
            else None
        )

        self._pending_tool_approval_wait: Optional[Dict[str, str]] = None
        self._pending_ask_user_wait: Optional[Dict[str, str]] = None
        self._offline = False
        self._root_run_id = ""
        self._view_stats: Optional[Dict[str, Any]] = None
        self._run_activity_by_run: Dict[str, str] = {}
        self._output_artifact_candidates: List[tuple[str, str]] = []
        self._seen_output_artifacts: set[tuple[str, str]] = set()
        self._finished_llm_calls: set[str] = set()

    def set_mentions(self, mentions: Sequence[Mention], *, resend: Optional[MentionResend] = None) -> None:
        """The composer's chips for this message, BEFORE `start()` (core/mentions.py, "The worker API").

        `mentions`: the send's chips in text order (`Mention`; `@agent` is kind "agent"). `resend`: the
        `MentionsSummary.resend` a previous send of this chat handed back; used only when this message
        is the same words again with chips and no `@agent` (then only those mentions are asked: no
        upload, no new turn, no transcript row for the words)."""
        if self.isRunning():
            raise RuntimeError("set_mentions() must be called before the worker starts.")
        chips = tuple(mentions or ())
        for chip in chips:
            if not isinstance(chip, Mention):
                raise TypeError(f"A mention is a core.mentions.Mention, not {type(chip).__name__}.")
        if resend is not None and not isinstance(resend, MentionResend):
            raise TypeError(f"resend is a core.mentions.MentionResend, not {type(resend).__name__}.")
        self._mentions = chips
        self._mention_resend = resend

    def provide_tool_approval(
        self,
        approved: bool,
        *,
        run_id: Optional[str] = None,
        wait_key: Optional[str] = None,
    ) -> None:
        """Answer a tool-approval wait.

        Callers should pass the ``run_id``/``wait_key`` carried by the
        ``tool_request`` event so the answer targets that exact wait. Without
        them, the last observed wait is used (#FALLBACK) — a second approval
        request arriving while a dialog is open would overwrite that slot and
        misroute the answer.
        """
        rid = str(run_id or "").strip()
        key = str(wait_key or "").strip()
        # Require BOTH kwargs to key by identity; a lone kwarg (XOR) would
        # stitch a mixed run_id/wait_key from the pending slot and could clear
        # the wrong record — treat it as unkeyed and fall back wholesale.
        if not (rid and key):
            wait = dict(self._pending_tool_approval_wait or {})
            rid = str(wait.get("run_id") or "").strip()
            key = str(wait.get("wait_key") or "").strip()
            if rid and key:
                warnings.warn(
                    "#FALLBACK: tool approval answered without explicit run_id/wait_key; "
                    "using last observed wait"
                )
        if not rid or not key:
            return
        pending = self._pending_tool_approval_wait or {}
        if str(pending.get("run_id") or "") == rid and str(pending.get("wait_key") or "") == key:
            self._pending_tool_approval_wait = None
        payload: Dict[str, Any] = wait_answer_payload("tool_approval", bool(approved))
        if not approved:
            payload["reason"] = "Denied by user"
        self.submit_wait_response(run_id=rid, wait_key=key, payload=payload)

    def provide_user_response(
        self,
        response: str,
        *,
        run_id: Optional[str] = None,
        wait_key: Optional[str] = None,
    ) -> None:
        """Answer an ask-user wait (keyed like :meth:`provide_tool_approval`)."""
        rid = str(run_id or "").strip()
        key = str(wait_key or "").strip()
        # Require BOTH kwargs to key by identity (see provide_tool_approval).
        if not (rid and key):
            wait = dict(self._pending_ask_user_wait or {})
            rid = str(wait.get("run_id") or "").strip()
            key = str(wait.get("wait_key") or "").strip()
            if rid and key:
                warnings.warn(
                    "#FALLBACK: ask-user answered without explicit run_id/wait_key; "
                    "using last observed wait"
                )
        if not rid or not key:
            return
        pending = self._pending_ask_user_wait or {}
        if str(pending.get("run_id") or "") == rid and str(pending.get("wait_key") or "") == key:
            self._pending_ask_user_wait = None
        self.submit_wait_response(
            run_id=rid,
            wait_key=key,
            payload=wait_answer_payload("ask_user", str(response or "")),
        )

    def _emit_run_start_failed(self, exc: BaseException) -> None:
        """A turn that never became a run: hand its words and its LOCAL files
        back to the palette (which withdraws the shown turn and refills the
        composer) instead of reporting a run failure."""
        self.event_emitted.emit(
            {
                "type": "run_start_failed",
                "error": str(exc) or exc.__class__.__name__,
                "prompt": self._user_text,
                "attachments": list(self._attachments),
            }
        )

    def _upload_attachments(self, *, session_id: str) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for path in self._attachments:
            if not path:
                continue
            res = self._gateway.attachments_upload(session_id=session_id, file_path=path)
            attachment = res.get("attachment") if isinstance(res, dict) else None
            if not isinstance(attachment, dict) or not str(attachment.get("$artifact") or "").strip():
                raise RuntimeError(f"Attachment upload failed for {path}")
            out.append(dict(attachment))
        return out

    def _attachment_preview_items(
        self, attachments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Uploaded refs paired with the local path they came from.

        Each item carries the gateway's `$artifact` and `run_id` (so the file
        can be fetched back forever) plus `local_path` (so the common case
        needs no fetch at all).
        """
        items: List[Dict[str, Any]] = []
        for index, attachment in enumerate(attachments or []):
            item = dict(attachment) if isinstance(attachment, dict) else {}
            if 0 <= index < len(self._attachments):
                item["local_path"] = str(self._attachments[index])
            items.append(item)
        return items

    def _pick_primary_image_artifact(self, attachments: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        for attachment in attachments:
            if not isinstance(attachment, dict):
                continue
            content_type = str(attachment.get("content_type") or "").strip().lower()
            modality = str(attachment.get("modality") or "").strip().lower()
            if content_type.startswith("image/") or modality == "image":
                return dict(attachment)
        if isinstance(self._primary_image_artifact, dict):
            return dict(self._primary_image_artifact)
        return None

    def _resolve_entrypoint(self) -> Dict[str, str]:
        if self._flow_id == "@default":
            if not self._interface:
                raise RuntimeError("The gateway-default workflow needs an agent interface.")
            # Only the sentinel + interface: the gateway picks the bundle.
            return {"flow_id": "@default", "interface": self._interface}
        if not self._bundle_id or not self._flow_id or not self._bundle_version:
            raise RuntimeError("Published assistant workflow selection is incomplete.")
        # Any scope the gateway resolved (private registry or tenant catalog): the
        # gateway decides which workflows this user may run, never this client.
        scope = str(self._registry_scope or "").strip() or "tenant_catalog"
        return {
            "bundle_id": self._bundle_id,
            "flow_id": self._flow_id,
            "bundle_version": self._bundle_version,
            "registry_scope": scope,
        }

    def _seed_history_from_gateway(self, *, run_id: str) -> None:
        if self._gateway is None or self._llm_manager is None:
            return
        try:
            bundle = self._gateway.get_run_history_bundle(
                run_id=run_id,
                include_subruns=True,
                include_session=True,
                session_turn_limit=200,
                ledger_mode="tail",
                ledger_max_items=2000,
            )
            messages = seed_messages_from_history_bundle(
                bundle,
                include_tool_calls_for_run_id=run_id,
                artifact_loader=lambda rid, aid: self._gateway.download_run_artifact_content(
                    run_id=rid,
                    artifact_id=aid,
                ),
            )
            if messages:
                had_assistant_before = self._session_has_assistant_for_run(run_id)
                changed = bool(self._llm_manager.replace_gateway_messages(messages, last_run_id=run_id))
                if not self._session_has_assistant_for_run(run_id):
                    recovered = self._latest_assistant_seed_for_run(messages, run_id=run_id)
                    if isinstance(recovered, dict) and self._should_append_assistant(
                        str(recovered.get("content") or ""),
                        meta=recovered.get("metadata") if isinstance(recovered.get("metadata"), dict) else None,
                    ):
                        self._llm_manager.append_message(
                            role="assistant",
                            content=str(recovered.get("content") or ""),
                            metadata=recovered.get("metadata") if isinstance(recovered.get("metadata"), dict) else None,
                            ts=str(recovered.get("ts") or ""),
                        )
                        changed = True
                elif not had_assistant_before:
                    changed = True
                self.event_emitted.emit({"type": "history_seeded", "changed": changed})
            else:
                warnings.warn("#REPLAY: history bundle produced no messages; local cache unchanged")
        except Exception as e:
            warnings.warn(f"#REPLAY_DEGRADED: failed to seed history bundle: {e}")
            self.event_emitted.emit(
                {
                    "type": "replay_degraded",
                    "run_id": run_id,
                    "message": f"Gateway history replay failed: {e}",
                }
            )

    def _build_run_activity_summary(self, *, run_id: str, fallback_prompt: str = "") -> str:
        if self._gateway is None:
            return ""
        status = ""
        wait_reason = ""
        try:
            info = self._gateway.get_run(run_id=run_id)
            if isinstance(info, dict):
                status = str(info.get("status") or "").strip().lower()
                waiting = info.get("waiting")
                if isinstance(waiting, dict):
                    wait_reason = str(waiting.get("reason") or "").strip().lower()
        except Exception as e:
            warnings.warn(f"#FALLBACK: failed to load run status for activity: {e}")

        prompt = ""
        try:
            data = self._gateway.get_run_input_data(run_id=run_id)
            input_data = data.get("input_data") if isinstance(data, dict) else None
            if isinstance(input_data, dict):
                prompt = str(input_data.get("prompt") or "")
                if not prompt:
                    ctx = input_data.get("context")
                    if isinstance(ctx, dict):
                        prompt = str(ctx.get("task") or "")
        except Exception as e:
            warnings.warn(f"#FALLBACK: failed to load run input for activity: {e}")

        if not prompt:
            prompt = str(fallback_prompt or "").strip()

        label = "Running"
        if status == "waiting":
            if wait_reason == "tool_approval":
                label = "Waiting for approval"
            elif wait_reason == "ask_user":
                label = "Waiting for input"
            elif wait_reason:
                label = f"Waiting ({wait_reason})"
            else:
                label = "Waiting"
        elif status:
            if status in {"running", "executing"}:
                label = "Running"
            elif status in {"completed", "failed", "cancelled"}:
                label = status.capitalize()
            else:
                label = status.upper()

        suffix = str(run_id or "").strip()
        if suffix:
            short = suffix[-6:] if len(suffix) > 6 else suffix
            label = f"{label} ({short})"

        # The prompt is deliberately NOT echoed into the status line: the user
        # just typed it, and the live activity model replaces this placeholder
        # with the real current step as soon as the first event lands.
        del prompt
        return label

    def _emit_run_activity(self, *, run_id: str, fallback_prompt: str = "") -> None:
        summary = self._build_run_activity_summary(run_id=run_id, fallback_prompt=fallback_prompt)
        if summary:
            self._run_activity_by_run[str(run_id or "").strip()] = summary
            self.event_emitted.emit({"type": "run_activity", "summary": summary, "run_id": run_id})

    @staticmethod
    def _artifact_id_from_value(value: Any) -> str:
        if not isinstance(value, dict):
            return ""
        return str(value.get("$artifact") or value.get("artifact_id") or "").strip()

    def _remember_output_artifact(self, *, run_id: str, artifact_id: str) -> None:
        rid = str(run_id or "").strip()
        aid = str(artifact_id or "").strip()
        if not rid or not aid:
            return
        key = (rid, aid)
        if key in self._seen_output_artifacts:
            return
        self._seen_output_artifacts.add(key)
        self._output_artifact_candidates.append(key)

    @staticmethod
    def _text_from_output_payload(payload: Any) -> str:
        if isinstance(payload, str):
            return payload.strip()
        if isinstance(payload, dict):
            for key in ("answer", "response", "message", "text", "content"):
                value = payload.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
            messages = payload.get("messages")
            if isinstance(messages, list):
                for message in reversed(messages):
                    if not isinstance(message, dict):
                        continue
                    if str(message.get("role") or "").strip() != "assistant":
                        continue
                    text = str(message.get("content") or "").strip()
                    if text:
                        return text
        return ""

    def _resolve_output_artifact_text(self, *, run_id: str, meta: Dict[str, Any]) -> str:
        if self._gateway is None:
            return ""

        preferred_run_ids: List[str] = []
        owner = meta.get("artifact") if isinstance(meta.get("artifact"), dict) else {}
        for candidate in (
            # The run that owns the artifact (the replay view says which) serves it.
            str(owner.get("run_id") or "").strip(),
            str(meta.get("sub_run_id") or "").strip(),
            str(meta.get("artifact_run_id") or "").strip(),
            str(run_id or "").strip(),
        ):
            if candidate and candidate not in preferred_run_ids:
                preferred_run_ids.append(candidate)

        ordered: List[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        explicit_artifact_id = ""
        artifact = meta.get("artifact") if isinstance(meta.get("artifact"), dict) else None
        if isinstance(artifact, dict):
            explicit_artifact_id = self._artifact_id_from_value(artifact)
        if not explicit_artifact_id:
            explicit_artifact_id = str(meta.get("artifact_id") or meta.get("$artifact") or "").strip()
        if explicit_artifact_id:
            for preferred_run_id in preferred_run_ids:
                key = (preferred_run_id, explicit_artifact_id)
                if key not in seen:
                    ordered.append(key)
                    seen.add(key)
        for preferred_run_id in preferred_run_ids:
            for key in reversed(self._output_artifact_candidates):
                if key in seen or key[0] != preferred_run_id:
                    continue
                ordered.append(key)
                seen.add(key)
        for key in reversed(self._output_artifact_candidates):
            if key in seen:
                continue
            ordered.append(key)
            seen.add(key)

        for artifact_run_id, artifact_id in ordered:
            try:
                raw, content_type = self._gateway.download_run_artifact_content(
                    run_id=artifact_run_id,
                    artifact_id=artifact_id,
                    max_bytes=5_000_000,
                    timeout_s=60.0,
                )
            except Exception as e:
                warnings.warn(f"#FALLBACK: failed to load output artifact {artifact_id}: {e}")
                continue

            decoded = raw.decode("utf-8", errors="replace").strip()
            payload: Any = None
            if "json" in str(content_type or "").lower() or decoded.startswith(("{", "[")):
                try:
                    payload = json.loads(decoded)
                except Exception:
                    payload = None

            text = self._text_from_output_payload(payload)
            if not text and decoded and not decoded.startswith(("{", "[")):
                text = decoded
            if not text:
                continue

            meta.setdefault("artifact_run_id", artifact_run_id)
            meta.setdefault("artifact_id", artifact_id)
            meta.setdefault("artifact_content_type", str(content_type or "").strip())
            meta["kind"] = "recovered_output_artifact"
            return text
        return ""

    def _materialize_assistant_content(
        self,
        *,
        run_id: str,
        content: str,
        meta: Optional[Dict[str, Any]],
        final: bool,
    ) -> tuple[str, Dict[str, Any]]:
        text = str(content or "")
        merged_meta = dict(meta or {})
        rid = str(run_id or "").strip()
        if rid:
            merged_meta.setdefault("run_id", rid)
        if text.strip() or not final:
            return text, merged_meta

        recovered = self._resolve_output_artifact_text(run_id=rid, meta=merged_meta)
        if recovered:
            return recovered, merged_meta

        artifact = merged_meta.get("artifact") if isinstance(merged_meta.get("artifact"), dict) else None
        image_artifact = (
            merged_meta.get("image_artifact")
            if isinstance(merged_meta.get("image_artifact"), dict)
            else None
        )
        video_artifact = (
            merged_meta.get("video_artifact")
            if isinstance(merged_meta.get("video_artifact"), dict)
            else None
        )
        audio_artifact = (
            merged_meta.get("audio_artifact")
            if isinstance(merged_meta.get("audio_artifact"), dict)
            else None
        )
        content_type = ""
        for candidate in (image_artifact, video_artifact, audio_artifact, artifact):
            if not isinstance(candidate, dict):
                continue
            content_type = str(candidate.get("content_type") or "").strip().lower()
            if content_type:
                break

        if content_type.startswith("image/") or image_artifact:
            fallback = "Generated image ready."
        elif content_type.startswith("video/") or video_artifact:
            fallback = "Generated video ready."
        elif content_type.startswith("audio/") or audio_artifact:
            fallback = "Generated audio ready."
        else:
            activity = str(self._run_activity_by_run.get(rid) or "").strip()
            if activity:
                merged_meta.setdefault("run_activity", activity)
            merged_meta["kind"] = "runtime_empty_response"
            merged_meta["empty_response"] = True
            return "", merged_meta

        activity = str(self._run_activity_by_run.get(rid) or "").strip()
        if activity:
            merged_meta.setdefault("run_activity", activity)
        merged_meta["kind"] = "fallback_completion"
        merged_meta["empty_response"] = True
        return fallback, merged_meta

    def _submit_resume(self, *, run_id: str, wait_key: str, payload: Dict[str, Any]) -> None:
        self._gateway.submit_command(command=wait_response_command(run_id=str(run_id), wait_key=wait_key, payload=payload))

    def submit_wait_response(self, *, run_id: str, wait_key: str, payload: Dict[str, Any]) -> None:
        """Submit a runtime wait response through Gateway without owning the wait.

        The ledger follower must continue observing Runtime while a local dialog
        is open. This method sends the command as a client action; Runtime then
        records the accepted/resolved state, which all viewers replay.
        """
        rid = str(run_id or "").strip()
        key = str(wait_key or "").strip()
        if not rid or not key:
            return

        def _send() -> None:
            try:
                self._submit_resume(run_id=rid, wait_key=key, payload=dict(payload or {}))
            except Exception as exc:
                # The follower is still alive and still useful; a failed answer
                # submission is a warning to retry, not a reason to tear down
                # the worker (which used to leave later waits unanswerable).
                self.warning_occurred.emit(
                    f"Your answer did not reach the gateway ({exc}). The run is still waiting; try again."
                )

        threading.Thread(target=_send, name="abstractassistant-wait-submit", daemon=True).start()

    def _emit_ui_events(self, *, run_id: str, events: List[Dict[str, Any]]) -> None:
        """Hand the view's UI events to the palette (assistant and tool messages also go to
        the transcript). The view already decided which messages belong to the conversation."""
        for ev in events:
            if isinstance(ev, dict) and run_id:
                ev.setdefault("run_id", run_id)
            typ = ev.get("type") if isinstance(ev, dict) else None
            if typ == "assistant":
                history_changed = False
                try:
                    meta = ev.get("meta") if isinstance(ev.get("meta"), dict) else {}
                    content, meta = self._materialize_assistant_content(
                        run_id=run_id,
                        content=str(ev.get("content") or ""),
                        meta=meta,
                        final=bool(ev.get("final")),
                    )
                    ev["content"] = content
                    if ev.get("repeats_shown"):
                        pass  # the final repeats an answer already in the transcript
                    elif self._should_append_assistant(content, meta=meta):
                        if bool(ev.get("final")):
                            meta = self._meta_with_run_stats(meta, run_id=run_id)
                            ev["meta"] = meta
                        self._llm_manager.append_message(
                            role="assistant",
                            content=content,
                            metadata=meta or None,
                            ts=str(ev.get("ts") or ""),
                        )
                        history_changed = True
                except Exception as e:
                    warnings.warn(f"Failed to append assistant message: {e}")
                ev["history_changed"] = history_changed
                self.event_emitted.emit(ev)
                continue

            if typ == "tool_request":
                wait_key = str(ev.get("wait_key") or "").strip()
                if wait_key:
                    self._pending_tool_approval_wait = {
                        "run_id": str(ev.get("run_id") or run_id or "").strip(),
                        "wait_key": wait_key,
                    }
                self.event_emitted.emit(ev)
                continue

            if typ == "ask_user":
                wait_key = str(ev.get("wait_key") or "").strip()
                if wait_key:
                    self._pending_ask_user_wait = {
                        "run_id": str(ev.get("run_id") or run_id or "").strip(),
                        "wait_key": wait_key,
                    }
                self.event_emitted.emit(ev)
                continue

            if typ == "tool":
                msg = ev.get("message") if isinstance(ev, dict) else None
                if isinstance(msg, dict):
                    try:
                        self._llm_manager.append_message(
                            role="tool",
                            content=str(msg.get("content") or ""),
                            metadata=msg.get("metadata") if isinstance(msg.get("metadata"), dict) else None,
                            ts=str(msg.get("ts") or ""),
                        )
                    except Exception as e:
                        warnings.warn(f"Failed to append tool message: {e}")
                self.event_emitted.emit(ev)
                continue

            self.event_emitted.emit(ev)

    def _follow_view(self, *, run_id: str, attach: bool) -> str:
        """Render the run from its replay view until it is done; return its status.

        The view is AbstractRuntime's reconstruction (the gateway's `/view`, or folded here
        from the ledger on an older gateway, which the status line says). This worker only
        projects its changes onto the palette (`ViewProjector`). An attach shows the
        transcript from the session seed and asks only what is still open. The reply being
        written arrives on the live text stream until its message is committed in the view."""
        projector = ViewProjector()
        state: Dict[str, Any] = {"first": True}

        def _on_mode(mode: str) -> None:
            if mode != "view":
                self.event_emitted.emit(
                    {
                        "type": "replay_mode",
                        "mode": mode,
                        "message": "This gateway has no replay view (AbstractGateway before 0.17.0): "
                        "the app folds the run's ledger with AbstractRuntime's reducer.",
                    }
                )

        def _on_view(view: Dict[str, Any]) -> None:
            if state["first"] and attach:
                projector.suppress_history(view)
            state["first"] = False
            state["status"] = str(view.get("status") or "").strip().lower()
            self._view_stats = stats_from_view(view)
            for art in view.get("artifacts") or []:
                if "output" in str(art.get("path") or ""):
                    self._remember_output_artifact(run_id=str(art.get("run_id") or ""), artifact_id=str(art.get("id") or ""))
            events = projector.project(view)
            with self._live_lock():
                # A call the view holds as finished gets no more live text (S-2.2), decided
                # under the same lock as the delta forwarder, so a late delta never lands
                # after the message that replaces it.
                self._finished_calls().update(finished_llm_calls(view))
                if events:
                    self._emit_ui_events(run_id=str(view.get("root_run_id") or run_id), events=events)

        fold = follow_run(
            gateway=self._gateway,
            run_id=run_id,
            on_view=_on_view,
            should_stop=self.isInterruptionRequested,
            on_offline=self._mark_offline,
            on_online=self._mark_online,
            on_live=self._handle_delta,
            on_mode=_on_mode,
            on_host=lambda paused: self._on_gateway_paused(paused, run_status=state.get("status", "")),
        )
        view = fold.view or {}
        status = str(view.get("status") or "").strip().lower()
        summary: Dict[str, Any] = {}
        if (status == "completed" and not projector.final_shown) or status == "failed":
            # The view has neither the run's output fields nor, for a failed run, the run's
            # OWN reason (its failed steps may include recovered ones): the summary does.
            try:
                got = self._gateway.get_run(run_id=run_id)
                summary = got if isinstance(got, dict) else {}
            except Exception as exc:  # noqa: BLE001
                warnings.warn(f"#FALLBACK: could not read the run summary of {run_id}: {exc}")
        if status == "completed" and not projector.final_shown and view_agent_not_addressed(view):
            # A person's turn no agent was asked to answer (`@entity` without `@agent`): no reply
            # is expected, so no "empty answer" notice either.
            pass
        elif status == "completed" and not projector.final_shown:
            # No final message in the view (an output without text): the worker's own recovery
            # (an output artifact's text, a media notice, an empty-answer notice) decides.
            self._emit_ui_events(run_id=run_id, events=[final_fallback_event(view, summary.get("output"))])
        if status == "failed" and not projector.error_shown:
            reason = str(summary.get("error") or "").strip()
            self.event_emitted.emit({"type": "error", "error": reason or "The run failed.", "run_id": run_id})
        if status == "failed":
            # The reason the RUN failed (what the palette explains): the run summary's error,
            # else the root run's newest failed step. Never a child's step, which may have been
            # recovered before the run failed for another reason.
            run_reason = str(summary.get("error") or "").strip() or str(projector.root_error or "").strip()
            if run_reason:
                self.event_emitted.emit({"type": "run_error", "error": run_reason, "run_id": run_id})
        if status in {"completed", "failed", "cancelled"}:
            return status
        if self.isInterruptionRequested():
            return "cancelled"
        # Stopped on a tree that is still open: say what the view says, never "completed".
        return status or "running"

    def _live_lock(self) -> threading.Lock:
        # Per instance, created on first use (tests build workers via __new__).
        return self.__dict__.setdefault("_live_text_lock", threading.Lock())

    def _finished_calls(self) -> set:
        # Per instance, created on first use (tests build workers via __new__).
        return self.__dict__.setdefault("_finished_llm_calls", set())

    def _handle_delta(self, ev: Dict[str, Any]) -> None:
        """Forward a live-reply event to the UI (contract S).

        Child-run deltas arrive on the root's stream and are forwarded too
        (the palette labels them). A delta for a call whose durable record
        this worker already holds is dropped: the record is authoritative and
        a late or replayed delta must never bring the live text back
        (S-2.2). ``delta_end`` still passes — it arrives after the record by
        design. Nothing here touches the session transcript.
        """
        if not isinstance(ev, dict):
            return
        with self._live_lock():
            if ev.get("type") == ASSISTANT_DELTA and str(ev.get("call_id") or "") in self._finished_calls():
                return
            self.event_emitted.emit(ev)

    def _should_append_assistant(self, content: str, *, meta: Optional[Dict[str, Any]] = None) -> bool:
        text = str(content or "").strip()
        if not text:
            return False
        candidate_meta = dict(meta or {})
        candidate_kind = str(candidate_meta.get("kind") or "").strip().lower()
        candidate_run_id = str(candidate_meta.get("run_id") or "").strip()
        try:
            if not self._llm_manager:
                return True
            messages = self._llm_manager.session_messages()
            if not isinstance(messages, list):
                return True
            for msg in reversed(messages):
                if not isinstance(msg, dict):
                    continue
                if str(msg.get("role") or "") != "assistant":
                    continue
                last_text = str(msg.get("content") or "").strip()
                if not last_text:
                    continue
                if last_text != text:
                    return True
                last_meta = msg.get("metadata") if isinstance(msg.get("metadata"), dict) else {}
                last_kind = str((last_meta or {}).get("kind") or "").strip().lower()
                last_run_id = str((last_meta or {}).get("run_id") or "").strip()
                if candidate_kind == "fallback_completion" and last_kind == "fallback_completion":
                    return candidate_run_id != last_run_id
                return False
        except Exception:
            return True
        return True

    def _session_has_assistant_for_run(self, run_id: str) -> bool:
        rid = str(run_id or "").strip()
        if not rid or self._llm_manager is None:
            return False
        try:
            messages = self._llm_manager.session_messages()
        except Exception:
            return False
        if not isinstance(messages, list):
            return False
        for msg in reversed(messages):
            if not isinstance(msg, dict):
                continue
            if str(msg.get("role") or "") != "assistant":
                continue
            if str(msg.get("run_id") or "").strip() == rid and str(msg.get("content") or "").strip():
                return True
            meta = msg.get("metadata") if isinstance(msg.get("metadata"), dict) else {}
            if str((meta or {}).get("run_id") or "").strip() == rid and str(msg.get("content") or "").strip():
                return True
        return False

    @staticmethod
    def _latest_assistant_seed_for_run(messages: List[Dict[str, Any]], *, run_id: str) -> Optional[Dict[str, Any]]:
        rid = str(run_id or "").strip()
        if not rid:
            return None
        for msg in reversed(messages):
            if not isinstance(msg, dict):
                continue
            if str(msg.get("role") or "") != "assistant":
                continue
            if str(msg.get("content") or "").strip() and str(msg.get("run_id") or "").strip() == rid:
                return dict(msg)
        return None

    def _mark_offline(self, reason: str) -> None:
        if self._offline:
            return
        self._offline = True
        # `connection` is the UI's signal (rendered as a reconnecting state
        # while the run stays busy); the legacy `status: offline` stays for
        # any consumer that still reads it.
        self.event_emitted.emit({"type": "connection", "state": "offline", "reason": str(reason or "")})
        self.event_emitted.emit({"type": "status", "status": "offline", "reason": str(reason or "")})

    def _on_gateway_paused(self, paused: bool, *, run_status: str = "") -> None:
        """The gateway-wide pause, from the run's view stream (`event: host`): the message
        waits, said as its own status; when execution resumes the run goes back to what its
        view says (a run waiting for the person stays "waiting", otherwise "thinking")."""
        if paused:
            status = "gateway_paused"
        else:
            status = "waiting" if run_status == "waiting" else "thinking"
        self.event_emitted.emit({"type": "status", "status": status})

    def _mark_online(self) -> None:
        if not self._offline:
            return
        self._offline = False
        self.event_emitted.emit({"type": "connection", "state": "online"})
        self.event_emitted.emit({"type": "status", "status": "thinking"})

    def _remember_workspace_root(self, *, run_id: str, requested: str = "") -> None:
        """Read back the folder the gateway gave this run and pin it to the session.

        When the run carried no `workspace_root`, the gateway mints a fresh
        per-run folder; without remembering it, the next turn of the same
        conversation starts in another empty folder and multi-turn file work
        silently breaks. The gateway's `input_data` view is the source of
        truth for what was actually granted (it resolves and may clamp paths).
        """
        root = ""
        try:
            data = self._gateway.get_run_input_data(run_id=run_id) if self._gateway is not None else None
            inner = data.get("input_data") if isinstance(data, dict) else None
            if isinstance(inner, dict):
                root = str(inner.get("workspace_root") or "").strip()
            if not root and isinstance(data, dict):
                workspace = data.get("workspace")
                if isinstance(workspace, dict):
                    root = str(workspace.get("root") or workspace.get("workspace_root") or "").strip()
        except Exception as exc:
            warnings.warn(f"#FALLBACK: could not read the run's workspace root: {exc}")
        if not root:
            return
        wanted = str(requested or "").strip()
        same = False
        if wanted:
            try:
                same = os.path.realpath(root) == os.path.realpath(wanted)
            except Exception:
                same = root == wanted
        source = "local" if wanted and same else "gateway"
        if not wanted:
            # Only a gateway-minted folder is pinned to the chat; a folder the
            # user chose stays a preference (clearing it later must not leave
            # the chat silently glued to it).
            try:
                if self._llm_manager is not None and hasattr(self._llm_manager, "set_session_workspace_root"):
                    self._llm_manager.set_session_workspace_root(root)
            except Exception:
                pass
        self.event_emitted.emit({"type": "workspace", "root": root, "source": source, "run_id": run_id})

    def _meta_with_run_stats(self, meta: Dict[str, Any], *, run_id: str) -> Dict[str, Any]:
        merged = dict(meta or {})
        rid = str(run_id or "").strip()
        if rid:
            merged.setdefault("run_id", rid)
        # Aggregate across every run this worker followed: agent workflows
        # execute llm_call/tool_calls effects in sub-runs while the final
        # answer event fires on the root run, so the root bucket alone
        # understates (often to zero) the real token/tool activity.
        stats = self.__dict__.get("_view_stats")
        if isinstance(stats, dict):
            merged["_assistant_stats"] = {"run_id": rid, **stats}
        return merged

    def _sendable_model_options(self) -> Tuple[str, Any]:
        """(thinking, speculation) for this run: what the guard allows for the run's model, or
        what was given when there is no guard. A guard that fails sends no MTP depth; an explicit
        Off is kept (it only ever turns MTP off)."""
        guard = self.__dict__.get("_model_options_guard")
        if not callable(guard):
            return self._thinking, self._speculation
        try:
            thinking, speculation = guard(self._thinking, self._speculation)
        except Exception as exc:  # noqa: BLE001
            warnings.warn(f"#FALLBACK: could not read the chat model's capability card, no MTP depth sent: {exc}")
            return self._thinking, (False if self._speculation is False else None)
        return str(thinking or ""), speculation

    # ---- @entity mentions (core/mentions.py) -------------------------------------------------

    def _mentions_to_resend(self, session_id: str) -> Optional[List[Mention]]:
        """The mentions this send asks again (`mention_resend`), or None for a new message."""
        held = self._mention_resend
        if held is None or self._attach_run_id or self._attachments or held.session_id != session_id:
            return None
        return mention_resend(held, self._user_text, self._mentions)

    def _append_mention_answer(self, mention: Mention, answer: MentionAnswer, *, repeat_of: str) -> None:
        """The entity's answer joins the transcript, labelled with its author (the bubble's name)."""
        if not answer.reply.strip():
            self.warning_occurred.emit(f"{mention.name} answered without words. The answer is kept in this conversation.")
            return
        try:
            self._llm_manager.append_message(
                role="assistant",
                content=answer.reply,
                metadata=mention_answer_metadata(answer, mention, repeat_of=repeat_of),
            )
        except Exception as exc:  # noqa: BLE001 - said, never dropped
            self.warning_occurred.emit(
                f"{mention.name} answered, but the answer cannot be shown here ({exc}). It is kept in this conversation."
            )

    def _start_mention_delivery(
        self,
        *,
        session_id: str,
        text: str,
        mentions: Sequence[Mention],
        repeat_of: str,
        message: str = "",
    ) -> Dict[str, Any]:
        """Ask the message's entities in order on a helper thread (`deliver_mentions`), emitting
        mention_asked / mention_answered / mention_skipped as they happen. After a Stop nothing more
        is asked, appended or signalled (an answer already on its way is kept by the gateway)."""
        names = {m.id: m.name for m in mentions}
        job: Dict[str, Any] = {
            "stop": threading.Event(),
            "message": mention_message_key(repeat_of) if not str(message or "").strip() else str(message).strip(),
            "text": text,
            "mentions": tuple(mentions),
            "repeat_of": repeat_of,
            "answered": [],
            "notes": [],
            "skipped": [],
            "outcome": None,
            "error": None,
        }

        def _stopping() -> bool:
            return job["stop"].is_set() or self.isInterruptionRequested()

        def _post(request: MentionRequest) -> MentionAnswer:
            payload = self._gateway.post_mention(session_id, request.to_payload())
            return mention_answer_from(payload, request, name=names.get(request.entity, ""))

        def _asked(mention: Mention) -> None:
            if not _stopping():
                self.mention_asked.emit(mention)

        def _answered(mention: Mention, answer: MentionAnswer) -> None:
            if _stopping():
                return
            job["answered"].append((mention, answer))
            self._append_mention_answer(mention, answer, repeat_of=repeat_of)
            self.mention_answered.emit(mention, answer)

        def _skipped(mention: Mention, sentence: str) -> None:
            job["notes"].append(sentence)
            job["skipped"].append(mention)
            if not _stopping():
                self.mention_skipped.emit(mention, sentence)

        def _deliver() -> None:
            try:
                job["outcome"] = deliver_mentions(
                    text=text,
                    mentions=mentions,
                    post=_post,
                    repeat_of=repeat_of,
                    message=job["message"],
                    should_stop=_stopping,
                    on_asked=_asked,
                    on_answer=_answered,
                    on_skipped=_skipped,
                )
            except BaseException as exc:  # noqa: BLE001 - reported in mentions_done
                job["error"] = exc

        thread = threading.Thread(target=_deliver, name="abstractassistant-mentions", daemon=True)
        job["thread"] = thread
        thread.start()
        return job

    def _finish_mention_delivery(
        self, job: Dict[str, Any], *, session_id: str, turn_id: str, agent_addressed: bool
    ) -> MentionsSummary:
        """Wait for the entities (a Stop ends the wait at once), then say how it went
        (`mentions_done`). The newest answered turn becomes the chat's last turn (a later history
        read must include the answers)."""
        thread: threading.Thread = job["thread"]
        while thread.is_alive() and not self.isInterruptionRequested():
            thread.join(0.1)
        if self.isInterruptionRequested():
            job["stop"].set()
        outcome: Optional[MentionDelivery] = job["outcome"]
        if job["stop"].is_set() or outcome is None:
            # A Stop (what was answered before it counts; nothing after it), or a delivery that
            # broke (said, never dropped).
            answered = list(job["answered"])
            done = {m.key for m, _ in answered} | {m.key for m in job["skipped"]}
            outcome = MentionDelivery(
                message=job["message"],
                answered=answered,
                notes=list(job["notes"]),
                aborted=job["stop"].is_set(),
                unsent=[m for m in pending_mentions(job["mentions"]) if m.key not in done],
            )
            if job["error"] is not None and not outcome.aborted:
                outcome.stopped = f"The mentions stopped: {job['error']}"
                warnings.warn(f"#MENTIONS: delivery failed: {job['error']!r}")
        summary = MentionsSummary.of(
            outcome, session_id=session_id, text=job["text"], turn_id=turn_id, agent_addressed=agent_addressed
        )
        if outcome.answered and self._llm_manager is not None and not outcome.aborted:
            self._llm_manager.set_last_run_id(outcome.answered[-1][1].run_id)
        self.mentions_done.emit(summary)
        return summary

    def _answer_without_agent(self, *, session_id: str, turn_id: str) -> None:
        """A message addressed only to entities: the gateway kept the words as a turn (`turn_id`)
        and started no agent run. Only the entities answer."""
        self.event_emitted.emit({"type": "agent_not_addressed", "turn_id": turn_id})
        self.event_emitted.emit({"type": "status", "status": "thinking"})
        job = self._start_mention_delivery(
            session_id=session_id, text=self._user_text, mentions=self._mentions, repeat_of=turn_id
        )
        summary = self._finish_mention_delivery(job, session_id=session_id, turn_id=turn_id, agent_addressed=False)
        self.event_emitted.emit({"type": "status", "status": "cancelled" if summary.aborted else "completed"})

    def _resend_mentions(self, *, session_id: str, mentions: List[Mention]) -> None:
        held = self._mention_resend
        assert held is not None
        self.event_emitted.emit({"type": "status", "status": "thinking"})
        job = self._start_mention_delivery(
            session_id=session_id,
            text=held.text,
            mentions=mentions,
            repeat_of=held.repeat_of,
            message=held.message_key,
        )
        summary = self._finish_mention_delivery(
            job, session_id=session_id, turn_id=held.repeat_of, agent_addressed=False
        )
        self.event_emitted.emit({"type": "status", "status": "cancelled" if summary.aborted else "completed"})

    def run(self) -> None:
        try:
            if self._gateway is None:
                self._gateway = self._llm_manager.gateway_client() if self._llm_manager is not None else None
            if self._gateway is None:
                raise RuntimeError("Gateway client is not configured")

            session_id = str(self._llm_manager.active_session_id if self._llm_manager else "")
            if not session_id:
                raise RuntimeError("Session id is required for gateway runs")

            run_id = self._attach_run_id
            if run_id:
                if self._llm_manager:
                    self._llm_manager.set_last_run_id(run_id)
                self._root_run_id = str(run_id or "")
                # The transcript of the conversation comes from the session seed; the view
                # then asks only what is still open (no answered dialog re-opens).
                self._seed_history_from_gateway(run_id=run_id)
                self._emit_run_activity(run_id=run_id)
            else:
                resend = self._mentions_to_resend(session_id)
                if resend is not None:
                    # The same words again after an entity could not answer: only those mentions,
                    # with the first send's turn and ids. No upload, no new turn, no new row.
                    self._resend_mentions(session_id=session_id, mentions=resend)
                    return
                try:
                    attachments = self._upload_attachments(session_id=session_id) if self._attachments else []
                    preview_items = self._attachment_preview_items(attachments)
                except Exception as exc:
                    # Nothing was sent (a refused connection, a refused file):
                    # a run that never started, not a run that failed — the
                    # palette gives the words and the files back.
                    self._emit_run_start_failed(exc)
                    return
                if preview_items and not self._append_user_message:
                    # The message was already shown with local paths only. Hand
                    # the durable artifact ids back so its preview survives the
                    # local file being deleted.
                    self.event_emitted.emit(
                        {"type": "attachments_uploaded", "attachments": preview_items}
                    )
                if self._append_user_message:
                    try:
                        metadata = (
                            {"attachments": preview_items, "media": preview_items}
                            if preview_items
                            else None
                        )
                        if self._mentions:
                            # The chips the send carried (the bubble draws them at their `start`).
                            metadata = {**(metadata or {}), "mentions": [m.to_dict() for m in self._mentions]}
                        self._llm_manager.append_message(
                            role="user",
                            content=self._user_text,
                            metadata=metadata,
                        )
                        self.event_emitted.emit({"type": "user_message_appended", "content": self._user_text})
                    except Exception as e:
                        warnings.warn(f"Failed to append user message: {e}")

                try:
                    thinking, speculation = self._sendable_model_options()
                    primary_image_artifact = self._pick_primary_image_artifact(attachments)
                    input_data = build_run_input_data(
                        prompt=self._user_text,
                        system=self._system_prompt_extra,
                        attachments=attachments,
                        allowed_tools=self._allowed_tools,
                        tool_policy=self._tool_policy,
                        primary_image_artifact=primary_image_artifact,
                        provider=self._provider_override,
                        model=self._model_override,
                        base_url=self._base_url_override,
                        media_overrides=self._media_overrides,
                        thinking=thinking,
                        speculation=speculation,
                        stream=self._stream,
                        workspace_root=self._workspace_root,
                    )
                    entry = self._resolve_entrypoint()
                    start_kwargs: Dict[str, Any] = dict(
                        flow_id=entry["flow_id"],
                        input_data=input_data,
                        bundle_id=str(entry.get("bundle_id") or "") or None,
                        bundle_version=str(entry.get("bundle_version") or "") or None,
                        session_id=session_id,
                        registry_scope=str(entry.get("registry_scope") or "") or None,
                    )
                    if entry.get("interface"):
                        start_kwargs["interface"] = entry["interface"]
                    # The chips ride the start (`mentions`, `@agent` as "agent"): a message that
                    # names entities and not `@agent` starts no agent run (the gateway keeps the
                    # words as a turn and says `not_addressed`).
                    chips = start_run_mentions(self._mentions)
                    if chips:
                        started = self._gateway.start_run_with_mentions(mentions=chips, **start_kwargs)
                    else:
                        started = {"agent": "started", "run_id": self._gateway.start_run(**start_kwargs)}
                except Exception as exc:
                    # Nothing started: the palette restores the composer text,
                    # drops the phantom user turn and shows the gateway's
                    # reason (a refused workspace grant, a missing workflow…).
                    self._emit_run_start_failed(exc)
                    return
                if started.get("agent") == "not_addressed":
                    self._answer_without_agent(session_id=session_id, turn_id=str(started.get("turn_id") or ""))
                    return
                run_id = str(started.get("run_id") or "")
                runner_warning = getattr(self._gateway, "last_runner_warning", None)
                if runner_warning:
                    # Logged only: the gateway's sentence is operator wording. A pause reaches the
                    # palette through the run stream's `event: host` (`_on_gateway_paused`).
                    logger.warning("The gateway accepted run %s with a warning: %s", run_id, runner_warning)
                if self._llm_manager:
                    self._llm_manager.set_last_run_id(run_id)
                self._root_run_id = str(run_id or "")
                self._emit_run_activity(run_id=run_id, fallback_prompt=self._user_text)
                self._remember_workspace_root(run_id=run_id, requested=self._workspace_root)

            # The entities are asked beside the agent's run (as the web does), each after the
            # previous one answered; the message is done when both are.
            asking = None
            if not self._attach_run_id and mentioned_entities(self._mentions):
                asking = self._start_mention_delivery(
                    session_id=session_id, text=self._user_text, mentions=self._mentions, repeat_of=run_id
                )
            self.event_emitted.emit({"type": "status", "status": "thinking"})
            self._offline = False

            try:
                final_status = self._follow_view(run_id=run_id, attach=bool(self._attach_run_id))
            except BaseException:
                if asking is not None:
                    asking["stop"].set()  # no entity is asked after the follower failed
                raise
            if asking is not None:
                self._finish_mention_delivery(asking, session_id=session_id, turn_id=run_id, agent_addressed=True)
            self.event_emitted.emit({"type": "status", "status": final_status})
        except Exception as e:
            if self._debug:
                import traceback

                traceback.print_exc()
            self.error_occurred.emit(str(e))
