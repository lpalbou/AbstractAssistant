"""A paused AbstractGateway is said, not hidden behind "thinking" (operator 2026-11-16).

The gateway's run streams send `event: host` (`{paused, paused_at, paused_by, reason}`, no
`id:`) when they open while execution is paused and on every change; `POST runs/start`
answers with `runner_warning`. The client surfaces the host frame, the follower turns it into
a pause callback, the worker into a `gateway_paused` status, and the activity model into the
waiting sentence; on resume the run reads as thinking again.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

import pytest

from abstractassistant.gateway import client as client_mod
from abstractassistant.gateway.client import GatewayClient, GatewayClientConfig
from abstractassistant.gateway.replay_view import follow_run_view
from abstractassistant.ui.activity import GATEWAY_PAUSED_TEXT, RunActivityModel
from abstractassistant.ui.gateway_worker import GatewayWorker

ROOT = "run-1"


class _SseResponse:
    def __init__(self, lines: List[bytes]) -> None:
        self._lines = lines

    def __enter__(self) -> "_SseResponse":
        return self

    def __exit__(self, *exc: Any) -> None:
        return None

    def __iter__(self):
        return iter(self._lines)


def _client() -> GatewayClient:
    return GatewayClient(GatewayClientConfig(base_url="http://gateway.test", auth_token=""))


def _host_frame(paused: bool) -> List[bytes]:
    data = {"paused": paused, "paused_at": "2026-11-16T10:00:00+00:00" if paused else None,
            "paused_by": "operator" if paused else None, "reason": None}
    return [b"event: host\n", b"data: " + json.dumps(data).encode() + b"\n", b"\n"]


@pytest.mark.basic
def test_the_view_stream_surfaces_host_frames_between_view_frames(monkeypatch: pytest.MonkeyPatch) -> None:
    view = {"version": "replay_view_v1", "root_run_id": ROOT, "status": "running"}
    lines = (
        [b"event: view\n", b"id: run-1:1\n", b"data: " + json.dumps(view).encode() + b"\n", b"\n"]
        + _host_frame(True)
        + [b": keep-alive\n", b"\n"]
        + _host_frame(False)
        + [b"event: done\n", b"data: {}\n", b"\n"]
    )
    monkeypatch.setattr(client_mod.urllib.request, "urlopen", lambda req, timeout=0: _SseResponse(lines))
    frames: List[tuple] = []
    _client().stream_run_view(run_id=ROOT, on_frame=lambda ev, i, d: frames.append((ev, i, d)) or None)
    assert [(ev, i) for ev, i, _ in frames] == [("view", "run-1:1"), ("host", ""), ("host", ""), ("done", "")]
    assert frames[1][2]["paused"] is True and frames[1][2]["paused_by"] == "operator"
    assert frames[2][2]["paused"] is False


@pytest.mark.basic
def test_an_unreadable_host_frame_is_skipped_not_a_reconnect(monkeypatch: pytest.MonkeyPatch) -> None:
    lines = [b"event: host\n", b"data: not json\n", b"\n", b"event: done\n", b"data: {}\n", b"\n"]
    monkeypatch.setattr(client_mod.urllib.request, "urlopen", lambda req, timeout=0: _SseResponse(lines))
    frames: List[str] = []
    with pytest.warns(UserWarning, match="unreadable host frame"):
        _client().stream_run_view(run_id=ROOT, on_frame=lambda ev, i, d: frames.append(ev) or None)
    assert frames == ["done"]


@pytest.mark.basic
def test_start_run_keeps_the_runner_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = [{"run_id": "r1", "runner_warning": "gateway execution is paused: queued"}, {"run_id": "r2"}]
    client = _client()
    monkeypatch.setattr(client, "_request_json", lambda **kw: answers.pop(0))
    assert client.start_run(flow_id="f", input_data={}) == "r1"
    assert client.last_runner_warning == "gateway execution is paused: queued"
    assert client.start_run(flow_id="f", input_data={}) == "r2"
    assert client.last_runner_warning is None


def _view(status: str) -> Dict[str, Any]:
    return {"version": "replay_view_v1", "root_run_id": ROOT, "status": status,
            "cursor": {"token": "run-1:1", "records": 1, "runs": {ROOT: 1}}, "runs": [], "messages": [],
            "activities": [], "artifacts": [], "warnings": []}


@pytest.mark.basic
def test_the_follower_reports_pause_changes_and_a_reconnect_starts_unpaused() -> None:
    from abstractassistant.gateway.client import GatewayStreamIdle

    calls = {"n": 0}

    class _Gw:
        def get_run_view(self, **kw):
            return 200, '"run-1:1"', _view("running")

        def stream_run_view(self, *, on_frame, on_open=None, **kw):
            calls["n"] += 1
            on_open()
            if calls["n"] == 1:
                on_frame("host", "", {"paused": True})
                on_frame("host", "", {"paused": True})  # said again: no second callback
                raise GatewayStreamIdle("idle")  # reconnect: the pause was lifted meanwhile
            on_frame("done", "", {})

    seen: List[bool] = []
    follow_run_view(gateway=_Gw(), run_id=ROOT, on_view=lambda v: None, should_stop=lambda: False, on_host=seen.append)
    assert seen == [True, False]


class _Signal:
    def __init__(self) -> None:
        self.items: List[Dict[str, Any]] = []

    def emit(self, item: Dict[str, Any]) -> None:
        self.items.append(item)


@pytest.mark.basic
@pytest.mark.parametrize("run_status, resumed", [("running", "thinking"), ("waiting", "waiting")])
def test_the_worker_says_paused_then_the_runs_own_status_again(run_status: str, resumed: str) -> None:
    """On resume the run goes back to what its view says: a run waiting for the person (an
    approval, a question) is "waiting" again, never "thinking"."""
    pytest.importorskip("abstractruntime.replay")

    class _Gw:
        def supports_replay_view(self) -> bool:
            return True

        def get_run_view(self, **kw):
            return 200, '"run-1:1"', _view(run_status)

        def stream_run_view(self, *, on_frame, on_open=None, **kw):
            on_open()
            on_frame("host", "", {"paused": True, "paused_at": "t", "paused_by": "operator", "reason": None})
            on_frame("host", "", {"paused": False, "paused_at": None, "paused_by": None, "reason": None})
            on_frame("done", "", {})

        def stream_ledger(self, *, stop_signal=None, **kw):
            stop_signal.wait(5)

    worker = GatewayWorker.__new__(GatewayWorker)
    super(GatewayWorker, worker).__init__()
    worker._gateway = _Gw()
    worker._llm_manager = None
    worker._offline = False
    worker.event_emitted = _Signal()
    worker.error_occurred = _Signal()
    worker._follow_view(run_id=ROOT, attach=False)
    statuses = [e["status"] for e in worker.event_emitted.items if e.get("type") == "status"]
    # The view's own status first, then the pause, then the run's own status on resume.
    assert statuses[-2:] == ["gateway_paused", resumed], worker.event_emitted.items
    assert statuses.count("gateway_paused") == 1


@pytest.mark.basic
def test_the_activity_header_says_the_message_waits_until_resumed() -> None:
    model = RunActivityModel(ROOT)
    model.apply_event({"type": "cycle", "iteration": 1})
    model.apply_event({"type": "status", "status": "gateway_paused"})
    assert model.header_text() == GATEWAY_PAUSED_TEXT
    assert model.header_tone() == "paused"
    model.apply_event({"type": "status", "status": "thinking"})
    assert model.header_text() != GATEWAY_PAUSED_TEXT
    assert model.header_tone() != "paused"


@pytest.mark.basic
def test_the_palette_shows_the_paused_sentence_then_thinking_again() -> None:
    pytest.importorskip("PyQt5.QtWidgets")
    from PyQt5.QtWidgets import QApplication

    import abstractassistant.app as app_module

    global _APP
    _APP = QApplication.instance() or QApplication([])

    palette = app_module.AssistantPalette.__new__(app_module.AssistantPalette)
    recorded: list = []
    palette._set_status = lambda text="", **kw: recorded.append(("status", text, kw.get("tone")))
    palette._set_history_status = lambda text="", **kw: recorded.append(("history", text, kw.get("badge_tone")))
    palette._history_status_showing = lambda: bool([r for r in recorded if r[0] == "history" and r[1]])
    palette._refresh_tray_feedback = lambda *a, **k: None
    palette._run_has_final_output = False

    app_module.AssistantPalette._on_worker_event(palette, {"type": "status", "status": "gateway_paused"})
    assert ("status", "AbstractGateway paused", "warn") in recorded
    assert ("history", GATEWAY_PAUSED_TEXT, "paused") in recorded
    assert palette._run_busy is True

    recorded.clear()
    app_module.AssistantPalette._on_worker_event(palette, {"type": "status", "status": "thinking"})
    assert ("history", "Thinking…", "thinking") in recorded
    assert ("status", "Thinking…", "busy") in recorded
    assert not any(GATEWAY_PAUSED_TEXT in str(r[1]) for r in recorded)


_APP = None
