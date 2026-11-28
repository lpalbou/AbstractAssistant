"""Automations v1 — pure presentation rules (Qt-free, network-free).

The Qt mirror of the kit's `panel_core.ts` (`@abstractframework/ui-kit`,
`src/automations/panel_core.ts`): cadence labels, which controls are enabled,
occurrences as chat pairs, the attention cursor to acknowledge, the schedule
presets and the exact ``POST /api/gateway/automations`` body. Plus what only
the Assistant needs: which session kinds belong in the regular list, and the
notification ledger (one tray notification per attention item / pending wait).

Everything here reads STRUCTURE only — statuses, ``notify`` objects, waits,
config fields, ``session_kind`` — never model prose and never id prefixes.
"""

from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

__all__ = [
    "NOT_SERVED",
    "served_summary",
    "CONTROL_COMMANDS",
    "EMAIL_TEXT",
    "EMAIL_TRIGGER_SOURCE_ID",
    "EmailTriggerForm",
    "email_allowed_recipients",
    "email_trigger_config",
    "email_trigger_label",
    "email_usable",
    "is_email_trigger",
    "is_plain_address",
    "is_plain_domain",
    "notify_for",
    "parse_entry_list",
    "PENDING_TEXT",
    "command_confirmed",
    "current_run",
    "REGULAR_SESSION_KINDS",
    "SCHEDULE_PRESETS",
    "API_ERROR_TEXT",
    "AttentionNotice",
    "NotificationLedger",
    "OccurrenceView",
    "ScheduleWhen",
    "SCHEDULE_TEXT",
    "SCHEDULE_VERSION",
    "CALENDAR_DAYS",
    "CALENDAR_KINDS",
    "calendar_config",
    "calendar_when_from",
    "format_served_local",
    "is_schedule_v2",
    "is_served_preview_kind",
    "shows_account_zone",
    "schedule_trigger",
    "served_rule_text",
    "time_zone_line",
    "time_zone_default_label",
    "api_error_text",
    "attention_ack_cursor",
    "attention_total",
    "automation_controls",
    "active_toggle_command",
    "active_short_reason",
    "build_create_request",
    "default_title",
    "format_utc",
    "group_by_automation",
    "interval_label",
    "last_run_text",
    "next_run_text",
    "relative_span",
    "status_pill",
    "is_regular_session_kind",
    "new_attention_notices",
    "occurrence_views",
    "parse_duration",
    "revise_changes",
    "schedule_config",
    "target_from_workflow",
    "trigger_summary",
    "set_trigger_names",
    "mailbox_address",
    "is_event_trigger",
    "TRIGGER_RUN_WORDS",
    "attention_lines",
    "context_mode_text",
    "continued_line",
    "continued_sessions",
    "discussion_banner",
    "discussion_workspace_note",
    "next_run_chip",
    "occurrence_system_line",
    "readable_when",
    "schedule_chip",
    "split_trigger_envelope",
    "status_chip",
    "trigger_input_count",
    "workflow_text",
]

# ------------------------------------------------------------------ cadence

DURATION_RE = re.compile(r"^([1-9][0-9]*)([smhd])$")
_UNIT_WORDS = {"s": ("second", "seconds"), "m": ("minute", "minutes"), "h": ("hour", "hours"), "d": ("day", "days")}


def parse_duration(value: Any) -> Optional[Tuple[int, str]]:
    """``"8h"`` → ``(8, "h")``; anything not matching the contract's duration → None."""
    if not isinstance(value, str):
        return None
    m = DURATION_RE.match(value)
    return (int(m.group(1)), m.group(2)) if m else None


def interval_label(every: str) -> str:
    """``"8h"`` → ``"every 8 hours"``, ``"1h"`` → ``"every hour"`` (fixed UTC intervals)."""
    parsed = parse_duration(every)
    if parsed is None:
        return f"every {every}"
    amount, unit = parsed
    one, many = _UNIT_WORDS[unit]
    return f"every {one}" if amount == 1 else f"every {amount} {many}"


def _parse_ts(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_utc(ts: Any) -> str:
    """``2026-09-27T08:00:00Z`` → ``2026-09-27 08:00 UTC`` (seconds only when non-zero)."""
    parsed = _parse_ts(ts)
    if parsed is None:
        return str(ts or "")
    base = parsed.strftime("%Y-%m-%d %H:%M")
    return f"{base}{'' if parsed.second == 0 else parsed.strftime(':%S')} UTC"


# What a trigger is called, for its words: connection id -> its label, mailbox id ->
# its address ("self"/"default" = the primary). Filled by the automations hub from
# `GET /triggers/connections` and `GET /me/email/accounts` when a row needs them.
_TRIGGER_NAMES: Dict[str, Dict[str, str]] = {"connections": {}, "mailboxes": {}}


def set_trigger_names(*, connections: Optional[Mapping[str, str]] = None, mailboxes: Optional[Mapping[str, str]] = None) -> None:
    if connections is not None:
        _TRIGGER_NAMES["connections"] = {str(k): str(v) for k, v in connections.items() if v}
    if mailboxes is not None:
        _TRIGGER_NAMES["mailboxes"] = {str(k): str(v) for k, v in mailboxes.items() if v}


def mailbox_address(account: Any) -> str:
    key = str(account or "self")
    names = _TRIGGER_NAMES["mailboxes"]
    if key in ("self", "default"):
        return names.get("default") or names.get("self") or ""
    return names.get(key, "")


def trigger_summary(trigger: Mapping[str, Any], served: Optional[Mapping[str, Any]] = None) -> str:
    """What starts an automation, in words — never a source id. The gateway's served
    ``trigger_text`` when the row carries it; every schedule row (``schedule@1`` or
    ``@2``) reads ONLY the served ``schedule_rule_text`` — the Assistant composes no
    schedule sentence (round 16, R16.1; the kit's ``triggerSummary``); other sources
    are named from their connection: "When mail arrives in <address>", "When <feed>
    has a new item", "When <webhook> is called", "By hand"."""
    text = served.get("trigger_text") if isinstance(served, Mapping) else None
    if isinstance(text, str) and text.strip():
        return text.strip()
    t = trigger if isinstance(trigger, Mapping) else {}
    source, version = t.get("source_id"), t.get("source_version")
    config = t.get("config") if isinstance(t.get("config"), Mapping) else {}
    if source == "schedule":
        return served_rule_text(served, version)
    if source == "manual":
        return "By hand"
    if is_email_trigger(t):
        return email_trigger_label(config)
    label = _TRIGGER_NAMES["connections"].get(str(config.get("connection_id") or ""), "")
    if source == "feed.item":
        return f"When {label} has a new item" if label else "When the feed has a new item"
    if source == "webhook.received":
        return f"When {label} is called" if label else "When its web address is called"
    return "When its trigger fires"


def is_event_trigger(trigger: Any) -> bool:
    """A trigger that fires on something happening (no clock): no "next run" to show."""
    t = trigger if isinstance(trigger, Mapping) else {}
    return t.get("source_id") not in (None, "schedule")


STATUS_LABELS = {
    "active": "Active",
    "paused": "Paused",
    "completed": "Completed",
    "failed": "Failed",
    "archived": "Archived",
}

# ------------------------------------------------------------ relative time


def relative_span(seconds: float) -> str:
    """A duration for a row: "<1 min", "3 min", "1 h 06 min", "2 d 3 h"."""
    total = max(0, int(seconds))
    if total < 60:
        return "<1 min"
    minutes = total // 60
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return f"{hours} h" if minutes == 0 else f"{hours} h {minutes:02d} min"
    days, hours = divmod(hours, 24)
    return f"{days} d" if hours == 0 else f"{days} d {hours} h"


def last_run_text(summary: Mapping[str, Any], *, now: Optional[datetime] = None) -> str:
    """ "last 3 min ago" from the last occurrence's finish (else fire) time; "last —" when none."""
    now = now or datetime.now(timezone.utc)
    last = summary.get("last_occurrence") if isinstance(summary.get("last_occurrence"), Mapping) else None
    when = _parse_ts((last or {}).get("finished_at") or (last or {}).get("fired_at")) if last else None
    if when is None:
        return "last —"
    return f"last {relative_span((now - when).total_seconds())} ago"


def current_run(summary: Mapping[str, Any]) -> Optional[Mapping[str, Any]]:
    """The occurrence in progress, from the gateway's ``current_occurrence``
    (``{index, run_id, attempt, status: admitted|running|backoff}``, null when
    none). Absent = no running state is shown: never inferred from
    ``last_occurrence``."""
    current = summary.get("current_occurrence")
    if isinstance(current, Mapping) and current.get("status") in {"admitted", "running", "backoff"}:
        return current
    return None


def next_run_text(summary: Mapping[str, Any], *, now: Optional[datetime] = None) -> str:
    """ "next in 2 min" from the gateway's served ``next_run_at``; "next —" when
    paused, ended or not scheduled; "next: now" when due."""
    now = now or datetime.now(timezone.utc)
    if summary.get("status") != "active":
        return "next —"
    when = _parse_ts(summary.get("next_run_at"))  # the gateway's time only; no client arithmetic
    if when is None:
        return "next —"
    delta = (when - now).total_seconds()
    return "next: now" if delta < 60 else f"next in {relative_span(delta)}"


def status_pill(summary: Mapping[str, Any]) -> Tuple[str, str]:
    """ ``(text, tone)`` of a row's status pill. Tones: active (green), paused
    (amber), running (blue), waiting (highlighted), failed (red), ended (grey)."""
    status = str(summary.get("status") or "")
    attention = summary.get("attention") if isinstance(summary.get("attention"), Mapping) else {}
    if status in {"active", "paused"} and int(attention.get("pending_waits") or 0):
        return "waiting for you", "waiting"
    if status in {"active", "paused"} and current_run(summary) is not None:
        return "running", "running"
    if status == "active":
        return "active", "active"
    if status == "paused":
        return "paused", "paused"
    if status == "failed":
        return "failed", "failed"
    return (status or "unknown"), "ended"


# ----------------------------------------------------------------- controls

CONTROL_COMMANDS = {
    "pause": "automation.pause",
    "resume": "automation.resume",
    "run_now": "automation.run_now",
    "stop_current": "automation.stop_current",
    "archive": "automation.archive",
}
_IN_PROGRESS = {"running", "waiting", "backoff"}


def occurrence_in_progress(summary: Mapping[str, Any]) -> bool:
    """Whether a run is in progress: the gateway's ``current_occurrence`` (see
    ``current_run``), the one source in the whole app — never inferred from
    ``last_occurrence`` or from occurrence rows."""
    return current_run(summary) is not None


def automation_controls(summary: Mapping[str, Any], *, busy: bool = False) -> Dict[str, Tuple[bool, str]]:
    """``control -> (enabled, reason)``. The server decides what the principal
    may do (``capabilities``); the status decides which of them apply now.
    Run now stays enabled while paused (it does not resume)."""
    caps = set(summary.get("capabilities") or ())
    status = summary.get("status")
    running = occurrence_in_progress(summary)
    live = status in {"active", "paused"}

    def gate(control: str, ok: bool, reason: str) -> Tuple[bool, str]:
        if busy:
            return False, "Working…"
        if summary.get("legacy"):
            return False, "Legacy schedule: managed with its existing controls."
        if status == "archived":
            return False, "Archived: history is kept, nothing runs."
        if control not in caps:
            return False, "Not permitted for this automation."
        return (True, "") if ok else (False, reason)

    # The "Active" switch (operator 2026-09-30: a persistent on/off setting is
    # a switch labelled by the feature, never a Pause/Resume verb swap; the
    # kit's ``automationControls().active``). It needs the capability of the
    # transition a click would request: pause when active, resume when paused.
    toggle_cap = "pause" if status == "active" else "resume"
    # A failed automation (it stopped) is turned back on with the switch when the gateway lists
    # `resume` for it (spec D, the kit's `revivable`); without it the automation reads as ended.
    revivable = status == "failed" and "resume" in caps
    if busy:
        active: Tuple[bool, str] = (False, "Working…")
    elif summary.get("legacy"):
        active = (False, "Legacy schedule: managed with its existing controls.")
    elif status == "archived":
        active = (False, "Archived: history is kept, nothing runs.")
    elif not live and not revivable:
        active = (False, "The automation has ended.")
    elif toggle_cap not in caps:
        active = (False, "Not permitted for this automation.")
    else:
        active = (True, "")

    return {
        "active": active,
        "pause": gate("pause", status == "active", "Already paused." if status == "paused" else "The automation has ended."),
        "resume": gate("resume", status in ("paused", "failed"), "Already running on schedule." if status == "active" else "The automation has ended."),
        "run_now": gate("run_now", live and not running, "A run is in progress." if running else "The automation has ended."),
        "stop_current": gate("stop_current", running, "Nothing is running."),
        "revise": gate("revise", True, ""),
        "archive": gate("archive", True, ""),
        "discuss": gate("discuss", True, ""),
    }


def active_toggle_command(summary: Mapping[str, Any]) -> str:
    """The control the "Active" switch sends from this state (the kit's
    ``activeToggleCommand``): pause when active, resume when paused."""
    return "pause" if summary.get("status") == "active" else "resume"


def active_short_reason(summary: Mapping[str, Any], reason: str) -> str:
    """The few words painted after an unavailable "Active" switch's label
    ("Active — Archived"); the full reason is its tooltip."""
    text = str(reason or "").strip()
    if summary.get("legacy"):
        return "Legacy"
    if ":" in text:
        return text.split(":", 1)[0]
    status = str(summary.get("status") or "")
    if status and status not in {"active", "paused"}:
        return STATUS_LABELS.get(status, status.capitalize())
    return text.rstrip(".")


# ------------------------------------------------------ control hints

def _asset_path(name: str) -> Path:
    """A vendored asset (in-repo, installed, or frozen)."""
    import sys

    frozen_base = getattr(sys, "_MEIPASS", None)
    if frozen_base:
        candidate = Path(frozen_base) / "abstractassistant" / "assets" / name
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent.parent / "assets" / name


def _controls_spec_path() -> Path:
    """The vendored ``automation_controls.json`` (in-repo, installed, or frozen)."""
    return _asset_path("automation_controls.json")


# The controls' names, hints and run-now glyph: a BYTE-IDENTICAL copy of
# AbstractUIC's canonical `ui-kit/src/automations/automation_controls.json`
# (the web panel's `CONTROL_HINTS` / `controlHint`, the Observer's rows and
# AbstractCode's terminal read the same file). The AbstractFramework root
# `scripts/check_identity_sync.py` fails when this copy drifts. A missing or
# unreadable copy fails the import: there is no fallback text.
AUTOMATION_CONTROLS: Dict[str, Any] = json.loads(_controls_spec_path().read_text(encoding="utf-8"))
CONTROL_HINTS: Dict[str, str] = dict(AUTOMATION_CONTROLS["hints"])
RUN_NOW_GLYPH: Dict[str, Any] = dict(AUTOMATION_CONTROLS["icons"]["run_now"])

# The words of the Edit form, the Failed group and the live line of a run in progress: a
# BYTE-IDENTICAL copy of AbstractUIC's canonical `ui-kit/src/automations/automation_edit_words.json`
# (tests/basic/test_automation_wave_edit.py fails when it drifts). A missing or unreadable copy fails
# the import, and a missing word fails where it is read: there is no fallback text.
EDIT_WORDS: Dict[str, Any] = json.loads(_asset_path("automation_edit_words.json").read_text(encoding="utf-8"))


# ------------------------------------------------ schedule@2 (round 16, R16.1)
#
# The Qt mirror of the kit's calendar "When" (`panel_core.ts` SCHEDULE_TEXT,
# `schedule_when.tsx`): the words are the vendored JSON's `schedule` block; the
# gateway words every schedule@2 rule (`schedule_rule_text`, the preview's
# `first_run_sentence`) and computes every next run (`next_run_at`,
# `next_run_local`). Nothing here does clock or zone arithmetic.

SCHEDULE_TEXT: Dict[str, Any] = dict(AUTOMATION_CONTROLS["schedule"])
SCHEDULE_VERSION = 2
CALENDAR_DAYS: Tuple[str, ...] = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
CALENDAR_KINDS: Tuple[str, ...] = ("daily", "weekly", "monthly")
_WALL_TIME_RE = re.compile(r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
_WALL_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T([01][0-9]|2[0-3]):[0-5][0-9]$")
_SERVED_LOCAL_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})")


def is_schedule_v2(trigger: Any) -> bool:
    """A ``schedule@2`` trigger (any kind): the gateway words it."""
    return isinstance(trigger, Mapping) and trigger.get("source_id") == "schedule" and trigger.get("source_version") == SCHEDULE_VERSION


def is_served_preview_kind(kind: str) -> bool:
    """Kinds whose line under "When" is the gateway's ``first_run_sentence``: every
    schedule kind (Repeat included); only the email trigger keeps a local line."""
    return kind in ("every", "once") or kind in CALENDAR_KINDS


def shows_account_zone(kind: str) -> bool:
    """Kinds that run in the account's time zone (the zone line is shown); Repeat is a UTC interval."""
    return kind == "once" or kind in CALENDAR_KINDS


NOT_SERVED = "—"
"""What a row shows for a served field the gateway did not send."""


def _served_str(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and value else None


def served_summary(summary: Any) -> Any:
    """One automation summary with its served schedule block made total.

    Round 16 (R16.1) gateways serve ``next_run_at``, ``next_run_local``,
    ``time_zone``, ``schedule_text`` and ``schedule_rule_text`` on every row; a
    gateway before round 16 (0.13.x) serves none of them — only the runtime's
    ``next_fire_at`` (UTC). A missing or non-string field never fails the list
    (2026-10-09 operator report): the rule reads "—" (``NOT_SERVED``) and the
    next run falls back to the served ``next_fire_at``, shown in UTC — the
    zone of that one served string, CUT (no clock arithmetic). A served value
    is never overridden. Returns a new dict (the input is not changed)."""
    if not isinstance(summary, Mapping):
        return summary
    out = dict(summary)
    next_run_at = _served_str(summary.get("next_run_at")) or _served_str(summary.get("next_fire_at"))
    next_run_local = _served_str(summary.get("next_run_local"))
    time_zone = _served_str(summary.get("time_zone")) or ""
    if not next_run_local and not time_zone and next_run_at and (next_run_at.endswith("+00:00") or next_run_at.endswith("Z")):
        next_run_local, time_zone = next_run_at, "UTC"
    for key, value in (("next_run_at", next_run_at), ("next_run_local", next_run_local)):
        if value:
            out[key] = value
        else:
            out.pop(key, None)
    out["time_zone"] = time_zone
    out["schedule_rule_text"] = _served_str(summary.get("schedule_rule_text")) or NOT_SERVED
    out["schedule_text"] = _served_str(summary.get("schedule_text")) or NOT_SERVED
    return out


def served_rule_text(served: Optional[Mapping[str, Any]], version: Any = SCHEDULE_VERSION) -> str:
    """The served ``schedule_rule_text`` verbatim. A missing value is a broken
    gateway seam: it reads as the literal "schedule@<version>", never as a
    sentence the Assistant made up."""
    text = served.get("schedule_rule_text") if isinstance(served, Mapping) else None
    return text if isinstance(text, str) and text else f"schedule@{version}"


def format_served_local(next_run_local: Any, time_zone: Any) -> str:
    """The served ``next_run_local`` ("2026-10-09T08:00:00+02:00", already in the
    automation's zone) as "2026-10-09 08:00 Europe/Paris": the date and the
    wall time are CUT from the gateway's string — no clock or zone arithmetic."""
    if not isinstance(next_run_local, str) or not next_run_local:
        return ""
    m = _SERVED_LOCAL_RE.match(next_run_local)
    if not m:
        return next_run_local
    zone = f" {time_zone}" if isinstance(time_zone, str) and time_zone else ""
    return f"{m.group(1)} {m.group(2)}{zone}"


def time_zone_line(time_zone: str, whose: str = "account") -> str:
    """ "in Europe/Paris (your account's time zone)" / "… (this automation's time zone)"."""
    key = "time_zone_line" if whose == "account" else "time_zone_line_automation"
    return str(SCHEDULE_TEXT[key]).replace("{time_zone}", str(time_zone))


def time_zone_default_label(gateway_default: str) -> str:
    """ "Gateway default (Europe/Paris)" — the first item of the time-zone picker (= null)."""
    return str(SCHEDULE_TEXT["time_zone_default"]).replace("{time_zone}", str(gateway_default))


def calendar_config(when: "ScheduleWhen") -> Tuple[Dict[str, Any], List[str]]:
    """The calendar rule of a daily / weekly / monthly choice (Monday-first days,
    no repeats), or the reasons it is incomplete. No ``time_zone``."""
    errors: List[str] = []
    at = str(when.at or "").strip()
    if not _WALL_TIME_RE.match(at):
        errors.append(SCHEDULE_TEXT["error_at"])
    if when.kind == "weekly":
        days = [d for d in CALENDAR_DAYS if d in tuple(when.days or ())]
        if not days:
            errors.append(SCHEDULE_TEXT["error_days"])
        return ({}, errors) if errors else ({"kind": "weekly", "days": days, "at": at}, [])
    if when.kind == "monthly":
        day = when.day
        ok = day == "last" or (isinstance(day, int) and not isinstance(day, bool) and 1 <= day <= 31)
        if not ok:
            errors.append(SCHEDULE_TEXT["error_day"])
        return ({}, errors) if errors else ({"kind": "monthly", "day": day, "at": at}, [])
    if when.kind != "daily":
        raise ValueError(f"calendar_config reads daily / weekly / monthly only, not {when.kind!r}")
    return ({}, errors) if errors else ({"kind": "daily", "at": at}, [])


def calendar_when_from(config: Any) -> Optional["ScheduleWhen"]:
    """The calendar rule of a stored ``schedule@2`` config as a ``ScheduleWhen`` (None when it is not one)."""
    c = config if isinstance(config, Mapping) else {}
    kind, at = c.get("kind"), str(c.get("at") or "")
    if kind == "daily":
        return ScheduleWhen("daily", at=at)
    if kind == "weekly":
        days = c.get("days") if isinstance(c.get("days"), list) else []
        return ScheduleWhen("weekly", at=at, days=tuple(d for d in CALENDAR_DAYS if d in days))
    if kind == "monthly":
        day = c.get("day")
        return ScheduleWhen("monthly", at=at, day="last" if day == "last" else day)
    return None


def control_hint(control: str, summary: Optional[Mapping[str, Any]] = None) -> str:
    """A control's tooltip, as the kit's ``controlHint``: the canonical hint,
    plus, for Run now, the next scheduled time when the gateway reports one
    and the Growing line when the automation replays its history."""
    lines = [CONTROL_HINTS[control]]
    if control == "run_now" and summary:
        nxt = summary.get("next_run_local")
        if nxt:
            served = format_served_local(nxt, summary.get("time_zone"))
            lines.append(AUTOMATION_CONTROLS["run_now_next_run_line"].replace("{time}", served))
        if summary.get("context_mode") == "growing":
            lines.append(AUTOMATION_CONTROLS["run_now_growing_line"])
    return "\n".join(lines)


# ------------------------------------------ email.received@1 (backlog 0992)
#
# The Qt mirror of the kit's email block in `panel_core.ts` (ui-kit 0.2.0):
# same defaults, same validation, same words (the vendored JSON's `email`
# section). Typed filters only — membership and one literal substring.

EMAIL_TEXT: Dict[str, str] = dict(AUTOMATION_CONTROLS["email"])
EMAIL_TRIGGER_SOURCE_ID = "email.received"
EMAIL_TRIGGER_SOURCE_VERSION = 1
EMAIL_DEFAULT_EVERY_MODEL = "1h"
EMAIL_DEFAULT_EVERY_NO_MODEL = "60s"
EMAIL_MIN_EVERY_SECONDS = 60
EMAIL_DEFAULT_MAX_BATCH = 100
EMAIL_MAX_BATCH = 1000
EMAIL_MAX_FILTER_ENTRIES = 200
EMAIL_MAX_SUBJECT_CONTAINS = 200
EMAIL_MAX_ALLOWED_RECIPIENTS = 50
_UNIT_SECONDS = {"s": 1, "m": 60, "h": 3600, "d": 86400}


def is_email_trigger(trigger: Any) -> bool:
    t = trigger if isinstance(trigger, Mapping) else {}
    return t.get("source_id") == EMAIL_TRIGGER_SOURCE_ID and t.get("source_version") == EMAIL_TRIGGER_SOURCE_VERSION


def email_usable(status: Any) -> bool:
    """True only when ``GET /me/email`` says ``effective_enabled`` (connected,
    the user's switch on, allowed by an administrator). Unknown = not usable."""
    return isinstance(status, Mapping) and status.get("effective_enabled") is True


def parse_entry_list(text: Any) -> List[str]:
    """Split on commas, semicolons and white space; trim, lower-case, dedupe (order kept)."""
    out: List[str] = []
    for raw in re.split(r"[\s,;]+", str(text or "")):
        entry = raw.strip().lower()
        if entry and entry not in out:
            out.append(entry)
    return out


_ADDRESS_FORBIDDEN = re.compile(r'[\s<>,;:"()\[\]]')
_DOMAIN_FORBIDDEN = re.compile(r'[\s<>,;:"()\[\]/*]')


def is_plain_address(value: str) -> bool:
    """``name@example.test`` — the runtime's plain-address rule."""
    a = str(value or "").strip().lower()
    local, at, domain = a.partition("@")
    return bool(at and local and domain) and "@" not in domain and not _ADDRESS_FORBIDDEN.search(a)


def is_plain_domain(value: str) -> bool:
    """``example.test`` — no "@", at least one dot, no pattern characters."""
    d = str(value or "").strip().lower()
    return bool(d) and "@" not in d and "." in d and not d.startswith(".") and not d.endswith(".") and not _DOMAIN_FORBIDDEN.search(d)


def email_default_every(uses_model: bool) -> str:
    return EMAIL_DEFAULT_EVERY_MODEL if uses_model else EMAIL_DEFAULT_EVERY_NO_MODEL


def _duration_seconds(every: str) -> Optional[int]:
    parsed = parse_duration(every)
    return None if parsed is None else parsed[0] * _UNIT_SECONDS[parsed[1]]


@dataclass(frozen=True)
class EmailTriggerForm:
    """The "When an email arrives" fields. List fields are the raw text typed;
    ``every_amount`` 0 / None = the default for ``uses_model``; ``max_batch``
    None = 100; ``has_attachment`` ``any`` | ``yes`` | ``no``."""

    uses_model: bool = True
    every_amount: Optional[int] = None
    every_unit: str = "h"
    max_batch: Optional[int] = None
    from_in: str = ""
    from_domain_in: str = ""
    to_in: str = ""
    subject_contains: str = ""
    has_attachment: str = "any"


def _email_list(text: str, label: str, ok: Callable[[str], bool], kind: str, errors: List[str]) -> Optional[List[str]]:
    items = parse_entry_list(text)
    if not items:
        return None
    bad = [v for v in items if not ok(v)]
    if bad:
        errors.append(f"{label}: {', '.join(bad)} {'is not' if len(bad) == 1 else 'are not'} {kind}.")
    if len(items) > EMAIL_MAX_FILTER_ENTRIES:
        errors.append(f"{label}: at most {EMAIL_MAX_FILTER_ENTRIES} entries.")
    return items


def email_trigger_config(form: EmailTriggerForm) -> Tuple[Dict[str, Any], List[str]]:
    """``email.received@1`` config (explicit ``uses_model``, ``every``,
    ``max_batch``; ``filter`` only when set) + the reasons it is invalid."""
    errors: List[str] = []
    config: Dict[str, Any] = {"uses_model": bool(form.uses_model)}
    if form.every_amount is None:
        config["every"] = email_default_every(form.uses_model)
    elif not isinstance(form.every_amount, int) or form.every_amount < 1 or form.every_unit not in {"m", "h", "d"}:
        errors.append("The check interval must be a whole number of at least 1.")
    else:
        config["every"] = f"{form.every_amount}{form.every_unit}"
    if "every" in config and (_duration_seconds(config["every"]) or 0) < EMAIL_MIN_EVERY_SECONDS:
        errors.append("The check interval is at least 60 seconds.")
    if form.max_batch is None:
        config["max_batch"] = EMAIL_DEFAULT_MAX_BATCH
    elif isinstance(form.max_batch, bool) or not isinstance(form.max_batch, int) or not 1 <= form.max_batch <= EMAIL_MAX_BATCH:
        errors.append(f"At most this many emails per run: a whole number from 1 to {EMAIL_MAX_BATCH}.")
    else:
        config["max_batch"] = form.max_batch
    flt: Dict[str, Any] = {}
    from_in = _email_list(form.from_in, EMAIL_TEXT["from_in"], is_plain_address, "an email address", errors)
    if from_in:
        flt["from_in"] = from_in
    domains = _email_list(form.from_domain_in, EMAIL_TEXT["from_domain_in"], is_plain_domain, "a domain like example.com", errors)
    if domains:
        flt["from_domain_in"] = domains
    to_in = _email_list(form.to_in, EMAIL_TEXT["to_in"], is_plain_address, "an email address", errors)
    if to_in:
        flt["to_in"] = to_in
    subject = str(form.subject_contains or "").strip()
    if subject:
        if len(subject) > EMAIL_MAX_SUBJECT_CONTAINS or "\n" in subject or "\r" in subject:
            errors.append(f"{EMAIL_TEXT['subject_contains']}: one line of at most {EMAIL_MAX_SUBJECT_CONTAINS} characters.")
        else:
            flt["subject_contains"] = subject
    if form.has_attachment == "yes":
        flt["has_attachment"] = True
    elif form.has_attachment == "no":
        flt["has_attachment"] = False
    if flt:
        config["filter"] = flt
    return config, errors


def email_trigger_label(config: Mapping[str, Any]) -> str:
    """"When mail arrives in me@example.org · from … · checked every hour · up to 100 per run"."""
    cfg = config if isinstance(config, Mapping) else {}
    f = cfg.get("filter") if isinstance(cfg.get("filter"), Mapping) else {}
    address = mailbox_address(cfg.get("account"))
    parts = [f"When mail arrives in {address}" if address else "When mail arrives in your mailbox"]
    sources = list(f.get("from_in") or []) + list(f.get("from_domain_in") or [])
    if sources:
        parts.append("from " + ", ".join(sources))
    if f.get("to_in"):
        parts.append("to " + ", ".join(f["to_in"]))
    if isinstance(f.get("subject_contains"), str) and f["subject_contains"]:
        parts.append(f"subject contains “{f['subject_contains']}”")
    if f.get("has_attachment") is True:
        parts.append("with attachments")
    if f.get("has_attachment") is False:
        parts.append("without attachments")
    every = cfg.get("every") if isinstance(cfg.get("every"), str) else email_default_every(cfg.get("uses_model") is not False)
    parts.append(f"checked {interval_label(every)}")
    batch = cfg.get("max_batch") if isinstance(cfg.get("max_batch"), int) else EMAIL_DEFAULT_MAX_BATCH
    parts.append(f"up to {batch} per run")
    return " · ".join(parts)


def email_allowed_recipients(mode: str, addresses: str = "") -> Tuple[List[str], List[str]]:
    """Result recipients: ``["self"]`` for "only me",
    ``["self", ...addresses]`` for "me and these addresses" (at least one)."""
    if mode != "list":
        return ["self"], []
    errors: List[str] = []
    items = [a for a in parse_entry_list(addresses) if a != "self"]
    if not items:
        errors.append("Name at least one recipient, or choose Only me.")
    bad = [a for a in items if not is_plain_address(a)]
    if bad:
        errors.append(f"{EMAIL_TEXT['recipients_list']}: {', '.join(bad)} {'is not an email address' if len(bad) == 1 else 'are not email addresses'}.")
    if len(items) + 1 > EMAIL_MAX_ALLOWED_RECIPIENTS:
        errors.append(f"At most {EMAIL_MAX_ALLOWED_RECIPIENTS - 1} addresses.")
    return ["self", *items], errors


def notify_for(email_me: bool, recipients: Optional[List[str]] = None) -> Dict[str, Any]:
    """Result delivery settings; tool permissions are independent."""
    result: Dict[str, Any] = {"channels": ["console", "email"] if email_me else ["console"]}
    if recipients and recipients != ["self"]:
        result["recipients"] = recipients
    return result


def notify_emails(notify: Any) -> bool:
    return isinstance(notify, Mapping) and "email" in (notify.get("channels") or [])


# ------------------------------------------------------- pending commands

# What a control's button says while its command waits for the gateway.
PENDING_TEXT = {
    "pause": "Pausing…",
    "resume": "Resuming…",
    "run_now": "Starting a run…",
    "stop_current": "Stopping…",
    "archive": "Archiving…",
}


def command_confirmed(control: str, before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    """Whether ``after`` (a fresh summary) shows the effect of ``control``
    applied to ``before`` — read from the gateway's state, never assumed."""
    status = after.get("status")
    if control == "pause":
        return status == "paused"
    if control == "resume":
        return status == "active"
    if control == "archive":
        return status == "archived"
    if control == "run_now":
        return int(after.get("occurrence_count") or 0) > int(before.get("occurrence_count") or 0) or occurrence_in_progress(after)
    if control == "stop_current":
        return not occurrence_in_progress(after)
    raise ValueError(f"unknown control {control!r}")


# ------------------------------------------------------ occurrences as chat


@dataclass(frozen=True)
class OccurrenceView:
    row: Mapping[str, Any]
    tone: str  # quiet | notified | failed | waiting | running
    notable: bool
    badge: str
    status_text: str
    can_discuss: bool


def occurrence_tone(row: Mapping[str, Any]) -> str:
    if row.get("status") == "failed":
        return "failed"
    if row.get("waits") or row.get("status") == "waiting":
        return "waiting"
    if row.get("notify") is not None:
        return "notified"
    if row.get("status") in {"running", "backoff"}:
        return "running"
    return "quiet"


def occurrence_views(rows: Iterable[Mapping[str, Any]]) -> List[OccurrenceView]:
    """Chronological (oldest first) chat pairs, whatever the page order."""
    out: List[OccurrenceView] = []
    for row in sorted((r for r in rows if isinstance(r, Mapping)), key=lambda r: int(r.get("index") or 0)):
        tone = occurrence_tone(row)
        attempts = int(row.get("attempts") or 1)
        attempts_text = f"{attempts} {'attempt' if attempts == 1 else 'attempts'}"
        badge = {
            "failed": f"Failed after {attempts_text}",
            "waiting": "Waiting for you",
            "notified": "Notified",
            "running": "Running",
        }.get(tone, "")
        status = str(row.get("status") or "")
        status_text = f"completed after {attempts_text}" if status == "completed" and attempts > 1 else status
        out.append(
            OccurrenceView(
                row=row,
                tone=tone,
                notable=tone in {"failed", "waiting", "notified"},
                badge=badge,
                status_text=status_text,
                can_discuss=status not in _IN_PROGRESS,
            )
        )
    return out


# ---------------------------------------------------------------- attention


def attention_ack_cursor(summary: Mapping[str, Any]) -> Optional[str]:
    """The cursor to acknowledge after showing ``attention.items``: the LAST
    DISPLAYED item's, never ``attention.cursor`` (items beyond those shown stay
    unseen)."""
    attention = summary.get("attention") if isinstance(summary, Mapping) else None
    items = attention.get("items") if isinstance(attention, Mapping) else None
    if isinstance(items, list) and items and isinstance(items[-1], Mapping):
        cursor = items[-1].get("cursor")
        return cursor if isinstance(cursor, str) and cursor else None
    return None


def new_failure_indices(summary: Mapping[str, Any]) -> List[int]:
    """The unseen runs among ``new_result_indices`` that failed (``kind == "failure"``)."""
    attention = summary.get("attention") if isinstance(summary, Mapping) else None
    out: List[int] = []
    for item in (attention.get("items") if isinstance(attention, Mapping) else None) or []:
        if isinstance(item, Mapping) and item.get("kind") == "failure":
            try:
                out.append(int(item.get("index")))
            except (TypeError, ValueError):
                continue
    return out


def new_result_indices(summary: Mapping[str, Any]) -> List[int]:
    """The run indices of the unseen results (``attention.items``) — the runs the
    "N new results" notice is about, marked "New result" when the automation opens."""
    attention = summary.get("attention") if isinstance(summary, Mapping) else None
    items = attention.get("items") if isinstance(attention, Mapping) else None
    out: List[int] = []
    for item in items or []:
        if not isinstance(item, Mapping):
            continue
        try:
            index = int(item.get("index"))
        except (TypeError, ValueError):
            continue
        if index not in out:
            out.append(index)
    return out


def automations_with_new_results(summaries: Iterable[Mapping[str, Any]]) -> List[str]:
    """The ids of the automations with unseen results, in list order (one id once)."""
    out: List[str] = []
    for summary in summaries or []:
        if not isinstance(summary, Mapping):
            continue
        attention = summary.get("attention") if isinstance(summary.get("attention"), Mapping) else {}
        aid = str(summary.get("automation_id") or "").strip()
        if aid and aid not in out and int(attention.get("unseen_count") or 0) > 0:
            out.append(aid)
    return out


def attention_total(summaries: Iterable[Mapping[str, Any]]) -> int:
    """Unread count for the tray and the section: unseen items + pending waits."""
    total = 0
    for summary in summaries:
        attention = summary.get("attention") if isinstance(summary, Mapping) else None
        if isinstance(attention, Mapping):
            total += int(attention.get("unseen_count") or 0) + int(attention.get("pending_waits") or 0)
    return total


def group_by_automation(summaries: Iterable[Mapping[str, Any]]) -> List[Mapping[str, Any]]:
    """One row per ``automation_id`` (the last summary seen for an id wins;
    first-seen order kept). Never grouped by session."""
    order: List[str] = []
    by_id: Dict[str, Mapping[str, Any]] = {}
    for summary in summaries:
        if not isinstance(summary, Mapping):
            continue
        aid = summary.get("automation_id")
        if not isinstance(aid, str) or not aid:
            continue
        if aid not in by_id:
            order.append(aid)
        by_id[aid] = summary
    return [by_id[aid] for aid in order]


@dataclass(frozen=True)
class AttentionNotice:
    """One tray notification."""

    key: str
    automation_id: str
    title: str
    body: str
    kind: str  # notify | failure | wait


class NotificationLedger:
    """Which attention items and waits were already notified (per gateway).

    Persisted so a relaunch does not replay old notifications; the gateway's
    seen cursor is a different thing (it moves when the user VIEWS the
    automation). Keys are opaque: ``item:<automation_id>:<cursor>`` and
    ``wait:<run_id>:<wait_key>``. Bounded.
    """

    MAX_KEYS = 2000

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = Path(path) if path is not None else None
        self._lock = threading.Lock()
        self._keys: List[str] = []
        if self._path is not None and self._path.exists():
            try:
                data = json.loads(self._path.read_text(encoding="utf-8"))
                keys = data.get("notified") if isinstance(data, dict) else None
                if isinstance(keys, list):
                    self._keys = [str(k) for k in keys if isinstance(k, str)][-self.MAX_KEYS :]
            except Exception:
                self._keys = []

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._keys

    def add(self, keys: Iterable[str]) -> None:
        with self._lock:
            changed = False
            for key in keys:
                if key not in self._keys:
                    self._keys.append(key)
                    changed = True
            if not changed:
                return
            self._keys = self._keys[-self.MAX_KEYS :]
            if self._path is None:
                return
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp = tempfile.mkstemp(dir=str(self._path.parent), prefix=".notified-")
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump({"schema_version": 1, "notified": self._keys}, handle)
                os.replace(tmp, self._path)
            except Exception:
                pass  # in-memory dedupe still holds for this process


def new_attention_notices(
    summaries: Iterable[Mapping[str, Any]],
    attention_pages: Mapping[str, Sequence[Mapping[str, Any]]],
    ledger: NotificationLedger,
) -> List[AttentionNotice]:
    """Notices not yet notified: every unseen attention item (from the paged
    ``…/attention`` route when fetched, else the summary's own items) and every
    pending interactive wait. Quiet occurrences never produce an item, so they
    never notify. The caller records the keys once the notices are shown."""
    out: List[AttentionNotice] = []
    for summary in summaries:
        aid = str(summary.get("automation_id") or "")
        title = str(summary.get("title") or "Automation")
        attention = summary.get("attention") if isinstance(summary.get("attention"), Mapping) else {}
        items = attention_pages.get(aid)
        if items is None:
            items = attention.get("items") if isinstance(attention.get("items"), list) else []
        for item in items:
            if not isinstance(item, Mapping):
                continue
            cursor = str(item.get("cursor") or "")
            if not cursor:
                continue
            key = f"item:{aid}:{cursor}"
            if key in ledger:
                continue
            kind = str(item.get("kind") or "notify")
            out.append(
                AttentionNotice(
                    key=key,
                    automation_id=aid,
                    title=str(item.get("title") or title),
                    body=str(item.get("body") or ("The automation failed." if kind == "failure" else "")),
                    kind=kind,
                )
            )
        waits = attention.get("waits") if isinstance(attention.get("waits"), list) else []
        for wait in waits:
            if not isinstance(wait, Mapping):
                continue
            run_id, wait_key = str(wait.get("run_id") or ""), str(wait.get("wait_key") or "")
            if not run_id or not wait_key:
                continue
            key = f"wait:{run_id}:{wait_key}"
            if key in ledger:
                continue
            asks_approval = wait.get("kind") == "tool_approval"
            out.append(
                AttentionNotice(
                    key=key,
                    automation_id=aid,
                    title=f"{title} needs your approval" if asks_approval else f"{title} is waiting for you",
                    body=str(wait.get("prompt") or "A run is waiting for your answer."),
                    kind="wait",
                )
            )
    return out


# -------------------------------------------------------- regular sessions

# The regular session list shows chats and discussions; automation and
# occurrence sessions live under the Automations section. A row without a
# `session_kind` comes from a gateway that does not stamp it yet: a chat.
REGULAR_SESSION_KINDS = frozenset({"chat", "discussion"})


def is_regular_session_kind(kind: Any) -> bool:
    value = str(kind or "").strip()
    return value == "" or value in REGULAR_SESSION_KINDS


# ----------------------------------------------------------------- schedule


@dataclass(frozen=True)
class ScheduleWhen:
    """The "When" choice: ``kind="every"`` with ``amount``/``unit`` (m|h|d);
    ``kind="once"`` with ``at`` = ``YYYY-MM-DD HH:MM`` (a wall time in the
    account's zone); ``kind="daily"`` / ``"weekly"`` (``days``) / ``"monthly"``
    (``day`` 1..31 or ``"last"``) with ``at`` = ``HH:MM``."""

    kind: str
    amount: int = 0
    unit: str = "h"
    at: str = ""
    days: Tuple[str, ...] = ()
    day: Any = 1


SCHEDULE_PRESETS: Tuple[Tuple[str, ScheduleWhen], ...] = (
    ("every 5 minutes", ScheduleWhen("every", 5, "m")),
    ("every 30 minutes", ScheduleWhen("every", 30, "m")),
    ("every hour", ScheduleWhen("every", 1, "h")),
    ("every 8 hours", ScheduleWhen("every", 8, "h")),
    ("every 24 hours", ScheduleWhen("every", 24, "h")),
    ("every 7 days", ScheduleWhen("every", 7, "d")),
)

_LOCAL_INPUT_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(:\d{2})?$")


def utc_from_input(value: str) -> Optional[str]:
    """``YYYY-MM-DD HH:MM[:SS]`` read as UTC → RFC3339, or None."""
    m = _LOCAL_INPUT_RE.match(str(value or "").strip())
    if not m:
        return None
    ts = f"{m.group(1)}T{m.group(2)}{m.group(3) or ':00'}Z"
    return ts if _parse_ts(ts) is not None else None


# The kit's consent line (panel_core.ts TOOL_APPROVAL_CONSENT), shown under "Run without asking".
TOOL_APPROVAL_CONSENT = "Tools run without asking (you approve them now by creating this automation)"
TOOL_APPROVAL_ASK_HINT = "Each tool call waits for your approval in the automation's timeline."


def schedule_config(
    when: ScheduleWhen, *, start_at: str = "", count: Optional[int] = None, until: str = ""
) -> Tuple[Dict[str, Any], List[str]]:
    """The ``schedule@2`` config of a "When" choice + the reasons it is invalid
    (the kit's ``scheduleConfigFrom``, "R16.1 API — FINAL"): Repeat →
    ``{kind:"every", every, start_at?, count?, until?}`` (a fixed UTC interval);
    Once → ``{kind:"once", at:"YYYY-MM-DDTHH:MM"}`` (a wall time the gateway
    reads in the account's zone); Daily / Weekly / Monthly → the calendar rule
    with the optional ``count`` / ``until``. No ``time_zone``: the gateway fills
    the owner's."""
    errors: List[str] = []
    config: Dict[str, Any] = {}
    if when.kind == "once":
        m = _LOCAL_INPUT_RE.match(str(when.at or "").strip())
        at = f"{m.group(1)}T{m.group(2)}" if m else ""
        if not at or not _WALL_DATETIME_RE.match(at):
            return {}, [SCHEDULE_TEXT["error_once"]]
        return {"kind": "once", "at": at}, errors
    if when.kind in CALENDAR_KINDS:
        config, errors = calendar_config(when)
        if errors:
            return {}, errors
        _limits(config, errors, count=count, until=until)
        return (config, []) if not errors else ({}, errors)
    config["kind"] = "every"
    if when.unit not in {"m", "h", "d"} or not isinstance(when.amount, int) or when.amount < 1:
        errors.append("The interval must be a whole number of minutes, hours or days (at least 1).")
    else:
        config["every"] = f"{when.amount}{when.unit}"
    if start_at:
        s = utc_from_input(start_at)
        if not s:
            errors.append("First run must be a date and time (UTC).")
        else:
            config["start_at"] = s
    if count is not None:
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            errors.append("Stop after this many runs must be a whole number of at least 1.")
        else:
            config["count"] = count
    if until:
        u = utc_from_input(until)
        if not u:
            errors.append("Stop at must be a date and time (UTC).")
        else:
            config["until"] = u
    return config, errors


def _limits(config: Dict[str, Any], errors: List[str], *, count: Optional[int], until: str) -> None:
    """``count`` / ``until`` of a calendar rule (the Repeat wording and checks)."""
    if count is not None:
        if not isinstance(count, int) or isinstance(count, bool) or count < 1:
            errors.append("Stop after this many runs must be a whole number of at least 1.")
        else:
            config["count"] = count
    if until:
        u = utc_from_input(until)
        if not u:
            errors.append("Stop at must be a date and time (UTC).")
        else:
            config["until"] = u


def schedule_trigger(
    when: ScheduleWhen, *, start_at: str = "", count: Optional[int] = None, until: str = ""
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """The ``schedule@2`` trigger of a "When" choice, or the reasons it is incomplete."""
    config, errors = schedule_config(when, start_at=start_at, count=count, until=until)
    if errors:
        return None, errors
    return {"source_id": "schedule", "source_version": SCHEDULE_VERSION, "config": config}, []


def default_title(prompt: str) -> str:
    """The prompt's first line, at most 120 characters."""
    lines = str(prompt or "").strip().split("\n")
    first = lines[0].strip() if lines else ""
    return first if len(first) <= 120 else first[:119] + "…"


def target_from_workflow(selection: Any) -> Optional[Dict[str, Any]]:
    """The create-request ``target`` for the conversation's workflow selection
    (`preferences.WorkflowSelection`): the gateway default as
    ``{flow_id:"@default", interface}``, else ``{bundle_ref, flow_id}``."""
    if selection is None:
        return None
    flow_id = str(getattr(selection, "flow_id", "") or "")
    if not flow_id:
        return None
    if flow_id == "@default":
        interface = str(getattr(selection, "interface", "") or "")
        return {"flow_id": "@default", "interface": interface} if interface else None
    bundle_id = str(getattr(selection, "bundle_id", "") or "")
    if not bundle_id:
        return None
    version = str(getattr(selection, "bundle_version", "") or "")
    return {"bundle_ref": f"{bundle_id}@{version}" if version else bundle_id, "flow_id": flow_id}


DEFAULT_GROWING_MAX_TOKENS = 50_000
GROWING_CONTEXT_HELP = ("Limits history carried into the next run, keeping recent whole turns. "
                        "The newest turn is kept even if oversized. "
                        "New messages and tool results can grow context beyond this budget.")


def _valid_growing_max_tokens(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _automation_context(mode: str, max_tokens: int) -> Dict[str, Any]:
    return {"mode": mode, **({"growing": {"max_tokens": max_tokens}}
                            if max_tokens != DEFAULT_GROWING_MAX_TOKENS else {})}


def build_create_request(
    *,
    prompt: str,
    when: ScheduleWhen,
    context: str,
    growing_max_tokens: int = DEFAULT_GROWING_MAX_TOKENS,
    target: Optional[Mapping[str, Any]],
    request_id: str,
    title: str = "",
    start_at: str = "",
    count: Optional[int] = None,
    until: str = "",
    tool_approval: str = "auto",
    trigger: str = "schedule",
    email: Optional[EmailTriggerForm] = None,
    notify_email: bool = False,
    email_recipients: Optional[Tuple[str, str]] = None,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """The ``POST /api/gateway/automations`` body, or the reasons it cannot be built.

    ``tool_approval`` (decision D1): ``"auto"`` — creating the automation is
    the consent, its runs use their tools without asking — or ``"ask"``.

    Email (framework backlog 0992): ``trigger="email"`` builds
    ``email.received@1`` from ``email`` (``when`` is then ignored);
    ``notify_email`` sends ``notify: {channels: ["console", "email"]}`` (off
    sends nothing: the server default); ``email_recipients=("list", text)``
    sets ``notify.recipients`` (``("self", "")`` sends nothing)."""
    errors: List[str] = []
    if not target:
        errors.append("This conversation has no workflow to schedule.")
    text = str(prompt or "").strip()
    if not text:
        errors.append("Write the task to run.")
    name = str(title or "").strip() or default_title(text)
    if len(name) > 120:
        errors.append("Title is at most 120 characters.")
    if context not in {"independent", "growing"}:
        errors.append("Context must be Independent or Growing.")
    if context == "growing" and not _valid_growing_max_tokens(growing_max_tokens):
        errors.append("Max growing context must be a positive whole number of tokens.")
    if tool_approval not in {"auto", "ask"}:
        errors.append("Tool approval must be automatic or ask each time.")
    is_email = trigger == "email"
    if is_email:
        config, when_errors = email_trigger_config(email or EmailTriggerForm())
    else:
        config, when_errors = schedule_config(when, start_at=start_at, count=count, until=until)
    errors.extend(when_errors)
    recipients: Optional[List[str]] = None
    if notify_email and email_recipients is not None and email_recipients[0] == "list":
        recipients, rcpt_errors = email_allowed_recipients("list", email_recipients[1])
        errors.extend(rcpt_errors)
    if errors or not target:
        return None, errors
    full_target = dict(target)
    full_target["input_data"] = {**dict(target.get("input_data") or {}), "prompt": text}
    policy: Dict[str, Any] = {"tool_approval": tool_approval}
    body: Dict[str, Any] = {
        "request_id": request_id,
        "title": name,
        "target": full_target,
        "trigger": (
            {"source_id": EMAIL_TRIGGER_SOURCE_ID, "source_version": EMAIL_TRIGGER_SOURCE_VERSION, "config": config}
            if is_email
            else {"source_id": "schedule", "source_version": SCHEDULE_VERSION, "config": config}
        ),
        "context": _automation_context(context, growing_max_tokens if context == "growing" else DEFAULT_GROWING_MAX_TOKENS),
        "policy": policy,
    }
    if notify_email:
        body["notify"] = notify_for(True, recipients)
    return body, []


# ------------------------------------------------------------------- revise


def prepare_workflow_input(schema_response: Mapping[str, Any], supplied: Mapping[str, Any]) -> Dict[str, Any]:
    """Fail closed on unsatisfied required pins before a workflow switch."""
    schema = schema_response.get("input_data_schema") or schema_response
    if not isinstance(schema, Mapping) or not isinstance(schema.get("properties"), Mapping):
        raise ValueError("This workflow does not report its input requirements. Choose another workflow.")
    inputs = dict(schema_response.get("defaults") or {})
    for key, field in schema["properties"].items():
        if isinstance(field, Mapping) and "default" in field:
            inputs[key] = field["default"]
    inputs.update(supplied)
    missing = [str(key) for key in schema.get("required", []) if key not in inputs]
    if missing:
        raise ValueError("This workflow needs additional inputs: " + ", ".join(missing) + ". Configure a new automation from that workflow's input form, or choose a compatible workflow.")
    return inputs


# ------------------------------------------------ the target's inputs (one place)

#: Keys the gateway derives from a workspace payload when it stores a definition: dropped on every change.
WORKSPACE_DERIVED_KEYS = ("workspace_access_mode", "workspace_allowed_paths")


def _is_workspace_payload(value: Any) -> bool:
    return isinstance(value, Mapping) and isinstance(value.get("folders"), list)


def workspace_payload(value: Optional[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """The stored shape ``{posture, default_mode, folders: [{path, mode}]}`` (None stays None)."""
    if value is None:
        return None
    return {
        "posture": str(value.get("posture") or ""),
        "default_mode": str(value.get("default_mode") or "rw"),
        "folders": [{"path": str(r.get("path") or ""), "mode": str(r.get("mode") or "")} for r in value.get("folders") or []],
    }


def automation_workspace(definition: Optional[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """The definition's ``target.input_data.workspace`` or None ("Use my default")."""
    target = (definition or {}).get("target") if isinstance(definition, Mapping) else None
    data = target.get("input_data") if isinstance(target, Mapping) else None
    value = data.get("workspace") if isinstance(data, Mapping) else None
    return workspace_payload(value) if _is_workspace_payload(value) else None


def with_workspace(input_data: Optional[Mapping[str, Any]], value: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """``input_data`` with this payload (None = removed: "Use my default"); the derived keys are dropped."""
    out = dict(input_data or {})
    for key in WORKSPACE_DERIVED_KEYS:
        out.pop(key, None)
    if value is None:
        out.pop("workspace", None)
    else:
        out["workspace"] = workspace_payload(value)
    return out


def with_target_tools(target: Mapping[str, Any], tools: Optional[List[str]]) -> Dict[str, Any]:
    """``target`` offering ``tools`` (``input_data.tools`` and ``_runtime.allowed_tools``); None =
    the workflow's own defaults (both removed). Never mutates ``target``."""
    result = copy.deepcopy(dict(target))
    data = result.setdefault("input_data", {})
    if tools is None:
        data.pop("tools", None)
        runtime = data.get("_runtime")
        if isinstance(runtime, dict):
            runtime.pop("allowed_tools", None)
    else:
        data["tools"] = list(tools)
        data.setdefault("_runtime", {})["allowed_tools"] = list(tools)
    return result


def retarget_input(data: Mapping[str, Any]) -> Dict[str, Any]:
    """The inputs a run keeps when the automation moves to another workflow (the kit's
    ``retargetAutomationInput``): the portable agent settings only; a different workflow owns
    its own input defaults. ``_runtime`` is written only when something in it is kept."""
    keys = ("prompt", "tools", "provider", "model", "temperature", "seed", "max_iterations", "max_in_tokens", "system", "_limits")
    out = {key: copy.deepcopy(data[key]) for key in keys if key in data}
    runtime = data.get("_runtime")
    if isinstance(runtime, Mapping):
        allowed = ("allowed_tools", "provider", "model", "thinking", "speculation", "stream")
        kept = {key: copy.deepcopy(runtime[key]) for key in allowed if key in runtime}
        if kept:
            out["_runtime"] = kept
    return out


# ---------------------------------------- the model an automation runs on

MODEL_HALF_PAIR_ERROR: str = EDIT_WORDS["edit"]["model_half_pair"]


def _model_text(value: Any) -> str:
    if isinstance(value, bool):
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(value)
    return ""


def automation_model_from(input_data: Any) -> Dict[str, Any]:
    """THE one reading of an automation's model choice in ``definition.target.input_data`` (the kit's
    ``automationModelFrom``, every case of ``automation_model_cases.json``): provider/model from
    ``provider``/``model``, else ``_runtime.provider``/``_runtime.model``, only as a pair (half a pair
    reads as nothing chosen); ``reasoning`` from ``_runtime.thinking``; ``speculation`` (MTP) from
    ``_runtime.speculation`` as stored. ``{"provider": "", "model": ""}`` = nothing chosen."""
    data = input_data if isinstance(input_data, Mapping) else {}
    rt = data.get("_runtime")
    runtime = rt if isinstance(rt, Mapping) else {}
    provider = _model_text(data.get("provider")) or _model_text(runtime.get("provider"))
    model = _model_text(data.get("model")) or _model_text(runtime.get("model"))
    pair = bool(provider and model)
    out: Dict[str, Any] = {"provider": provider if pair else "", "model": model if pair else ""}
    reasoning = _model_text(runtime.get("thinking"))
    if reasoning:
        out["reasoning"] = reasoning
    if "speculation" in runtime:
        out["speculation"] = copy.deepcopy(runtime["speculation"])
    return out


def with_automation_model(input_data: Mapping[str, Any], value: Mapping[str, Any]) -> Dict[str, Any]:
    """``input_data`` with the model choice written where `automation_model_from` reads it (the
    kit's ``withAutomationModel``): the pair at BOTH ``provider``/``model`` and
    ``_runtime.provider``/``_runtime.model``, ``_runtime.thinking``, ``_runtime.speculation``
    (False = MTP off), values as given. An unset value (missing, None, "") REMOVES its key at both
    levels, and an emptied ``_runtime`` is removed. Half a pair raises ValueError. Never mutates."""
    provider, model = value.get("provider"), value.get("model")
    if bool(provider) != bool(model):
        raise ValueError(MODEL_HALF_PAIR_ERROR)
    out = copy.deepcopy(dict(input_data))
    rt = out.get("_runtime")
    runtime: Dict[str, Any] = dict(rt) if isinstance(rt, Mapping) else {}

    def put(target: Dict[str, Any], key: str, v: Any) -> None:
        if v is None or (isinstance(v, str) and v == ""):
            target.pop(key, None)
        else:
            target[key] = copy.deepcopy(v)

    put(out, "provider", provider)
    put(out, "model", model)
    put(runtime, "provider", provider)
    put(runtime, "model", model)
    put(runtime, "thinking", value.get("reasoning"))
    put(runtime, "speculation", value.get("speculation"))
    if runtime:
        out["_runtime"] = runtime
    else:
        out.pop("_runtime", None)
    return out


def _model_key(value: Mapping[str, Any]) -> str:
    """The comparable form of a model choice: the values the mapping would write (the kit's ``modelKey``)."""
    return json.dumps(
        [value.get("provider") or "", value.get("model") or "", value.get("reasoning") or "", value.get("speculation")],
        sort_keys=True,
    )


#: `revise_changes`: a field the form did not offer (nothing to compare, nothing written).
UNCHANGED: Any = object()


def revise_changes(
    summary: Mapping[str, Any],
    *,
    title: str,
    every: Optional[str],
    context: str,
    growing_max_tokens: Optional[int] = None,
    definition: Optional[Mapping[str, Any]] = None,
    notify_email: Optional[bool] = None,
    email_recipients: Optional[Tuple[str, str]] = None,
    calendar: Optional[ScheduleWhen] = None,
    schedule_kind: Optional[str] = None,
    prompt: Optional[str] = None,
    tool_modes: Optional[Mapping[str, str]] = None,
    tools: Any = UNCHANGED,
    model: Optional[Mapping[str, Any]] = None,
    retarget: Optional[Mapping[str, Any]] = None,
    workspace: Any = UNCHANGED,
) -> Tuple[Optional[Dict[str, Any]], List[str]]:
    """The WHOLE ``PATCH /automations/{id}`` of the Edit form (the kit's ``reviseChanges``): only
    the fields that changed (``None`` when nothing did), or errors.

    A new interval keeps the rest of the trigger config (the server mints a
    new binding and re-anchors so no past tick fires); for ``email.received@1``
    the old ``start_at`` is dropped so the revised trigger never re-reads mail,
    and the interval is at least 60 s. ``schedule_kind`` (every | daily | weekly |
    monthly) different from the stored one writes ``schedule@2`` with the new rule
    (``every``, or ``calendar``) plus the kept ``time_zone`` / ``count`` / ``until``;
    ``start_at`` and ``anchor`` are never carried. With the committed ``definition``,
    ``notify_email`` and ``email_recipients`` update result delivery in ``notify``,
    and the target is built here from what the form holds: per-tool ``tool_modes``
    (else the ``tools`` allow-list), the task (``prompt``), the ``model`` the person
    chose (`automation_model_from`'s shape; None = not chosen), another workflow
    (``retarget``: the new ``{bundle_ref, flow_id}`` / ``{flow_id: "@default", interface}``)
    and the Workspaces value (``workspace``)."""
    errors: List[str] = []
    changes: Dict[str, Any] = {}
    name = str(title or "").strip()
    if not name:
        errors.append(EDIT_WORDS["edit"]["title_required"])
    elif len(name) > 120:
        errors.append("Title is at most 120 characters.")
    elif name != summary.get("title"):
        changes["title"] = name
    trigger = summary.get("trigger") if isinstance(summary.get("trigger"), Mapping) else {}
    config = trigger.get("config") if isinstance(trigger.get("config"), Mapping) else {}
    email_trigger = is_email_trigger(trigger)
    before = config.get("every") if trigger.get("source_id") == "schedule" or email_trigger else None
    before_kind = schedule_kind_of(trigger)
    kind_changed = schedule_kind is not None and before_kind is not None and schedule_kind != before_kind
    if kind_changed:
        # A change of kind (spec E): schedule@2 with the new rule plus the kept time zone and
        # limits; never the old start_at / anchor (the gateway re-anchors from the save).
        kept = {k: config[k] for k in ("time_zone", "count", "until") if k in config}
        if schedule_kind == "every":
            if every is None or parse_duration(every) is None:
                errors.append("Interval must be a whole number of minutes, hours or days (e.g. 30m, 8h, 7d).")
            else:
                changes["trigger"] = {"source_id": "schedule", "source_version": SCHEDULE_VERSION,
                                      "config": {"kind": "every", "every": every, **kept}}
        elif schedule_kind in CALENDAR_KINDS and calendar is not None and calendar.kind == schedule_kind:
            rule, rule_errors = calendar_config(calendar)
            errors.extend(rule_errors)
            if not rule_errors:
                changes["trigger"] = {"source_id": "schedule", "source_version": SCHEDULE_VERSION, "config": {**rule, **kept}}
        else:
            raise ValueError(f"revise_changes: schedule kind {schedule_kind!r} needs its rule (calendar={calendar!r})")
    # An interval is read only for the interval kind (or a kind Edit does not change): a value left
    # in the hidden interval field is never written onto a calendar rule.
    interval_kind = schedule_kind in (None, "every")
    if every is not None and every != before and not kind_changed and interval_kind:
        if parse_duration(every) is None:
            errors.append("Interval must be a whole number of minutes, hours or days (e.g. 30m, 8h, 7d).")
        elif email_trigger and (_duration_seconds(every) or 0) < EMAIL_MIN_EVERY_SECONDS:
            errors.append("The check interval is at least 60 seconds.")
        else:
            new_config = {**dict(config), "every": every}
            if email_trigger:
                new_config.pop("start_at", None)
            changes["trigger"] = {
                "source_id": trigger.get("source_id"),
                "source_version": trigger.get("source_version"),
                "config": new_config,
            }
    if calendar is not None and is_schedule_v2(trigger) and not kind_changed:
        before_rule = calendar_when_from(config)
        if before_rule is not None and calendar != before_rule:
            rule, rule_errors = calendar_config(calendar)
            errors.extend(rule_errors)
            if not rule_errors:
                # The automation keeps its own time zone and its limits (count / until) from
                # the binding; the form edits only the rule (as the kit; start_at not carried).
                rule.update({k: config[k] for k in ("time_zone", "count", "until") if k in config})
                changes["trigger"] = {"source_id": trigger.get("source_id"), "source_version": trigger.get("source_version"), "config": rule}
    before_limit = summary.get("growing_max_tokens", DEFAULT_GROWING_MAX_TOKENS)
    if definition is not None:
        before_limit = (definition.get("context") or {}).get("growing", {}).get("max_tokens", before_limit)
    limit = before_limit if growing_max_tokens is None or context != "growing" else growing_max_tokens
    if context not in {"independent", "growing"}:
        errors.append("Context must be Independent or Growing.")
    elif not _valid_growing_max_tokens(limit):
        errors.append("Max growing context must be a positive whole number of tokens.")
    elif context != summary.get("context_mode") or limit != before_limit:
        changes["context"] = _automation_context(context, limit)
    if definition is not None and notify_email is not None:
        current = list((definition.get("notify") or {}).get("recipients") or ["self"])
        wanted, rcpt_errors = (email_allowed_recipients(*email_recipients)
                               if notify_email and email_recipients is not None else (current, []))
        errors.extend(rcpt_errors)
        if not rcpt_errors and (bool(notify_email) != notify_emails(definition.get("notify")) or wanted != current):
            changes["notify"] = notify_for(bool(notify_email), wanted)
    target = copy.deepcopy(dict(definition.get("target") or {})) if definition is not None else None
    before_model = automation_model_from((target or {}).get("input_data")) if target is not None else None
    model_changed = model is not None and before_model is not None and _model_key(model) != _model_key(before_model)
    if model_changed and bool(model.get("provider")) != bool(model.get("model")):
        errors.append(MODEL_HALF_PAIR_ERROR)
    target_input = (target or {}).get("input_data")
    before_prompt = target_input.get("prompt") if isinstance(target_input, Mapping) else None
    if prompt is not None and isinstance(before_prompt, str) and not str(prompt).strip():
        errors.append(EDIT_WORDS["edit"]["task_required"])  # the kit's rule: a task cannot be emptied
    if summary.get("flow_missing") is True and target is not None and retarget is None:
        # Spec D: the pinned flow is not installed; resending it is a 422, so Save needs another one.
        errors.append(EDIT_WORDS["edit"]["flow_not_installed"])
    if errors:
        return None, errors
    if target is not None:
        _revise_target(changes, definition or {}, target, prompt=prompt, tool_modes=tool_modes, tools=tools,
                       model=model if model_changed else None, retarget=retarget, workspace=workspace)
    return (changes or None), []


def _revise_target(
    changes: Dict[str, Any],
    definition: Mapping[str, Any],
    target: Dict[str, Any],
    *,
    prompt: Optional[str],
    tool_modes: Optional[Mapping[str, str]],
    tools: Any,
    model: Optional[Mapping[str, Any]],
    retarget: Optional[Mapping[str, Any]],
    workspace: Any,
) -> None:
    """The target half of `revise_changes`, merged into ``changes`` in one order: the tools, the
    task, the model, another workflow, the Workspaces value. Each step builds on the target the
    previous ones wrote (else the definition's)."""

    def base(keys: Tuple[str, ...]) -> Dict[str, Any]:
        return changes.get("target") or {key: copy.deepcopy(target[key]) for key in keys if key in target}

    if tool_modes is not None and dict(tool_modes) != automation_tool_modes(definition, list(tool_modes)):
        # Per-tool Off / Ask / Auto: the offered tools and the definition's own approvals.
        changes.update(tool_mode_changes({**dict(definition), "target": target}, tool_modes))
    elif tools is not UNCHANGED and tools != target_tool_names(target):
        moved = with_target_tools(target, tools)
        changes["target"] = {key: moved[key] for key in ("bundle_ref", "flow_id", "input_data") if key in moved}
    data = target.get("input_data") if isinstance(target.get("input_data"), Mapping) else {}
    before_prompt = data.get("prompt")
    text = str(prompt or "").strip()
    if prompt is not None and isinstance(before_prompt, str) and text and text != before_prompt.strip():
        current = base(("bundle_ref", "flow_id", "interface", "input_data"))
        changes["target"] = {**current, "input_data": {**(current.get("input_data") or {}), "prompt": text}}
    if model is not None:
        current = base(("bundle_ref", "flow_id", "input_data"))
        changes["target"] = {**current, "input_data": with_automation_model(current.get("input_data") or {}, model)}
    if retarget is not None:
        current_input = (changes.get("target") or target).get("input_data") or {}
        changes["target"] = {**copy.deepcopy(dict(retarget)), "input_data": retarget_input(current_input)}
    if workspace is not UNCHANGED and (retarget is not None or workspace != automation_workspace(definition)):
        # The Workspaces section's value rides the same revision (target.input_data.workspace); after
        # a move to another workflow (which keeps the portable inputs only) it is written again.
        current = base(("bundle_ref", "flow_id", "input_data"))
        changes["target"] = {**current, "input_data": with_workspace(current.get("input_data") or {}, workspace)}


def schedule_kind_of(trigger: Any) -> Optional[str]:
    """The Edit form's kind of a stored trigger: "every" for a fixed interval (schedule@1, or
    schedule@2 ``kind: every``), "daily" / "weekly" / "monthly" for a calendar rule; None for
    anything Edit does not change the kind of (an email check, an event, a one-shot)."""
    t = trigger if isinstance(trigger, Mapping) else {}
    if t.get("source_id") != "schedule":
        return None
    config = t.get("config") if isinstance(t.get("config"), Mapping) else {}
    if is_schedule_v2(t):
        kind = config.get("kind")
        if kind in CALENDAR_KINDS:
            return str(kind)
        return "every" if kind == "every" and isinstance(config.get("every"), str) else None
    return "every" if isinstance(config.get("every"), str) else None


# ------------------------------------------------ the automation as a chat
#
# Design pass 2026-10-28 (operator: "it should be our conventional chat"): an
# automation opens in the palette's chat surface. These are the words of that
# surface — a compact header (one status chip, one schedule chip, one next-run
# chip), a readable system line per run instead of the runtime's bracketed
# trigger envelope, and the "Continued as a session" notices. No raw id is
# ever part of these strings (ADR 0043).

# The first line the runtime composes into a run's task turn
# (abstractruntime automations/controller.py `_render_prompt`):
# "[Trigger schedule@1 · occurrence 1 · fired 2026-10-09T23:06:22+00:00]".
_TRIGGER_ENVELOPE_RE = re.compile(r"^\s*\[Trigger [^\]\n]*\][ \t]*(?:\r?\n|$)")
# The untrusted-input frame the runtime appends after the task for an email,
# feed or webhook run (abstractruntime email/frame.py `email_frame`,
# triggers/event_frame.py `connection_events_frame`): "[Email trigger: 2 new
# message(s). …boundary <hex>…]" then each item between boundary markers. It is
# the run's input data, framed for the model — not words for a person.
_INPUT_FRAME_RE = re.compile(r"^\[([^\]\n]{1,200}?) trigger: (\d+) new (message|event)\(s\)\.", re.M)

# What started a run, in words (the envelope's / row's `trigger.source_id`).
TRIGGER_RUN_WORDS = {
    "schedule": "Scheduled",
    "manual": "Run now",
    "email.received": "Email received",
    "feed.item": "New feed item",
    "webhook.received": "Web address called",
}


def split_trigger_envelope(user_turn: Any) -> Tuple[str, str]:
    """``(envelope, task)``: the runtime's bracketed first line (``""`` when the
    turn has none) and the task text people read — without that line and
    without the untrusted-input frame an email / feed / webhook run carries
    after the task (its boundary token and raw ids are not for people)."""
    text = str(user_turn or "")
    m = _TRIGGER_ENVELOPE_RE.match(text)
    envelope, rest = (m.group(0).strip(), text[m.end():]) if m else ("", text)
    frame = _INPUT_FRAME_RE.search(rest)
    if frame is not None:
        rest = rest[: frame.start()]
    return envelope, rest.strip()


def trigger_input_count(user_turn: Any) -> str:
    """ "2 new emails" / "1 new event" from the run's input frame; "" when none."""
    m = _INPUT_FRAME_RE.search(str(user_turn or ""))
    if m is None:
        return ""
    count = int(m.group(2))
    noun = "email" if m.group(1) == "Email" else m.group(3)
    return f"{count} new {noun}{'' if count == 1 else 's'}"


def _clock_12h(dt: datetime) -> str:
    # The chat cards' clock ("05:40 PM", `app._format_message_timestamp`).
    return f"{dt.hour % 12 or 12:02d}:{dt.minute:02d} {'AM' if dt.hour < 12 else 'PM'}"


def readable_when(ts: Any, *, now: Optional[datetime] = None) -> str:
    """ "Today at 4:28 PM", "Yesterday at 9:00 AM", "Oct 9 at 11:06 PM", "Oct 9, 2025 at
    11:06 PM" — in the person's own time zone (the stamp is a UTC instant)."""
    when = _parse_ts(ts)
    if when is None:
        return ""
    local = when.astimezone()
    today = (now or datetime.now(timezone.utc)).astimezone().date()
    clock = _clock_12h(local)
    if local.date() == today:
        return f"Today at {clock}"
    if (today - local.date()).days == 1:
        return f"Yesterday at {clock}"
    day = f"{local.strftime('%b')} {local.day}"
    if local.year != today.year:
        day = f"{day}, {local.year}"
    return f"{day} at {clock}"


def occurrence_system_line(row: Mapping[str, Any], *, now: Optional[datetime] = None) -> Tuple[str, str]:
    """``(line, tooltip)`` above a run in the automation's chat: "Scheduled run 1 ·
    Oct 9 at 11:06 PM", "Run now · run 4 · Today at 7:12 AM". Never the bracketed
    envelope, never a command or run id (the served ``trigger.summary`` of a
    run-now names its command id, so it is not used)."""
    trigger = row.get("trigger") if isinstance(row.get("trigger"), Mapping) else {}
    source = str(trigger.get("source_id") or "")
    index = int(row.get("index") or 0)
    word = TRIGGER_RUN_WORDS.get(source, "Triggered")
    head = f"Scheduled run {index}" if source == "schedule" else f"{word} · run {index}"
    received = trigger_input_count(row.get("user_turn"))
    if received:
        head = f"{head} · {received}"
    when = readable_when(row.get("fired_at"), now=now)
    line = f"{head} · {when}" if when else head
    fired = _parse_ts(row.get("fired_at"))
    tooltip = head
    if fired is not None:
        local = fired.astimezone()
        tooltip = (
            f"{head}, started {local.strftime('%A')}, {local.strftime('%B')} {local.day}, {local.year} "
            f"at {_clock_12h(local)} (your time)"
        )
    return line, tooltip


def status_chip(summary: Mapping[str, Any]) -> Tuple[str, str]:
    """``(text, tone)`` of the header's ONE status chip: Running… / Active /
    Paused / Archived / Completed / Failed."""
    status = str(summary.get("status") or "")
    if status in {"active", "paused"} and current_run(summary) is not None:
        return "Running…", "running"
    text = STATUS_LABELS.get(status, status.capitalize() or "Unknown")
    tone = {"active": "active", "paused": "paused", "failed": "failed"}.get(status, "ended")
    return text, tone


_UNIT_SHORT = ((re.compile(r"\b(\d+) hours?\b"), r"\1 h"), (re.compile(r"\b(\d+) minutes?\b"), r"\1 min"),
               (re.compile(r"\b(\d+) seconds?\b"), r"\1 s"))


def schedule_chip(summary: Mapping[str, Any]) -> Tuple[str, str]:
    """``(chip, tooltip)``: the served trigger sentence, compacted for a chip
    ("Every 24 hours (UTC)" -> "Every 24 h"; "Every Mon, Tue and Fri at 09:00
    (Europe/Paris) · 10 runs max" -> "Every Mon, Tue and Fri at 09:00"). The
    tooltip keeps the full served sentence and the zone. Nothing is composed:
    the chip is a cut of the gateway's words (round 16 rule)."""
    trigger = summary.get("trigger") if isinstance(summary.get("trigger"), Mapping) else {}
    full = trigger_summary(trigger, summary)
    chip = full.split(" · ")[0].strip()
    chip = re.sub(r"\s*\([^()]*\)\s*$", "", chip).strip() or full
    for pattern, short in _UNIT_SHORT:
        chip = pattern.sub(short, chip)
    lines = [full]
    zone = summary.get("time_zone")
    if isinstance(zone, str) and zone and zone not in full:
        lines.append(f"Times in {zone}.")
    return chip, "\n".join(lines)


def next_run_chip(summary: Mapping[str, Any], *, now: Optional[datetime] = None) -> Tuple[str, str]:
    """``(chip, tooltip)``: "Next in 3 h · 11:06 PM" / "Due now · 11:06 PM"; ``("", "")``
    when nothing is scheduled (paused, ended, an event trigger). The relative part
    is from the served ``next_run_at``, the clock CUT from the served
    ``next_run_local`` (the automation's zone): no zone arithmetic."""
    if summary.get("status") != "active":
        return "", ""
    relative = next_run_text(summary, now=now)  # "next in 14 h" / "next: now" / "next —"
    if relative == "next —":
        # A trigger that waits for something to happen has no next run to show;
        # a schedule without one says so.
        trigger = summary.get("trigger") if isinstance(summary.get("trigger"), Mapping) else {}
        return ("", "") if is_event_trigger(trigger) else ("No next run", "The gateway reports no next scheduled run.")
    # The clock in YOUR time, like the run lines and the cards (the served
    # instant shown in the local zone; nothing is computed). The tooltip keeps
    # the gateway's wall time in the automation's own zone, cut as served.
    when = _parse_ts(summary.get("next_run_at"))
    clock = _clock_12h(when.astimezone()) if when is not None else ""
    head = "Due now" if relative == "next: now" else f"Next in {relative[len('next in '):]}"
    chip = f"{head} · {clock}" if clock else head
    served = format_served_local(summary.get("next_run_local"), summary.get("time_zone"))
    return chip, (f"Next scheduled run: {served}" if served else "Next scheduled run")


def next_run_label(summary: Mapping[str, Any], *, now: Optional[datetime] = None) -> str:
    """The next run as the kit's ``nextRunLabel`` says it: the served ``next_run_local`` and how
    far the served ``next_run_at`` is ("2026-11-29 08:00 Europe/Paris (in 3 h)"); otherwise why
    there is none ("none while paused", "when something new arrives", "when someone presses Run
    now", "none scheduled"). Nothing is computed from a clock but the distance."""
    served = format_served_local(summary.get("next_run_local"), summary.get("time_zone"))
    when = _parse_ts(summary.get("next_run_at"))
    if served and when is not None:
        delta = (when - (now or datetime.now(timezone.utc))).total_seconds()
        return f"{served} ({'due now' if delta < 60 else 'in ' + relative_span(delta)})"
    status = summary.get("status")
    trigger = summary.get("trigger") if isinstance(summary.get("trigger"), Mapping) else {}
    if status == "paused":
        return "none while paused"
    if status == "active" and trigger and is_event_trigger(trigger):
        return "when something new arrives"
    if status == "active" and trigger.get("source_id") == "manual":
        return "when someone presses Run now"
    return "none scheduled"


def restarted_notice(summary: Mapping[str, Any], *, now: Optional[datetime] = None) -> str:
    """What a stopped automation's Restart says once the gateway has taken it (the kit's
    ``useAutomationNoticeAction``): "Back on. Next run: <next run>." when the refreshed summary is
    active, "Back on." until then."""
    words = EDIT_WORDS["failed"]
    if summary.get("status") != "active":
        return str(words["back_on"])
    return str(words["restarted"]).replace("{when}", next_run_label(summary, now=now))


def context_mode_text(summary: Mapping[str, Any]) -> str:
    """The overflow menu's context line."""
    if summary.get("context_mode") == "growing":
        return "Context: Growing — each run sees the previous runs"
    return "Context: Independent — each run starts fresh"


def workflow_text(detail: Mapping[str, Any]) -> str:
    """ "Workflow: basic-agent 0.0.5" from the definition's target — the bundle's
    readable name and version; the flow id (a digest) is not shown (ADR 0043).
    "" when the target names no bundle."""
    definition = detail.get("definition") if isinstance(detail.get("definition"), Mapping) else {}
    target = definition.get("target") if isinstance(definition.get("target"), Mapping) else {}
    ref = str(target.get("bundle_ref") or "").strip()
    if not ref:
        ref = str(target.get("workflow_id") or "").strip().split(":", 1)[0]
    if not ref:
        return ""
    bundle, sep, version = ref.rpartition("@")
    name = f"{bundle} {version}" if sep and bundle else ref
    return f"Workflow: {name}"


def attention_lines(summary: Mapping[str, Any]) -> List[str]:
    """The slim attention notice: "2 runs waiting for you" (results already show
    their own "New result" mark on the run itself)."""
    attention = summary.get("attention") if isinstance(summary.get("attention"), Mapping) else {}
    waiting = int(attention.get("pending_waits") or 0)
    return [f"{waiting} run{'' if waiting == 1 else 's'} waiting for you"] if waiting else []


def continued_sessions(digests: Iterable[Mapping[str, Any]], automation_id: str) -> List[Mapping[str, Any]]:
    """The discussion sessions the gateway lists for this automation (its `/runs`
    rows' ``session_kind`` and ``automation_id``), newest first."""
    aid = str(automation_id or "")
    rows = [
        d for d in digests or []
        if isinstance(d, Mapping) and aid and d.get("session_kind") == "discussion" and str(d.get("automation_id") or "") == aid
    ]
    return sorted(rows, key=lambda d: str(d.get("created_at") or ""), reverse=True)


def continued_line(created_at: Any, more: int = 0, *, now: Optional[datetime] = None) -> str:
    """ "Continued as a session on Oct 27" (+ " · 2 more" when there are others)."""
    when = _parse_ts(created_at)
    if when is None:
        head = "Continued as a session"
    else:
        local = when.astimezone()
        today = (now or datetime.now(timezone.utc)).astimezone().date()
        if local.date() == today:
            day = "today"
        else:
            day = f"on {local.strftime('%b')} {local.day}" + (f", {local.year}" if local.year != today.year else "")
        head = f"Continued as a session {day}"
    return f"{head} · {more} more" if more > 0 else head


# --------------------------------------------------------------- discussion


def discussion_banner(result: Mapping[str, Any], *, occurrence_index: int, title: str = "") -> Tuple[str, str]:
    """``(text, tone)`` of the notice once a message typed in an automation
    became a session: "Continued as a session from “<title>” (run N)". The
    discussion carries the automation's history through run N, mounts the
    automation's files read-only and works in its own writable folder (both
    from the discuss response; see `discussion_workspace_note`). A response
    without ``mounted_workspace`` is said, never papered over."""
    name = f"“{title}”" if str(title or "").strip() else "the automation"
    head = f"Continued as a session from {name} (run {occurrence_index})."
    mounted = str(result.get("mounted_workspace") or "").strip()
    own = str(result.get("workspace_root") or "").strip()
    if not mounted or not own:
        return f"{head} The gateway did not say where its files are.", "warn"
    return head, "info"


def discussion_workspace_note(result: Mapping[str, Any]) -> str:
    """The notice's tooltip: where the session's files are."""
    mounted = str(result.get("mounted_workspace") or "").strip()
    if not mounted:
        return "The gateway did not say where the automation's files are."
    return (
        "It knows the automation's runs up to this one. The automation's files are read-only at "
        f"{mounted}; this session has its own folder."
    )


# ------------------------------------------------------------------- errors

API_ERROR_TEXT = {
    "unauthorized": "Sign in to the gateway to manage automations.",
    "forbidden": "You are not allowed to do this with automations.",
    "automation_not_found": "This automation does not exist (or is not yours).",
    "occurrence_not_found": "That run does not exist.",
    "revision_conflict": "The automation changed since this view loaded. Reload it, then try again.",
    "automation_busy": "A run is already in progress or queued. Wait for it to finish.",
    "invalid_state": "The automation's current state does not allow this.",
    "identity_conflict": "This request id was already used for a different request.",
    "invalid_request": "The gateway rejected the request as malformed.",
    "invalid_definition": "The automation definition is not valid.",
    "unsupported_feature": "The gateway does not support this yet.",
    "unknown_trigger_source": "The gateway does not know this trigger source.",
    "invalid_response": "The gateway gave an unexpected answer.",
    "unreachable": "The gateway could not be reached.",
}


def api_error_text(reason_code: str, message: str = "") -> str:
    """One visible sentence per error code, plus the server's own message."""
    head = API_ERROR_TEXT.get(str(reason_code), f"The gateway refused the request ({reason_code}).")
    detail = str(message or "").strip()
    return f"{head} {detail}" if detail and detail not in head else head


# ------------------------------------------ per-tool modes (operator QA 2026-10-29)

#: The kit's tool vocabulary (abstractuic ui-kit tool_mode_editor.tsx `TOOL_MODE_LABELS`, tool_plan.ts
#: `TOOL_MODES`), in the kit's order.
TOOL_MODES: Tuple[str, ...] = ("off", "ask", "auto")


def target_tool_names(target: Mapping[str, Any]) -> Optional[List[str]]:
    """The tools a target offers its runs (`input_data.tools` within `_runtime.allowed_tools`);
    None = the workflow's own defaults (no explicit list)."""
    data = target.get("input_data") if isinstance(target.get("input_data"), Mapping) else {}
    tools = data.get("tools")
    runtime = data.get("_runtime") if isinstance(data.get("_runtime"), Mapping) else {}
    ceiling = runtime.get("allowed_tools")
    if isinstance(ceiling, list):
        return [name for name in tools if name in ceiling] if isinstance(tools, list) else list(ceiling)
    return list(tools) if isinstance(tools, list) else None


def automation_tool_modes(definition: Mapping[str, Any], names: Iterable[str] = ()) -> Dict[str, str]:
    """Off / Ask / Auto for each tool the definition offers, plus each of ``names`` (the gateway's
    inventory). The definition's named policy (`policy.tool_policy`) decides per tool, exactly as
    the iPhone and the runtime read it (a tool named in neither list asks); without one, the
    automation-wide `policy.tool_approval` does. A tool outside an explicit list is Off."""
    target = definition.get("target") if isinstance(definition.get("target"), Mapping) else {}
    allowed = target_tool_names(target)
    policy = definition.get("policy") if isinstance(definition.get("policy"), Mapping) else {}
    named = policy.get("tool_policy") if isinstance(policy.get("tool_policy"), Mapping) else None
    approval = str(policy.get("tool_approval") or "auto")
    auto = {str(n) for n in (named or {}).get("auto_approve_tools") or []}
    ask = {str(n) for n in (named or {}).get("require_approval_tools") or []}
    out: Dict[str, str] = {}
    for name in [*list(names), *(allowed or [])]:
        name = str(name)
        if allowed is not None and name not in allowed:
            out[name] = "off"
        elif named is not None:
            out[name] = "auto" if name in auto and name not in ask else "ask"
        else:
            out[name] = "auto" if approval == "auto" else "ask"
    return out


def tool_mode_changes(definition: Mapping[str, Any], modes: Mapping[str, str]) -> Dict[str, Any]:
    """The revision that stores ``modes``: the tools offered (`target.input_data.tools` and
    `_runtime.allowed_tools`, every other input kept), the per-tool approvals
    (`policy.tool_policy`), and `policy.tool_approval` ("ask" only when a tool asks)."""
    target = copy.deepcopy(dict(definition.get("target") or {}))
    allowed = sorted(name for name, mode in modes.items() if mode != "off")
    data = target.setdefault("input_data", {})
    data["tools"] = list(allowed)
    data.setdefault("_runtime", {})["allowed_tools"] = list(allowed)
    data["_runtime"].pop("tool_policy", None)  # the definition's policy decides, not runtime vars
    auto = sorted(name for name, mode in modes.items() if mode == "auto")
    ask = sorted(name for name, mode in modes.items() if mode == "ask")
    return {
        "target": {key: target[key] for key in ("bundle_ref", "flow_id", "interface", "input_data") if key in target},
        "policy": {"tool_policy": {"auto_approve_tools": auto, "require_approval_tools": ask}, "tool_approval": "ask" if ask else "auto"},
    }


def tool_approval_line(modes: Mapping[str, str]) -> str:
    """The automation-level state at a glance: "Runs its 4 tools without asking", "Asks before
    2 of its 4 tools", "No tools"."""
    offered = [mode for mode in modes.values() if mode != "off"]
    asking = [mode for mode in offered if mode == "ask"]
    if not offered:
        return "No tools"
    tools = "1 tool" if len(offered) == 1 else f"{len(offered)} tools"
    if not asking:
        return f"Runs its {tools} without asking"
    if len(asking) == len(offered):
        return f"Asks before each of its {tools}" if len(offered) > 1 else "Asks before its tool"
    return f"Asks before {len(asking)} of its {tools}"


def waits_cleared_by_modes(summary: Mapping[str, Any], modes: Mapping[str, str]) -> Tuple[List[Dict[str, Any]], List[Tuple[Dict[str, Any], List[str]]]]:
    """The summary's tool-approval waits split by the new modes: (those whose every call is now
    Auto: approving them is the person's own choice, made in the editor; those still waiting,
    with the tools that keep them waiting)."""
    attention = summary.get("attention") if isinstance(summary.get("attention"), Mapping) else {}
    resume: List[Dict[str, Any]] = []
    still: List[Tuple[Dict[str, Any], List[str]]] = []
    for wait in attention.get("waits") or []:
        if not isinstance(wait, Mapping) or str(wait.get("kind") or "") != "tool_approval":
            continue
        calls = wait.get("details") if isinstance(wait.get("details"), list) else []
        names = [str((c or {}).get("name") or "") for c in calls if isinstance(c, Mapping)]
        if not names:
            continue
        blocking = sorted({n for n in names if modes.get(n) != "auto"})
        if blocking:
            still.append((dict(wait), blocking))
        else:
            resume.append(dict(wait))
    return resume, still
