"""Automations wave 2026-11-27 (shared spec v2, TRAY lane): the shared words and model cases
vendored byte for byte, the model an automation runs on edited from the sheet, one pure
`revise_changes` for the whole PATCH, a schedule kind that changes (interval <-> "every day at
8am"), the Failed group with remembered folds, failed automations turned back on, the view that
opens on the START of the newest run, and the live line of a run in progress.

Against the loopback stub gateway of `test_automations` (no real gateway; offscreen Qt)."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest

from abstractassistant.core import automations as rules
from abstractassistant.core.automations import EDIT_WORDS, ScheduleWhen
from test_automations import (  # noqa: F401  (fixtures)
    AUTOMATIONS_PATH,
    MORNING,
    NEWS,
    TRIAGE,
    _fixture,
    _settle,
    _summary_fixture,
    _tall_palette,
    palette,
    stub,
)
import test_automations

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT.parent / "abstractuic" / "ui-kit"
WORDS_ASSET = ROOT / "abstractassistant" / "assets" / "automation_edit_words.json"
CASES = Path(__file__).parent / "fixtures" / "automations" / "automation_model_cases.json"
KIT_WORDS = KIT / "src" / "automations" / "automation_edit_words.json"
KIT_CASES = KIT / "scripts" / "fixtures" / "automations" / "automation_model_cases.json"
W = EDIT_WORDS["edit"]


# ------------------------------------------------------------ S. vendoring


# The two files below are byte copies of AbstractUIC's canonical ones (ui-kit 0.9.31). The kit is
# another repository: this repository's CI has no checkout of it, so the copies are pinned by the
# kit files' sha256 (always checked), and compared byte for byte with the kit itself wherever it
# is checked out beside this repository (a developer's workspace). To take a new kit version:
# copy the kit's file and update its hash here in the same change.
KIT_WORDS_SHA256 = "a064042a151b0148bcc02159a8fcbfe14003bee50740bd1652e68fe439385993"
KIT_CASES_SHA256 = "80c2459589225b7b5bbd01fe8bc08afb1e1bd1c110bdc3ab76ccb55f340bfae9"


def _sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.basic
def test_the_edit_words_are_a_byte_copy_of_the_kits() -> None:
    assert _sha256(WORDS_ASSET) == KIT_WORDS_SHA256, "automation_edit_words.json is not the kit's file (ui-kit 0.9.31)"
    if KIT_WORDS.is_file():
        assert WORDS_ASSET.read_bytes() == KIT_WORDS.read_bytes(), "automation_edit_words.json drifted from the kit's copy"


@pytest.mark.basic
def test_the_model_cases_are_a_byte_copy_of_the_kits() -> None:
    assert _sha256(CASES) == KIT_CASES_SHA256, "automation_model_cases.json is not the kit's file (ui-kit 0.9.31)"
    if KIT_CASES.is_file():
        assert CASES.read_bytes() == KIT_CASES.read_bytes(), "automation_model_cases.json drifted from the kit's copy"


# ---------------------------------------------- the model mapping (shared cases)


def _cases() -> Dict[str, Any]:
    return json.loads(CASES.read_text(encoding="utf-8"))


@pytest.mark.basic
def test_every_read_case_of_the_shared_fixture() -> None:
    cases = _cases()["read"]
    assert len(cases) == 19
    for case in cases:
        frozen = copy.deepcopy(case["input"])
        assert rules.automation_model_from(case["input"]) == case["value"], case["input"]
        assert case["input"] == frozen, "never mutates its input"


@pytest.mark.basic
def test_every_write_case_of_the_shared_fixture() -> None:
    cases = _cases()["write"]
    assert len(cases) == 152 and any("error" in c for c in cases)
    for case in cases:
        frozen = copy.deepcopy(case["input"])
        if "error" in case:
            with pytest.raises(ValueError) as exc:
                rules.with_automation_model(case["input"], case["value"])
            assert str(exc.value) == case["error"] == W["model_half_pair"]
        else:
            assert rules.with_automation_model(case["input"], case["value"]) == case["output"], (case["input"], case["value"])
        assert case["input"] == frozen, "never mutates its input"


# ------------------------------------------------------- revise_changes, pure

DEFINITION = {
    "target": {"bundle_ref": "basic-agent@0.0.5", "flow_id": "main", "interface": "abstractassistant.agent.v1",
               "input_data": {"prompt": "AI news", "tools": ["web_search"], "_runtime": {"allowed_tools": ["web_search"], "operator_email": "me@example.org"}}},
    "policy": {"tool_approval": "auto"},
    "notify": {"channels": ["console"]},
}


def _revise(**kw):
    summary = _summary_fixture(NEWS)
    base = dict(title=summary["title"], every=None, context=summary["context_mode"], definition=copy.deepcopy(DEFINITION))
    base.update(kw)
    return rules.revise_changes(summary, **base)


@pytest.mark.basic
def test_the_model_is_sent_only_when_chosen_and_never_as_half_a_pair() -> None:
    assert _revise() == (None, [])
    assert _revise(model={"provider": "", "model": ""}) == (None, []), "the same choice is no change"
    changes, errors = _revise(model={"provider": "ollama", "model": "qwen3", "reasoning": "high"})
    assert errors == [] and changes == {"target": {"bundle_ref": "basic-agent@0.0.5", "flow_id": "main", "input_data": {
        "prompt": "AI news", "tools": ["web_search"], "provider": "ollama", "model": "qwen3",
        "_runtime": {"allowed_tools": ["web_search"], "operator_email": "me@example.org", "provider": "ollama", "model": "qwen3", "thinking": "high"}}}}
    assert _revise(model={"provider": "ollama", "model": ""}) == (None, [W["model_half_pair"]])


@pytest.mark.basic
def test_one_pure_function_builds_the_whole_patch() -> None:
    """Tools, task, model, another workflow and the Workspaces value in ONE call, in one order."""
    workspace = {"posture": "allowed_only", "default_mode": "rw", "folders": [{"path": "/data/x", "mode": "ro"}]}
    changes, errors = _revise(
        title="AI news (EU)",
        tools=["web_search", "fetch_url"],
        prompt="  EU AI news  ",
        model={"provider": "mlx", "model": "a/b"},
        workspace=workspace,
    )
    assert errors == []
    assert changes["title"] == "AI news (EU)"
    data = changes["target"]["input_data"]
    assert data["prompt"] == "EU AI news" and data["tools"] == ["web_search", "fetch_url"]
    assert data["_runtime"] == {"allowed_tools": ["web_search", "fetch_url"], "operator_email": "me@example.org", "provider": "mlx", "model": "a/b"}
    assert data["workspace"] == workspace and (data["provider"], data["model"]) == ("mlx", "a/b")
    # Another workflow keeps the portable settings only (the kit's retargetAutomationInput).
    moved, errors = _revise(prompt="EU AI news", retarget={"bundle_ref": "research", "flow_id": "main"})
    assert errors == [] and moved["target"] == {"bundle_ref": "research", "flow_id": "main", "input_data": {
        "prompt": "EU AI news", "tools": ["web_search"], "_runtime": {"allowed_tools": ["web_search"]}}}
    assert DEFINITION["target"]["input_data"]["prompt"] == "AI news", "never mutates the definition"


@pytest.mark.basic
def test_retargeting_writes_no_empty_runtime() -> None:
    from abstractassistant.ui.automations import _retarget_input

    assert rules.retarget_input({"prompt": "p", "_runtime": {"operator_email": "me@example.org"}}) == {"prompt": "p"}
    assert _retarget_input({"prompt": "p", "_runtime": {}}) == {"prompt": "p"}
    assert _retarget_input({"prompt": "p", "_runtime": {"thinking": "low"}}) == {"prompt": "p", "_runtime": {"thinking": "low"}}


@pytest.mark.basic
def test_a_change_of_schedule_kind_writes_schedule_v2_without_start_at_or_anchor() -> None:
    news = _summary_fixture(NEWS)  # schedule@1, every 24h, start_at + anchor
    changes, errors = rules.revise_changes(news, title=news["title"], every="24h", context=news["context_mode"],
                                           schedule_kind="daily", calendar=ScheduleWhen("daily", at="08:00"))
    assert errors == [] and changes == {"trigger": {"source_id": "schedule", "source_version": 2, "config": {"kind": "daily", "at": "08:00"}}}
    morning = _summary_fixture(MORNING)  # schedule@2 daily, Europe/Paris
    morning["trigger"]["config"].update({"count": 5, "start_at": "2026-09-01T00:00:00Z", "anchor": "x"})
    back, errors = rules.revise_changes(morning, title=morning["title"], every="8h", context=morning["context_mode"], schedule_kind="every")
    assert errors == [] and back["trigger"] == {"source_id": "schedule", "source_version": 2,
                                                "config": {"kind": "every", "every": "8h", "time_zone": "Europe/Paris", "count": 5}}
    _, errors = rules.revise_changes(morning, title=morning["title"], every=None, context=morning["context_mode"], schedule_kind="every")
    assert errors and "whole number" in errors[0]
    # The same kind is not a change of kind.
    assert rules.revise_changes(news, title=news["title"], every=None, context=news["context_mode"], schedule_kind="every") == (None, [])


# ------------------------------------------------------- D. failed automations


def _failed(**extra) -> Dict[str, Any]:
    return {**_summary_fixture(NEWS), "status": "failed", "section": "failed",
            "capabilities": ["revise", "resume", "archive", "discuss"], **extra}


@pytest.mark.basic
def test_a_failed_automation_can_be_edited_resumed_and_archived_when_listed() -> None:
    controls = rules.automation_controls(_failed())
    assert controls["revise"][0] and controls["resume"][0] and controls["archive"][0]
    assert controls["active"] == (True, "") and rules.active_toggle_command(_failed()) == "resume"
    assert not controls["pause"][0] and not controls["run_now"][0]
    older = rules.automation_controls(_failed(capabilities=["discuss"]))
    assert older["active"] == (False, "The automation has ended.") and not older["resume"][0]


@pytest.mark.basic
def test_the_view_of_a_failed_automation_says_why_and_turns_it_back_on(palette, stub) -> None:
    window, _ = palette
    reason = "It stopped on 7 Nov while starting run #38."
    stub.summaries = [_failed(failed_reason=reason)]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    assert view.failed_label.isVisibleTo(view)
    # Two lines: the words file's explanation (it has not restarted by itself), then the served fact as served.
    assert EDIT_WORDS["failed"]["explain"] == "This automation hit a problem and has not restarted by itself. You can restart it now."
    assert view.failed_label.text() == f"{EDIT_WORDS['failed']['explain']}\n{reason}", "the explanation, then the served sentence on its own line"
    # Without a served reason the explanation alone.
    stub.summaries = [_failed()]
    window._poll_automations()
    window._open_automation(NEWS)
    assert view.failed_label.text() == EDIT_WORDS["failed"]["explain"]
    stub.summaries = [_failed(failed_reason=reason)]
    window._poll_automations()
    window._open_automation(NEWS)
    switch = view.active_switch
    assert not switch.isChecked() and switch.is_actionable()
    switch.click()
    sent = stub.calls("POST", f"{AUTOMATIONS_PATH}/{NEWS}/commands")[-1]["body"]
    assert sent["type"] == "automation.resume"
    assert stub.summary(NEWS)["status"] == "active"


@pytest.mark.basic
def test_a_stopped_automation_has_restart_beside_its_sentence(palette, stub) -> None:
    """The kit's notice in the tray: the explanation and Restart together, `automation.resume`
    once, disabled while in flight, then "Back on. Next run: …" when the gateway has it again."""
    window, _ = palette
    F = EDIT_WORDS["failed"]
    reason = "It stopped on 7 Nov while starting run #38."
    stub.summaries = [_failed(failed_reason=reason)]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    button = view.restart_button
    assert button.isVisibleTo(view) and button.isEnabled() and button.objectName() == "autoPrimary"
    assert button.text() == F["restart"] and button.toolTip() == F["restart_hint"]
    assert view.failed_label.text() == f"{F['explain']}\n{reason}"
    real_command = window._automations.command
    held = test_automations._held_commands(window)
    button.click()
    button.click()
    assert [(a, c) for a, c, _ in held] == [(NEWS, "resume")], "one command, however often it is pressed"
    assert view.pending == "resume" and not button.isEnabled(), "disabled while the command is in flight"
    window._automations.command = real_command
    real_command(NEWS, "resume", held[0][2])
    sent = stub.calls("POST", f"{AUTOMATIONS_PATH}/{NEWS}/commands")
    assert [c["body"]["type"] for c in sent] == ["automation.resume"]
    assert view.summary.get("status") == "active" and view.pending is None
    assert not view.failed_row.isVisibleTo(view) and not button.isVisibleTo(view), "the view refreshed: it is back on"
    assert view.notice_label.text() == rules.restarted_notice(view.summary)
    assert view.notice_label.text().startswith(F["restarted"].split("{when}")[0])


@pytest.mark.basic
def test_the_sentence_and_restart_go_together_in_the_tray(palette, stub) -> None:
    window, _ = palette
    F = EDIT_WORDS["failed"]
    reason = "It stopped on 7 Nov."
    view = None
    for summary, restartable in (
        (_failed(failed_reason=reason), True),
        (_failed(), True),
        (_failed(failed_reason=reason, capabilities=["archive", "discuss"]), False),
        (_failed(failed_reason=reason, legacy=True), False),
    ):
        stub.summaries = [summary]
        window._poll_automations()
        window._open_automation(NEWS)
        view = window.automation_view
        said = F["explain"] in view.failed_label.text()
        assert said == view.restart_button.isVisibleTo(view) == restartable, (summary.get("capabilities"), summary.get("legacy"))
        if not restartable:
            assert view.failed_label.text() == reason, "without Restart the gateway's sentence alone"


@pytest.mark.basic
def test_restart_sends_nothing_for_an_automation_that_is_not_stopped(palette, stub) -> None:
    window, _ = palette
    for summary in (
        dict(_summary_fixture(NEWS), status="paused", section="paused", capabilities=["revise", "pause", "resume", "run_now", "archive", "discuss"]),
        dict(_summary_fixture(NEWS), status="archived", section="archived", capabilities=["unarchive", "resume", "discuss"]),
    ):
        stub.summaries = [summary]
        window._poll_automations()
        window._open_automation(NEWS)
        view = window.automation_view
        held = test_automations._held_commands(window)
        assert not view.restart_button.isVisibleTo(view)
        view._on_restart()
        assert held == [] and view.pending is None, summary["status"]
        assert not stub.calls("POST", f"{AUTOMATIONS_PATH}/{NEWS}/commands")


@pytest.mark.basic
def test_a_refused_restart_shows_the_gateways_reason_never_back_on(palette, stub) -> None:
    from abstractassistant.gateway.automations import AutomationApiError

    window, _ = palette
    F = EDIT_WORDS["failed"]
    stub.summaries = [_failed(failed_reason="It stopped on 7 Nov.")]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    held = test_automations._held_commands(window)
    view.restart_button.click()
    assert [(a, c) for a, c, _ in held] == [(NEWS, "resume")]
    held[0][2](False, AutomationApiError(status=409, reason_code="invalid_state", message="Automation is archived."))
    assert view.pending is None and view.restart_button.isEnabled()
    assert "archived" in view.error_label.text().lower()
    back_on = (F["back_on"], F["restarted"].split("{when}")[0])
    assert not view.notice_label.text().startswith(back_on), view.notice_label.text()
    # The gateway's state then says it is still stopped: still no "Back on".
    window._poll_automations()
    assert view.summary.get("status") == "failed" and not view.notice_label.text().startswith(back_on)
    assert view.restart_button.isVisibleTo(view)


def _flow_definition() -> Dict[str, Any]:
    return {"target": {"bundle_ref": "basic-agent@0.0.9", "flow_id": "gone", "input_data": {"prompt": "AI news"}},
            "policy": {"tool_approval": "auto"}, "notify": {"channels": ["console"]}}


@pytest.mark.basic
def test_a_flow_that_is_not_installed_needs_another_choice(palette, stub) -> None:
    window, _ = palette
    stub.summaries = [_failed(flow_missing=True)]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    view.control_buttons["revise"].click()
    view.set_edit_definition({"definition": _flow_definition()}, {})
    rows = [{"label": "Research workflow", "choice": {"bundle_id": "research", "flow_id": "main"}}]
    view.edit_workflow.set_workflows(rows, view.edit_target)
    assert view.edit_workflow.currentText() == f"basic-agent 0.0.9 {W['flow_not_installed_suffix']}"
    assert view.edit_flow_missing.isVisibleTo(view.edit_box)
    view.edit_title.setText("AI news (EU)")
    view.edit_save.click()
    assert view.error_label.text() == W["flow_not_installed"] and not stub.calls("PATCH")
    view.edit_workflow.setCurrentIndex(view.edit_workflow.findText("Research workflow"))
    assert not view.edit_flow_missing.isVisibleTo(view.edit_box)
    changes, errors = view.edit_changes()
    assert errors == [] and changes["target"]["bundle_ref"] == "research"


@pytest.mark.basic
def test_a_paused_automation_whose_flow_is_gone_says_why_and_needs_another_flow(palette, stub) -> None:
    """Spec D v3: the gateway pauses it with `paused_reason` and keeps `flow_missing`."""
    window, _ = palette
    reason = "Paused: its workflow (basic-agent@0.0.9) is no longer installed. Choose an installed one in Edit."
    stub.summaries = [dict(_summary_fixture(NEWS), status="paused", section="paused", paused_reason=reason, flow_missing=True)]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    assert view.paused_label.isVisibleTo(view) and view.paused_label.text() == reason
    assert not view.failed_label.isVisibleTo(view)
    view.control_buttons["revise"].click()
    view.set_edit_definition({"definition": _flow_definition()}, {})
    assert view.edit_workflow.currentText().endswith(W["flow_not_installed_suffix"])
    assert view.edit_changes() == (None, [W["flow_not_installed"]])
    from abstractassistant.ui.session_switcher import AutomationTabRow

    row = AutomationTabRow(stub.summaries[0])
    assert row.paused_reason_label is not None and row.paused_reason_label.text() == reason
    assert AutomationTabRow(_summary_fixture(NEWS)).paused_reason_label is None


# ---------------------------------------------------- the Model field (sheet)


class _Catalog:
    """The controller's catalog reads, recorded (they must only ever run inside `hub.run`)."""

    def __init__(self, models: Dict[str, List[str]]) -> None:
        self.models = models
        self.calls: List[str] = []

    def install(self, controller) -> None:
        controller.route_map = lambda **_kw: self._call("route_map", {"output.text": SimpleNamespace(provider="lmstudio", model="qwen/qwen3-4b")})
        controller.reasoning_levels = lambda: self._call("reasoning_levels", ["low", "medium", "high"])
        controller.provider_choices = lambda **_kw: self._call("providers", [SimpleNamespace(id=p, label=p) for p in self.models])
        controller.model_choices = lambda *, route_key, provider, base_url="": self._call(
            f"models:{provider}", [SimpleNamespace(id=m, label=m) for m in self.models.get(provider, [])])
        controller.model_capabilities = lambda model: self._call(f"card:{model}", {"reasoning_levels": ["low", "high"]})
        controller.execution_capabilities = lambda provider, model: self._call(
            f"exec:{model}", {"execution": {"speculation": {"supported": True, "supported_depths": [2, 3]}}})

    def _call(self, name: str, value: Any) -> Any:
        self.calls.append(name)
        return value


SAVED = {"target": {"bundle_ref": "basic-agent@0.0.5", "flow_id": "main", "input_data": {
    "prompt": "AI news", "provider": "ollama", "model": "qwen-old", "_runtime": {"provider": "ollama", "model": "qwen-old", "thinking": "high"}}},
    "policy": {"tool_approval": "auto"}, "notify": {"channels": ["console"]}}


def _edit(window, stub, definition=SAVED):
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    view.control_buttons["revise"].click()
    view.set_edit_definition({"definition": copy.deepcopy(definition)}, {})
    return view


def _pick(combo, data) -> None:
    index = combo.findData(data)
    assert index >= 0, (data, [combo.itemData(i) for i in range(combo.count())])
    combo.setCurrentIndex(index)
    combo.activated.emit(index)


@pytest.mark.basic
def test_a_saved_model_the_served_list_lacks_is_marked_not_listed(palette, stub) -> None:
    window, controller = palette
    catalog = _Catalog({"ollama": ["qwen3", "llama3"], "mlx": []})
    catalog.install(controller)
    view = _edit(window, stub)
    picker = view.edit_model
    assert picker.isVisibleTo(view.edit_box)
    assert picker.provider_combo.itemText(0) == f"{W['model_default']} · lmstudio / qwen/qwen3-4b", "names what the default resolves to"
    assert picker.provider_combo.currentData() == "ollama"
    assert picker.model_combo.currentText() == f"qwen-old {W['model_not_listed_suffix']}"
    assert picker.not_listed_label.isVisibleTo(view.edit_box) and picker.not_listed_label.text() == W["model_not_listed"]
    assert picker.reasoning_combo.currentData() == "high"
    # Untouched: nothing is sent (title-only edit).
    view.edit_title.setText("AI news (EU)")
    changes, errors = view.edit_changes()
    assert errors == [] and changes == {"title": "AI news (EU)"}
    # An empty served list is no evidence: no mark, no warning.
    catalog.models["ollama"] = []
    view = _edit(window, stub)
    assert view.edit_model.model_combo.currentText() == "qwen-old"
    assert not view.edit_model.not_listed_label.isVisibleTo(view.edit_box)


@pytest.mark.basic
def test_choosing_a_model_sends_it_and_half_a_pair_is_refused(palette, stub) -> None:
    window, controller = palette
    _Catalog({"ollama": ["qwen3"], "mlx": ["mlx-community/Qwen3.8-27B-MTP-4bit"]}).install(controller)
    view = _edit(window, stub)
    picker = view.edit_model
    _pick(picker.provider_combo, "mlx")
    assert picker.model_combo.currentText() == "Choose a model…" and picker.chosen
    assert "reasoning" not in picker.value(), "a new provider resets Reasoning and MTP"
    view.edit_save.click()
    assert view.error_label.text() == W["model_half_pair"] and not stub.calls("PATCH")
    view.edit_box.show()
    _pick(picker.model_combo, "mlx-community/Qwen3.8-27B-MTP-4bit")
    assert picker.speculation_combo.isEnabled(), "MTP follows the selected model's card"
    _pick(picker.speculation_combo, {"mode": "native_mtp", "num_draft_tokens": 3, "require_acceleration": True})
    view.edit_save.click()
    data = stub.calls("PATCH")[-1]["body"]["changes"]["target"]["input_data"]
    assert (data["provider"], data["model"]) == ("mlx", "mlx-community/Qwen3.8-27B-MTP-4bit")
    assert data["_runtime"] == {"provider": "mlx", "model": "mlx-community/Qwen3.8-27B-MTP-4bit",
                                "speculation": {"mode": "native_mtp", "num_draft_tokens": 3, "require_acceleration": True}}
    # Back to the gateway default: the pair is removed at both levels.
    view.control_buttons["revise"].click()
    view.set_edit_definition({"definition": copy.deepcopy(SAVED)}, {})
    _pick(view.edit_model.provider_combo, "")
    changes, errors = view.edit_changes()
    assert errors == [] and changes["target"]["input_data"] == {"prompt": "AI news"}


@pytest.mark.basic
def test_catalog_reads_run_off_the_gui_thread_and_a_stale_answer_is_dropped(palette, stub) -> None:
    window, controller = palette
    catalog = _Catalog({"ollama": ["qwen3"]})
    catalog.install(controller)
    queued: List[tuple] = []
    window._automations.run = lambda work, done: queued.append((work, done))
    view = _edit(window, stub)
    assert catalog.calls == [], "nothing read on the GUI thread: every read waits in hub.run"
    assert len(queued) >= 3
    window._close_automation_view()
    window._open_automation(TRIAGE)  # another automation is open when the answers land
    for work, done in queued:
        done(True, work())
    assert view.edit_model.provider_combo.count() == 2, "the stale answers never reached the sheet"


@pytest.mark.basic
def test_the_details_menu_has_a_model_row(palette, stub) -> None:
    window, _ = palette
    stub.definitions[NEWS] = copy.deepcopy(SAVED)
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    assert view.model_action.isVisible() or view.model_action.text()
    assert view.model_action.text() == "Model: ollama / qwen-old · Reasoning: High"
    assert view.model_action.isVisible()


# ----------------------------------------------------------- the schedule (sheet)


@pytest.mark.basic
def test_the_sheet_turns_an_interval_into_every_day_at_8am_and_back(palette, stub) -> None:
    window, _ = palette
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    view.control_buttons["revise"].click()
    kinds = [view.edit_calendar_kind.itemData(i) for i in range(view.edit_calendar_kind.count())]
    assert kinds == ["every", "daily", "weekly", "monthly"], "the create sheet's kinds, without Once"
    assert view.edit_calendar_kind.currentData() == "every" and view.edit_every.isVisibleTo(view.edit_box)
    view.edit_calendar_kind.setCurrentIndex(view.edit_calendar_kind.findData("daily"))
    assert view.edit_calendar_host.isVisibleTo(view.edit_box) and not view.edit_every.isVisibleTo(view.edit_box)
    from PyQt5.QtCore import QTime

    view.edit_calendar.time_edit.setTime(QTime(8, 0))
    view.edit_save.click()
    trigger = stub.calls("PATCH")[-1]["body"]["changes"]["trigger"]
    assert trigger == {"source_id": "schedule", "source_version": 2, "config": {"kind": "daily", "at": "08:00"}}
    # Back to an interval on a calendar rule.
    window._open_automation(MORNING)
    view.control_buttons["revise"].click()
    assert view.edit_calendar_kind.currentData() == "daily"
    view.edit_calendar_kind.setCurrentIndex(view.edit_calendar_kind.findData("every"))
    assert view.edit_every.isVisibleTo(view.edit_box) and view.edit_every.isEnabled()
    view.edit_every.setText("8h")
    view.edit_save.click()
    trigger = stub.calls("PATCH")[-1]["body"]["changes"]["trigger"]
    assert trigger == {"source_id": "schedule", "source_version": 2, "config": {"kind": "every", "every": "8h", "time_zone": "Europe/Paris"}}


@pytest.mark.basic
def test_an_event_started_automation_says_it_has_no_schedule(palette, stub) -> None:
    window, _ = palette
    stub.summaries = [dict(_summary_fixture(NEWS), trigger={"binding_id": "b", "source_id": "feed.item", "source_version": 1, "config": {"connection_id": "c"}})]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    view.control_buttons["revise"].click()
    assert view.edit_no_schedule.isVisibleTo(view.edit_box) and view.edit_no_schedule.text() == W["no_schedule"]
    assert not view.edit_kind_field.isVisibleTo(view.edit_box) and not view.edit_every.isVisibleTo(view.edit_box)


# ------------------------------------------------------------ A. the Failed group


def _switcher(summaries, **kw):
    from abstractassistant.ui.session_switcher import SessionSwitcher

    test_automations._APP = test_automations._qt()
    sw = SessionSwitcher()
    sw.set_automations(summaries, available=True, **kw)
    sw.set_tab("automations")
    return sw


@pytest.mark.basic
def test_failed_automations_fold_between_the_list_and_paused_open_by_default() -> None:
    rows = copy.deepcopy(_fixture("list.json")["items"])
    rows[1].update(status="failed")  # NEWS: an older gateway (no section)
    rows[3].update(section="failed", status="failed")  # MORNING
    rows[2].update(section="paused")  # JOURNAL
    sw = _switcher(rows)
    order = [sw.auto_layout.itemAt(i).widget() for i in range(sw.auto_layout.count()) if sw.auto_layout.itemAt(i).widget() is not None]
    toggles = [w.property("section") for w in order if w.objectName() == "switcherSection"]
    assert toggles == ["failed", "paused"]
    assert sw.failed_toggle.text() == "Failed · 2" and sw.failed_toggle.isChecked()
    assert order.index(sw.failed_toggle) < order.index(sw.paused_toggle)
    failed_rows = [r for r in sw._auto_rows if r.section_kind == "failed"]
    assert sorted(r.automation_id for r in failed_rows) == sorted([NEWS, MORNING])
    assert all(r.property("failed") == "true" and not r.spine.isHidden() for r in failed_rows), "a failed automation is marked"
    assert all(r in sw.automation_rows for r in failed_rows)
    folded: List[tuple] = []
    sw.fold_toggled.connect(lambda kind, open_: folded.append((kind, open_)))
    sw.failed_toggle.click()
    assert folded == [("failed", False)] and not any(r in sw.automation_rows for r in failed_rows), "folding Failed hides them"
    # The gateway's figure when it serves one; absent at zero.
    assert _switcher(rows, failed_count=5).failed_toggle.text() == "Failed · 5"
    assert _switcher(copy.deepcopy(_fixture("list.json")["items"])).failed_toggle is None


@pytest.mark.basic
def test_the_folds_are_remembered_across_relaunches(tmp_path) -> None:
    from abstractassistant.core.session_cache import SessionCache

    cache = SessionCache(tmp_path)
    assert cache.switcher_folds == {"failed": True, "paused": False, "archived": False}
    cache.set_switcher_fold("failed", False)
    cache.set_switcher_fold("archived", True)
    assert SessionCache(tmp_path).switcher_folds == {"failed": False, "paused": False, "archived": True}
    with pytest.raises(ValueError):
        cache.set_switcher_fold("other", True)


@pytest.mark.basic
def test_the_palette_restores_and_stores_the_folds(palette, stub) -> None:
    window, controller = palette
    stub.summaries[1]["status"] = "failed"
    stub.failed_count = 1
    controller.set_switcher_fold("failed", False)
    window._poll_automations()
    window._open_session_switcher()
    switcher = window._session_switcher
    switcher.set_tab("automations")
    assert switcher.failed_toggle is not None and not switcher.failed_toggle.isChecked()
    assert NEWS not in {r.automation_id for r in switcher.automation_rows}
    switcher.failed_toggle.click()
    assert controller.switcher_folds()["failed"] is True
    assert NEWS in {r.automation_id for r in switcher.automation_rows}
    switcher.close()


# ------------------------------------------------------ B. open on the latest run


def _news_runs(stub, count: int = 6) -> None:
    rows = [r for r in copy.deepcopy(_fixture("occurrences.json")["items"]) if not r.get("waits")]
    for r in rows:
        r.update(status="completed", failure=None, answer=(r.get("answer") or "Done.") + "\n\n" + "A long answer line.\n\n" * 12)
    stub.occurrences[NEWS] = rows[:count]
    stub.summary(NEWS)["attention"].update(unseen_count=0, items=[], waits=[], pending_waits=0)


def _settled(view, *, past_ms: int = 200) -> None:
    """The view as the person sees it: past its own re-placements (the opening and "Load older
    runs" place again at 0 and 150 ms), then until no run moves or changes height any more. A card
    settles its height over a few layout passes (its text is sized again one pass after its first
    width), and how many depends on the platform's fonts: one `_settle()` is not enough."""
    from PyQt5.QtCore import QPoint
    from PyQt5.QtTest import QTest

    QTest.qWait(past_ms)

    def geometry():
        viewport = view.scroll.viewport()
        return [(p.index, p.mapTo(viewport, QPoint(0, 0)).y(), p.height()) for p in view.pairs], view.scroll.verticalScrollBar().value()

    last = geometry()
    for _ in range(40):
        QTest.qWait(50)
        now = geometry()
        if now == last:
            return
        last = now
    raise AssertionError(f"the runs never settled: {last}")


@pytest.mark.basic
def test_opening_puts_the_start_of_the_newest_run_at_the_top_once(palette, stub) -> None:
    from PyQt5.QtCore import QPoint

    window, _ = palette
    _news_runs(stub)
    _tall_palette(window, 700)
    window._poll_automations()
    window._open_automation(NEWS)
    _settle()
    view = window.automation_view
    _settled(view)
    bar = view.scroll.verticalScrollBar()
    newest = view.pairs[-1]
    top = newest.mapTo(view.scroll.widget(), QPoint(0, 0)).y()
    assert bar.maximum() > 0 and bar.value() == max(0, top - 12), (bar.value(), top, bar.maximum())
    assert bar.value() < bar.maximum(), "the start of the run, not the bottom of its answer"
    # A refresh never scrolls.
    bar.setValue(0)
    window._reload_open_automation(refresh_summary=False)
    _settle()
    assert bar.value() == 0


@pytest.mark.basic
def test_load_older_runs_keeps_what_the_person_is_looking_at(palette, stub) -> None:
    from PyQt5.QtCore import QPoint

    window, _ = palette
    _news_runs(stub)
    _tall_palette(window, 700)
    older = stub.occurrences[NEWS][3:]
    stub.occurrences[NEWS] = stub.occurrences[NEWS][:3]
    window._poll_automations()
    window._open_automation(NEWS)
    _settle()
    view = window.automation_view
    view.next_cursor = "occ:older"
    view._rebuild_pairs()
    _settle()
    bar = view.scroll.verticalScrollBar()
    bar.setValue(bar.maximum() // 2)
    _settled(view)
    viewport = view.scroll.viewport()

    def places() -> Dict[int, int]:
        return {p.index: p.mapTo(viewport, QPoint(0, 0)).y() for p in view.pairs}

    # What the person is looking at: every run with a part in the view, the top one first (the
    # product's anchor: the first run that reaches into the view), whichever it is on this platform.
    before = places()
    heights = {p.index: p.height() for p in view.pairs}
    visible = [i for i, y in sorted(before.items(), key=lambda kv: kv[1]) if y < viewport.height() and y + heights[i] > 0]
    assert visible, before
    top = visible[0]
    first_before = min(before)
    view.append_older(older, next_cursor=None)
    _settled(view)
    after = places()
    assert min(after) < first_before, "the older runs are above"
    assert after[top] == before[top], ("the run at the top of the view stays in place", top, before, after)
    for index in visible:
        assert after[index] - after[top] == before[index] - before[top], ("every run in view keeps its place", index, before, after)


# -------------------------------------------------------- C. the live line


def _iso(seconds_ago: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)).isoformat()


@pytest.mark.basic
def test_the_live_line_words() -> None:
    from abstractassistant.ui.automations import elapsed_clock, live_line

    now = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)
    assert elapsed_clock("2026-11-27T11:57:46Z", now) == "2:14"
    assert elapsed_clock("2026-11-27T10:57:51Z", now) == "1:02:09"
    assert elapsed_clock("2026-11-27T12:00:05Z", now) == "0:00", "clamped at zero"
    tool = {"status": "running", "live": {"started_at": "2026-11-27T11:57:46Z", "state": "tool", "attempt": 1, "steps_done": 7,
                                          "tool": {"name": "web_search", "arguments": {"query": "AI news"}}}}
    assert live_line(tool, now) == "2:14 · Search the web for AI news · 7 steps so far"
    thinking = {"status": "running", "live": {"started_at": "2026-11-27T11:59:00Z", "state": "thinking", "tool": None, "attempt": 1, "steps_done": 1}}
    assert live_line(thinking, now) == f"1:00 · {EDIT_WORDS['live']['thinking']} · {EDIT_WORDS['live']['steps_one']}"
    assert live_line({"status": "backoff", "attempt": 2, "index": 4, "run_id": "r"}) == "Waiting to retry (attempt 2)"
    assert live_line({"status": "admitted", "attempt": 1, "index": 4, "run_id": None}) == EDIT_WORDS["live"]["starting"]
    assert live_line({"status": "running", "attempt": 1}) == "", "no live: the row says Running, as today"
    assert live_line({"status": "running", "live": {"state": "dancing"}}) == ""


def _running_triage(stub) -> None:
    rows = stub.occurrences[TRIAGE]
    rows[0].update(status="running", waits=[], answer="")
    att = stub.summary(TRIAGE)["attention"]
    att.update(pending_waits=0, waits=[], unseen_count=0, items=[])
    stub.live[TRIAGE] = {"started_at": _iso(134), "state": "tool", "attempt": 1, "steps_done": 7,
                         "tool": {"name": "web_search", "arguments": {"query": "AI news"}}}


@pytest.mark.basic
def test_the_running_run_shows_its_live_line_and_is_reread_every_3_seconds(palette, stub) -> None:
    window, _ = palette
    _running_triage(stub)
    _tall_palette(window, 700)
    window._poll_automations()
    window._open_automation(TRIAGE)
    _settle()
    view = window.automation_view
    pair = view.live_pair()
    assert pair is not None and pair.index == 7
    assert pair.live_label.isVisibleTo(view) and pair.live_label.full_text.endswith("Search the web for AI news · 7 steps so far")
    assert pair.live_label.full_text.startswith("2:1")
    assert all(not p.live_label.isVisibleTo(view) for p in view.pairs if p is not pair)
    height = pair.live_label.height()
    timer = window._automation_live_timer
    assert timer.isActive() and timer.interval() == 1000
    reads = lambda: len([c for c in stub.calls("GET", f"{AUTOMATIONS_PATH}/{TRIAGE}") if c["path"] == f"{AUTOMATIONS_PATH}/{TRIAGE}"])  # noqa: E731
    before = reads()
    stub.live[TRIAGE].update(state="thinking", tool=None, steps_done=8)
    window._on_automation_live_tick()
    window._on_automation_live_tick()
    assert reads() == before, "the elapsed time ticks on the client"
    window._on_automation_live_tick()
    assert reads() == before + 1, "the detail is re-read every third second"
    assert pair.live_label.full_text.endswith(f"{EDIT_WORDS['live']['thinking']} · 8 steps so far")
    assert pair.live_label.height() == height, "the line's height is reserved"
    # The run ends: the timer stops and the runs are read again.
    stub.summary(TRIAGE)["current_occurrence"] = None
    for _ in range(3):
        window._on_automation_live_tick()
    assert not timer.isActive()
    window._open_automation(TRIAGE)
    window._close_automation_view()
    assert not timer.isActive(), "closing the view stops it"


@pytest.mark.basic
def test_no_reread_while_the_view_is_hidden(palette, stub) -> None:
    window, _ = palette
    _running_triage(stub)
    window._poll_automations()
    window._open_automation(TRIAGE)
    window.hide()
    before = len(stub.calls("GET", f"{AUTOMATIONS_PATH}/{TRIAGE}"))
    for _ in range(6):
        window._on_automation_live_tick()
    assert len(stub.calls("GET", f"{AUTOMATIONS_PATH}/{TRIAGE}")) == before


# ------------------------------------------------------- gate 2 (adversary) fixes


@pytest.mark.basic
def test_m1_a_new_workflow_keeps_the_workspaces_value(palette, stub) -> None:
    window, _ = palette
    workspace = {"posture": "allowed_only", "default_mode": "rw", "folders": [{"path": "/data/x", "mode": "ro"}]}
    definition = copy.deepcopy(SAVED)
    definition["target"]["input_data"]["workspace"] = workspace
    view = _edit(window, stub, definition)
    rows = [{"label": "Research workflow", "choice": {"bundle_id": "research", "flow_id": "main"}}]
    view.edit_workflow.set_workflows(rows, view.edit_target)
    view.edit_workflow.setCurrentIndex(view.edit_workflow.findText("Research workflow"))
    changes, errors = view.edit_changes()
    assert errors == [] and changes["target"]["bundle_ref"] == "research"
    assert changes["target"]["input_data"]["workspace"] == workspace, "only the workflow changed: the workspace stays"


@pytest.mark.basic
def test_m2_an_interval_typed_then_abandoned_is_never_written_on_a_calendar_rule(palette, stub) -> None:
    window, _ = palette
    window._poll_automations()
    window._open_automation(MORNING)
    view = window.automation_view
    view.control_buttons["revise"].click()
    view.edit_calendar_kind.setCurrentIndex(view.edit_calendar_kind.findData("every"))
    view.edit_every.setText("8h")
    view.edit_calendar_kind.setCurrentIndex(view.edit_calendar_kind.findData("daily"))
    view.edit_title.setText("Morning briefing (EU)")
    view.edit_save.click()
    assert stub.calls("PATCH")[-1]["body"]["changes"] == {"title": "Morning briefing (EU)"}


@pytest.mark.basic
def test_m3_the_live_timer_stops_when_the_palette_hides_and_restarts_on_show(palette, stub) -> None:
    window, _ = palette
    _running_triage(stub)
    _tall_palette(window, 700)
    window._poll_automations()
    window._open_automation(TRIAGE)
    _settle()
    timer = window._automation_live_timer
    assert timer.isActive()
    window.hide()
    _settle()
    assert not timer.isActive(), "hidden: stopped"
    window.show()
    _settle()
    assert timer.isActive(), "shown: the detail read starts it again"


@pytest.mark.basic
def test_m4_an_emptied_task_or_title_is_a_form_error() -> None:
    assert _revise(prompt="   ") == (None, [W["task_required"]])
    assert _revise(title="  ") == (None, [W["title_required"]])


@pytest.mark.basic
def test_l1_the_turn_back_on_sentence_only_when_resume_is_listed(palette, stub) -> None:
    window, _ = palette
    reason = "It stopped because its host failed."
    stub.summaries = [_failed(failed_reason=reason, capabilities=["archive", "discuss"])]
    window._poll_automations()
    window._open_automation(NEWS)
    view = window.automation_view
    # Not restartable: the served reason alone (no explanation promising a restart nobody can do).
    assert view.failed_label.text() == reason and not view.active_switch.is_actionable()
    stub.summaries = [_failed(capabilities=["archive", "discuss"])]
    window._poll_automations()
    assert not view.failed_label.isVisibleTo(view)


@pytest.mark.basic
def test_l2_the_picker_shares_the_settings_words(palette, stub) -> None:
    from abstractassistant.ui.settings import route_editor

    window, controller = palette
    _Catalog({"ollama": ["qwen3"]}).install(controller)
    picker = _edit(window, stub).edit_model
    assert picker.reasoning_combo.accessibleName() == route_editor.REASONING_LABEL
    assert picker.speculation_combo.accessibleName() == route_editor.MTP_DEPTH_LABEL
    assert picker.heading.text() == W["sections"]["model"]["title"] and picker.hint.text() == W["sections"]["model"]["hint"]
    labels = [w.text() for w in picker.findChildren(test_automations.QLabel)]
    assert W["fields"]["reasoning_and_speed"] not in labels, "no label over the two labels"


@pytest.mark.basic
def test_l3_a_catalog_answer_waits_for_an_open_popup(palette, stub) -> None:
    window, controller = palette
    _Catalog({"ollama": ["qwen3"], "mlx": ["m1"]}).install(controller)
    queued: List[tuple] = []
    window.automation_view.edit_model.runner = lambda work, done: queued.append((work, done))
    picker = _edit(window, stub).edit_model
    picker.provider_combo.popup_open = True
    for work, done in queued:
        done(True, work())
    assert picker.provider_combo.count() == 2, "not rebuilt under the pointer (default + the saved provider)"
    picker.provider_combo.hidePopup()
    _settle()
    assert [picker.provider_combo.itemData(i) for i in range(picker.provider_combo.count())] == ["", "ollama", "mlx"]


@pytest.mark.basic
def test_fold_rows_carry_the_disclosure_state() -> None:
    rows = copy.deepcopy(_fixture("list.json")["items"])
    rows[1].update(status="failed")
    rows[2].update(section="paused")
    sw = _switcher(rows)
    assert sw.failed_toggle.property("open") == "true" and sw.paused_toggle.property("open") == "false"
    first = sw.failed_toggle.icon().cacheKey()
    sw.failed_toggle.click()
    assert sw.failed_toggle.property("open") == "false" and sw.failed_toggle.icon().cacheKey() != first


@pytest.mark.basic
def test_kill_1_no_detail_reads_pile_up(palette, stub) -> None:
    window, _ = palette
    _running_triage(stub)
    _tall_palette(window, 700)
    window._poll_automations()
    window._open_automation(TRIAGE)
    _settle()
    asked: List[str] = []
    window._automations.detail = lambda aid, done: asked.append(aid)  # never answers: one read in flight
    for _ in range(9):
        window._on_automation_live_tick()
    assert asked == [TRIAGE], "a read still in flight is never asked again"


@pytest.mark.basic
def test_kill_2_a_model_cleared_by_its_card_is_not_sent_unless_chosen(palette, stub) -> None:
    window, controller = palette
    catalog = _Catalog({"ollama": ["qwen-old"]})
    catalog.install(controller)
    controller.model_capabilities = lambda model: {"reasoning_levels": ["low"]}  # "high" is ruled out
    view = _edit(window, stub)
    assert "reasoning" not in view.edit_model.value() and not view.edit_model.chosen
    view.edit_title.setText("AI news (EU)")
    assert view.edit_changes() == ({"title": "AI news (EU)"}, [])


@pytest.mark.basic
def test_kill_3_a_late_catalog_answer_never_overwrites_a_newer_one(palette, stub) -> None:
    """Every answer is read when it is asked (so a late one carries OLD data) and delivered out of
    order: the picker's own load / models / card epochs keep only the newest."""
    window, controller = palette
    catalog = _Catalog({"ollama": ["qwen3"]})
    catalog.install(controller)
    default = {"pair": ("lmstudio", "old-default")}
    controller.route_map = lambda **_kw: {"output.text": SimpleNamespace(provider=default["pair"][0], model=default["pair"][1])}
    controller.model_capabilities = lambda model: {"reasoning_levels": ["low"] if model == "m1" else ["high"]}
    controller.provider_choices = lambda **_kw: [SimpleNamespace(id=p, label=p.upper()) for p in catalog.models]
    queued: List[tuple] = []
    window.automation_view.edit_model.runner = lambda work, done: queued.append((work(), done))
    picker = _edit(window, stub).edit_model
    first_load, queued[:] = list(queued), []
    catalog.models = {"ollama": ["qwen3"], "mlx": ["m1", "m2"]}
    default["pair"] = ("lmstudio", "new-default")
    picker.load(rules.automation_model_from(SAVED["target"]["input_data"]))  # supersedes the first load
    for answer, done in list(queued):
        done(True, answer)
    queued.clear()
    _pick(picker.provider_combo, "mlx")
    stale_models_and_caps = list(queued)  # mlx's models + the card asked for "no model yet"
    queued.clear()
    for answer, done in stale_models_and_caps:
        done(True, answer)
    _pick(picker.model_combo, "m1")
    newest = list(queued)
    queued.clear()
    for answer, done in newest:
        done(True, answer)
    _pick(picker.provider_combo, "ollama")
    ollama, queued[:] = list(queued), []
    _pick(picker.provider_combo, "mlx")
    mlx_again, queued[:] = list(queued), []
    for answer, done in mlx_again + newest:
        done(True, answer)
    for answer, done in ollama + first_load:  # the superseded answers arrive last of all
        done(True, answer)
    _pick(picker.model_combo, "m1")
    for answer, done in list(queued):
        done(True, answer)
    queued.clear()
    for answer, done in ollama + first_load:
        done(True, answer)
    providers = [picker.provider_combo.itemData(i) for i in range(picker.provider_combo.count())]
    assert providers == ["", "ollama", "mlx"], "the first load's provider list never comes back"
    assert picker.provider_combo.itemText(2) == "MLX", "the served label, not a stale list's kept id"
    assert picker.default_label().endswith("lmstudio / new-default"), "nor its gateway default"
    assert [picker.model_combo.itemData(i) for i in range(picker.model_combo.count())] == ["", "m1", "m2"]
    assert picker.value() == {"provider": "mlx", "model": "m1"}
    levels = [picker.reasoning_combo.itemData(i) for i in range(picker.reasoning_combo.count())
              if picker.reasoning_combo.model().item(i).isEnabled()]
    assert levels == ["", "low"], "the card of m1, not of a model left before"


@pytest.mark.basic
def test_kill_4_the_person_who_scrolled_keeps_their_place(palette, stub) -> None:
    window, _ = palette
    _news_runs(stub)
    _tall_palette(window, 700)
    window._poll_automations()
    window._open_automation(NEWS)
    _settle()
    bar = window.automation_view.scroll.verticalScrollBar()
    bar.setValue(5)  # the person scrolls while the opening settles
    bar.rangeChanged.emit(0, bar.maximum())
    assert bar.value() == 5
