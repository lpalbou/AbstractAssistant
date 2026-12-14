"""Automations v1 in the palette (Qt): the switcher rows, the automation view,
the "Schedule this conversation…" sheet, and the hub that talks to the gateway.

The Assistant executes nothing itself: an automation is a runtime root owned by
the gateway, and this module is a view, a creator and a responder over
contract F (`gateway/automations.py`). The widgets own no data — they render
summaries / occurrence rows and emit what the user chose; `AutomationsHub` does
every network call OFF the GUI thread and hands results back through a queued
signal. The rules (labels, enabled controls, chat pairs, create body,
notifications) are the Qt-free `core/automations.py`.
"""

from __future__ import annotations

import html
import copy
import json
import threading
import uuid
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from PyQt5.QtCore import QEvent, QObject, QPoint, QSize, Qt, QTime, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QGridLayout,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from ..core.automations import (
    TOOL_APPROVAL_ASK_HINT,
    TOOL_APPROVAL_CONSENT,
    AUTOMATION_CONTROLS,
    DEFAULT_GROWING_MAX_TOKENS,
    GROWING_CONTEXT_HELP,
    CONTROL_COMMANDS,
    EMAIL_DEFAULT_MAX_BATCH,
    EMAIL_MAX_BATCH,
    EMAIL_TEXT,
    EmailTriggerForm,
    control_hint,
    email_usable,
    is_email_trigger,
    current_run,
    PENDING_TEXT,
    command_confirmed,
    SCHEDULE_PRESETS,
    NotificationLedger,
    ScheduleWhen,
    api_error_text,
    attention_ack_cursor,
    attention_total,
    active_short_reason,
    active_toggle_command,
    automation_controls,
    build_create_request,
    group_by_automation,
    new_attention_notices,
    occurrence_views,
    parse_duration,
    revise_changes,
    trigger_summary,
    set_trigger_names,
    CALENDAR_DAYS,
    CALENDAR_KINDS,
    SCHEDULE_TEXT,
    calendar_config,
    calendar_when_from,
    is_schedule_v2,
    is_served_preview_kind,
    shows_account_zone,
    schedule_trigger,
    time_zone_line,
    attention_lines,
    context_mode_text,
    continued_line,
    next_run_chip,
    restarted_notice,
    occurrence_system_line,
    schedule_chip,
    split_trigger_envelope,
    status_chip,
    workflow_text,
    TOOL_MODES,
    automation_tool_modes,
    target_tool_names,
    tool_approval_line,
    tool_mode_changes,
    EDIT_WORDS,
    SCHEDULE_VERSION,
    UNCHANGED,
    is_event_trigger,
    automation_model_from,
    retarget_input,
    schedule_kind_of,
    with_target_tools,
)
from ..core.tool_call_words import describe_tool_call
from ..gateway.automations import AutomationApiError, AutomationsClient
from ..gateway.client import WAIT_KINDS
from ..icons import symbol_icon
from ..theme import THEME
from .automation_workspaces import RunWorkspaces, automation_workspace, payload as workspace_payload, with_workspace, workspaces_line
from .scroll_jump import install_jump_buttons, thread_width
from .switch import AfSwitch
from .styles import alpha, dialog_stylesheet, refresh_style


def _target_tools(target: Mapping[str, Any]) -> Optional[List[str]]:
    return target_tool_names(target)


_with_target_tools = with_target_tools


class AutomationToolsButton(QPushButton):
    """Reuse Settings' searchable grouped tool selector with automation-local state."""

    #: The per-tool modes the dialog saved (off / ask / auto), in the editor's modes mode.
    modes_chosen = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__("Tools: workflow defaults", parent)
        self.selection: Optional[List[str]] = None
        self.inventory: Dict[str, Any] = {}
        # Set by the automation editor: the dialog edits Off / Ask / Auto per tool (the kit's
        # vocabulary) instead of the plain allow-list.
        self.modes: Optional[Dict[str, str]] = None
        self.setEnabled(False)
        self.clicked.connect(self._open)

    def configure(self, inventory: Mapping[str, Any], selection: Optional[List[str]]) -> None:
        self.inventory = copy.deepcopy(dict(inventory))
        self.selection = list(selection) if selection is not None else None
        self.setEnabled(bool(self.inventory.get("items")) or self.selection is not None)
        self._label()
        if not self.inventory.get("items"):
            self.setText("Tools unavailable — reopen to retry" if self.selection is None else f"Tools: {len(self.selection)} selected — catalog unavailable")
            reason = str(self.inventory.get("note") or self.inventory.get("error") or "The gateway did not return a tool list.")
            self.setToolTip(reason + " Close and reopen this form to retry. Existing selections are preserved.")
        else:
            self.setToolTip("Choose the tools available to this automation")

    def _label(self) -> None:
        if self.modes is not None:
            self.setText("Add or remove tools…")
            return
        self.setText("Tools: workflow defaults" if self.selection is None else f"Tools: {len(self.selection)} selected")

    def _open(self) -> None:
        from types import SimpleNamespace
        from .settings.pages import ToolsPage

        inventory = copy.deepcopy(self.inventory)
        items = inventory.get("items") or []
        if self.modes is not None:
            self._open_modes(inventory, items)
            return
        if self.selection is not None:
            known = {item.get("name") for item in items}
            items.extend({"name": name, "available": False, "description": "Not currently reported by the gateway"} for name in self.selection if name not in known)
            for item in items:
                item["selected_mode"] = "ask" if item.get("name") in self.selection else "disabled"
        else:
            for item in items:
                if item.get("available") is False:
                    item["selected_mode"] = "disabled"
        dialog = QDialog(self)
        dialog.setWindowTitle("Automation tools")
        dialog.setStyleSheet(dialog_stylesheet())
        dialog.resize(640, 560)
        layout = QVBoxLayout(dialog)
        page = ToolsPage(SimpleNamespace(tool_inventory=lambda: inventory), dialog, selection_only=True)
        layout.addWidget(page)
        page.refresh()

        def selected(names):
            self.selection = list(names) if names is not None else None
            self._label()
            dialog.accept()

        page.selection_saved.connect(selected)
        page.reset_button.clicked.disconnect()
        page.reset_button.setText("Use workflow defaults")
        page.reset_button.setToolTip("Remove the automation's explicit tool selection")
        page.reset_button.clicked.connect(lambda: selected(None))
        page.reset_button.setEnabled(True)
        page.reset_button.show()
        self._dialog = dialog
        dialog.show()

    def _open_modes(self, inventory: Dict[str, Any], items: List[Dict[str, Any]]) -> None:
        """Every tool the gateway offers, each Off / Ask / Auto for THIS automation (Settings'
        grouped, searchable rows; nothing is stored until the editor's Save)."""
        from types import SimpleNamespace
        from .settings.pages import ToolsPage, tool_mode_to_wire, tool_mode_from_wire

        modes = dict(self.modes or {})
        known = {item.get("name") for item in items}
        items.extend({"name": name, "available": False, "description": "Not currently reported by the gateway"}
                     for name in modes if name not in known)
        for item in items:
            item["selected_mode"] = tool_mode_to_wire(modes.get(str(item.get("name") or ""), "off"))
        dialog = QDialog(self)
        dialog.setWindowTitle("Automation tools")
        dialog.setStyleSheet(dialog_stylesheet())
        dialog.resize(640, 560)
        layout = QVBoxLayout(dialog)
        page = ToolsPage(SimpleNamespace(tool_inventory=lambda: inventory), dialog, modes_only=True)
        layout.addWidget(page)
        page.refresh()

        def saved(wire_modes: Mapping[str, str]) -> None:
            self.modes = {name: tool_mode_from_wire(wire) for name, wire in wire_modes.items()}
            self.selection = sorted(name for name, mode in self.modes.items() if mode != "off")
            self._label()
            dialog.accept()
            self.modes_chosen.emit(dict(self.modes))

        page.modes_saved.connect(saved)
        self._dialog = dialog
        dialog.show()


#: The tool-mode segments of the automation editor: the kit's words as tooltips, an icon each.
TOOL_MODE_ICONS = {"off": "circle-x", "ask": "hand", "auto": "zap"}
TOOL_MODE_TIPS = {"off": "Off: not offered to the run", "ask": "Ask: the run waits for your approval", "auto": "Auto: runs without asking"}


def tool_mode_control(mode: str, *, name: str, parent: Optional[QWidget] = None) -> "SegmentedControl":
    """One tool's Off / Ask / Auto, as icons with the kit's words in their tooltips."""
    from .settings.common import SegmentedControl

    control = SegmentedControl([(m, "") for m in TOOL_MODES], parent)
    control.set_icons({m: symbol_icon(TOOL_MODE_ICONS[m], color=THEME.text_secondary, size=14) for m in TOOL_MODES})
    control.set_tooltips(TOOL_MODE_TIPS)
    control.set_value(mode)
    control.setAccessibleName(f"Mode for {name}")
    control.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    return control


class AutomationEditSheet(QDialog):
    """The automation editor (operator QA 2026-10-29: the inline form overlapped the
    conversation and was unreadable). A sheet over the palette: one section per question,
    each with its icon (What, When, How, Tools, Delivery), the sections scroll, and
    Cancel / Save stay visible below them. The fields are the view's own (``edit_*``)."""

    SECTIONS = (
        ("what", "square-pen", "What"),
        ("when", "clock", "When"),
        ("how", "sliders-horizontal", "How"),
        ("tools", "wrench", "Tools"),
        ("delivery", "mail", "Delivery"),
    )

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("autoEditSheet")
        self.setWindowTitle("Edit automation")
        self.setWindowModality(Qt.WindowModal)
        from .settings.dialog import segmented_qss

        self.setStyleSheet(dialog_stylesheet() + automation_row_qss() + segmented_qss())
        self.resize(520, 680)
        self.setMinimumSize(420, 420)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 14)
        outer.setSpacing(10)
        self.heading = _text_label("Edit automation", "dialogTitle", parent=self)
        outer.addWidget(self.heading)
        self.scroll = QScrollArea(self)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        host = QWidget()
        self.body = QVBoxLayout(host)
        self.body.setContentsMargins(0, 0, 6, 0)
        self.body.setSpacing(16)
        self.body.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(host)
        outer.addWidget(self.scroll, 1)
        self.sections: Dict[str, QVBoxLayout] = {}
        for key, icon, title in self.SECTIONS:
            frame = QFrame(host)
            frame.setObjectName("autoEditSection")
            frame.setProperty("section", key)
            column = QVBoxLayout(frame)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(6)
            head = QHBoxLayout()
            head.setSpacing(8)
            glyph = QLabel(frame)
            glyph.setPixmap(symbol_icon(icon, color=THEME.accent_text, size=16).pixmap(16, 16))
            head.addWidget(glyph, 0, Qt.AlignVCenter)
            head.addWidget(_text_label(title, "autoViewTitle", parent=frame), 1)
            column.addLayout(head)
            self.body.addWidget(frame)
            self.sections[key] = column
        self.footer = QHBoxLayout()
        self.footer.addStretch(1)
        outer.addLayout(self.footer)

    def section(self, key: str) -> QVBoxLayout:
        return self.sections[key]

    def field(self, key: str, label: str, widget: QWidget) -> QWidget:
        """A field in a section, its label above it (the kit's form); returns the field's box
        (hide it to hide both)."""
        box = QWidget(self)
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        if label:
            column.addWidget(_text_label(label, "autoViewMeta", parent=box))
        widget.setParent(box)
        column.addWidget(widget)
        self.sections[key].addWidget(box)
        return box


AUTOMATION_GATEWAY_DEFAULT_TARGET: Dict[str, str] = {"flow_id": "@default", "interface": "abstractassistant.agent.v1"}


class AutomationWorkflowCombo(QComboBox):
    """The automation's workflow (DESIGN R10.4, the kit's AutomationWorkflowPicker):
    "Gateway default" FIRST, then the gateway's executable workflows
    (``GET /bundles?executable_for=abstractassistant.agent.v1`` as
    ``controller.workflow_menu()`` lists them). The target the form opened with
    is selected; a concrete target the catalog no longer lists stays as its own
    row so opening the form never changes it. ``retargeted()`` = the user chose
    another workflow (the host then resolves that workflow's inputs)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._initial: Dict[str, Any] = {}
        # The gateway says the pinned flow is not installed (`flow_missing`, spec D): the row the
        # form opened with reads "(not installed)" and Save needs another choice.
        self.missing = False

    def set_workflows(self, rows: Sequence[Mapping[str, Any]], target: Mapping[str, Any]) -> None:
        self.blockSignals(True)
        self.clear()
        current = {key: target[key] for key in ("bundle_ref", "flow_id", "interface") if key in target}
        self._initial = dict(current)
        self.addItem("Gateway default", dict(AUTOMATION_GATEWAY_DEFAULT_TARGET))
        for row in rows:
            choice = row.get("choice")
            if not isinstance(choice, dict):
                continue  # the menu's own gateway-default row: already first
            value = {"bundle_ref": choice["bundle_id"], "flow_id": choice["flow_id"]}
            self.addItem(str(row.get("label") or value["flow_id"]), value)
        selected = 0
        if current and current.get("flow_id") != "@default":
            selected = next((i for i in range(self.count()) if self._same(self.itemData(i), current)), -1)
            if selected < 0:
                self.addItem(workflow_label(current), current)
                selected = self.count() - 1
        if self.missing:
            self.setItemText(selected, f"{self.itemText(selected)} {EDIT_WORDS['edit']['flow_not_installed_suffix']}")
        self.setCurrentIndex(selected)
        self.setEnabled(bool(rows) or self.count() > 1)
        self.setAccessibleName("Automation workflow")
        self.blockSignals(False)

    @staticmethod
    def _same(value: Any, current: Mapping[str, Any]) -> bool:
        if not isinstance(value, Mapping):
            return False
        if value.get("flow_id") != current.get("flow_id"):
            return False
        ref, cur = str(value.get("bundle_ref") or ""), str(current.get("bundle_ref") or "")
        # A catalog row names the bundle (latest version); a definition pins bundle@version.
        return ref == cur or cur.rpartition("@")[0] == ref or ref.rpartition("@")[0] == cur

    def retargeted(self) -> bool:
        data = self.currentData()
        if not isinstance(data, Mapping) or not self._initial or not self.isEnabled():
            return False  # no target known yet, or nothing to choose from
        if data.get("flow_id") == "@default":
            return self._initial.get("flow_id") != "@default"
        return not self._same(data, self._initial)


def workflow_label(target: Mapping[str, Any]) -> str:
    """A target the catalog did not list, by its readable name: "basic-agent 0.0.5" (the
    bundle and its version; the flow id is a digest, never shown: ADR 0043)."""
    ref = str(target.get("bundle_ref") or "").strip()
    if not ref:
        return str(target.get("interface") or "Workflow")
    bundle, sep, version = ref.rpartition("@")
    return f"{bundle} {version}" if sep and bundle else ref


#: The kit's ``retargetAutomationInput`` (`core/automations.retarget_input`; no empty ``_runtime``).
_retarget_input = retarget_input


# (work, done(ok, value)) — a blocking catalog read run OFF the GUI thread by the host (`AutomationsHub.run`
# behind the open-automation guard).
CatalogRunner = Callable[[Callable[[], Any], Callable[[bool, Any], None]], None]


def _speculation_words(value: Any) -> str:
    from ..speculation import SPECULATION_OFF, normalize_speculation
    from .settings.route_editor import MTP_DEPTH_LABEL

    try:
        spec = normalize_speculation(value)
    except ValueError:
        return ""
    if spec is False:
        return f"{MTP_DEPTH_LABEL}: {SPECULATION_OFF}"
    return f"{MTP_DEPTH_LABEL}: {spec['num_draft_tokens']}" if isinstance(spec, dict) else ""


def automation_model_words(value: Mapping[str, Any]) -> str:
    """The Model row of an automation's details (the kit's ``automationModelWords``, in the Settings
    picker's words): "lmstudio / qwen3 · Reasoning: High · MTP depth: 3", or the words file's
    default label when nothing is chosen."""
    from .settings.route_editor import REASONING_LABEL, _REASONING_LABELS

    provider, model = str(value.get("provider") or ""), str(value.get("model") or "")
    parts = [f"{provider} / {model}" if provider and model else str(EDIT_WORDS["edit"]["model_default"])]
    reasoning = str(value.get("reasoning") or "")
    if reasoning:
        parts.append(f"{REASONING_LABEL}: {_REASONING_LABELS.get(reasoning, reasoning)}")
    spec = _speculation_words(value.get("speculation")) if "speculation" in value else ""
    if spec:
        parts.append(spec)
    return " · ".join(parts)


class _CatalogPickerCombo(QComboBox):
    """A list of the Model field that knows when its popup is open: a catalog answer never
    rebuilds the list under the person's pointer (it is applied once the popup closes)."""

    popup_closed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("autoInput")
        self.popup_open = False

    def showPopup(self) -> None:  # noqa: N802 - Qt override
        self.popup_open = True
        super().showPopup()

    def hidePopup(self) -> None:  # noqa: N802 - Qt override
        super().hidePopup()
        self.popup_open = False
        self.popup_closed.emit()


class AutomationModelPicker(QWidget):
    """The model an automation runs on, in the Edit sheet (spec: "fully editable"): Provider, Model,
    then Reasoning and MTP depth that follow the SELECTED model, the same lists, labels and option
    filters as Settings' picker (`model_options.py`, `speculation.py`) — but value-based: nothing is
    saved until the sheet's Save, and every catalog read goes through ``runner`` (off the GUI thread).

    The first choice is the words file's ``model_default`` naming what the gateway default resolves
    to. A saved model the provider's NON-EMPTY served list lacks reads "(not listed)" with the words
    file's warning (never when the list is empty or could not be read). ``chosen`` turns True only
    when the person picks something: until then the sheet sends no model."""

    changed = pyqtSignal()
    ROUTE_KEY = "output.text"

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        from .settings.route_editor import MTP_DEPTH_LABEL, REASONING_LABEL, RouteOverrideEditor

        self._placeholder_model = RouteOverrideEditor._PLACEHOLDER_MODEL
        words = EDIT_WORDS["edit"]
        self._words = words
        self.source: Any = None  # the controller: provider_choices / model_choices / model_capabilities / …
        self.runner: Optional[CatalogRunner] = None
        self.chosen = False
        self._saved: Dict[str, Any] = {"provider": "", "model": ""}
        self._value: Dict[str, Any] = dict(self._saved)
        self._gateway_default: Tuple[str, str] = ("", "")
        self._levels: List[str] = []
        self._card: Optional[Dict[str, Any]] = None
        self._execution: Any = {}
        self._caps_loading = False
        self._models: List[Tuple[str, str]] = []
        self._models_ok = False
        self._models_for = ""
        self._load_epoch = 0
        self._models_epoch = 0
        self._caps_epoch = 0
        self.not_listed = False
        # Renders held back while a list's popup is open (applied when it closes).
        self._deferred: Set[str] = set()

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 6, 0, 0)
        column.setSpacing(6)
        # The block's own small heading and its hint, as the sheet's other sections say theirs.
        heading = QVBoxLayout()
        heading.setContentsMargins(0, 0, 0, 0)
        heading.setSpacing(1)
        self.heading = _text_label(str(words["sections"]["model"]["title"]), "autoSubHeading", parent=self)
        heading.addWidget(self.heading)
        self.hint = _text_label(str(words["sections"]["model"]["hint"]), "autoViewMeta", parent=self)
        heading.addWidget(self.hint)
        column.addLayout(heading)

        def field(label: str, widget: QWidget) -> QWidget:
            box = QWidget(self)
            col = QVBoxLayout(box)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(4)
            col.addWidget(_text_label(label, "autoViewMeta", parent=box))
            widget.setParent(box)
            col.addWidget(widget)
            column.addWidget(box)
            return box

        self.provider_combo = _CatalogPickerCombo(self)
        self.provider_combo.setAccessibleName(str(words["fields"]["provider"]))
        self.provider_combo.activated.connect(self._on_provider)
        field(str(words["fields"]["provider"]), self.provider_combo)
        self.model_combo = _CatalogPickerCombo(self)
        self.model_combo.setAccessibleName(str(words["fields"]["model"]))
        self.model_combo.activated.connect(self._on_model)
        self.model_field = field(str(words["fields"]["model"]), self.model_combo)
        self.not_listed_label = _text_label(str(words["model_not_listed"]), "autoViewError", parent=self)
        self.not_listed_label.hide()
        column.addWidget(self.not_listed_label)
        options = QWidget(self)
        row = QHBoxLayout(options)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.reasoning_combo = _CatalogPickerCombo(options)
        self.reasoning_combo.setAccessibleName(REASONING_LABEL)
        self.reasoning_combo.setToolTip(REASONING_LABEL)
        self.reasoning_combo.activated.connect(self._on_reasoning)
        self.speculation_combo = _CatalogPickerCombo(options)
        self.speculation_combo.setAccessibleName(MTP_DEPTH_LABEL)
        self.speculation_combo.activated.connect(self._on_speculation)
        self._mtp_label = MTP_DEPTH_LABEL
        for label, combo in ((REASONING_LABEL, self.reasoning_combo), (MTP_DEPTH_LABEL, self.speculation_combo)):
            part = QWidget(options)
            pc = QVBoxLayout(part)
            pc.setContentsMargins(0, 0, 0, 0)
            pc.setSpacing(4)
            pc.addWidget(_text_label(label, "autoViewMeta", parent=part))
            combo.setParent(part)
            pc.addWidget(combo)
            row.addWidget(part, 1)
        # Reasoning and MTP depth side by side, each under its own label (no group label above them).
        options.setAccessibleName(str(words["fields"]["reasoning_and_speed"]))
        column.addWidget(options)
        for combo, render in ((self.provider_combo, "providers"), (self.model_combo, "models"),
                              (self.reasoning_combo, "options"), (self.speculation_combo, "options")):
            combo.popup_closed.connect(lambda r=render: QTimer.singleShot(0, lambda: self._flush_deferred(r)))
        for combo in (self.provider_combo, self.model_combo, self.reasoning_combo, self.speculation_combo):
            # A long model name or the named default never widens the sheet past its minimum
            # width: the list shrinks and elides; the popup still shows the whole name.
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(8)
        self._render_all()

    # ------------------------------------------------------------ state

    def value(self) -> Dict[str, Any]:
        """The choice as `automation_model_from` reads it (``provider``/``model`` "" = the default)."""
        return copy.deepcopy(self._value)

    def default_label(self) -> str:
        provider, model = self._gateway_default
        base = str(self._words["model_default"])
        return f"{base} · {provider} / {model}" if provider and model else base

    def load(self, value: Mapping[str, Any]) -> None:
        """Show ``value`` (the definition's model) and read the catalogs for it."""
        if self.source is None or self.runner is None:
            raise RuntimeError("AutomationModelPicker has no catalog source: the host must set `source` and `runner`.")
        self._load_epoch += 1
        self._saved = copy.deepcopy(dict(value))
        self._value = copy.deepcopy(dict(value))
        self.chosen = False
        self._models, self._models_ok, self._models_for = [], False, ""
        self._card, self._execution = None, {}
        self._render_all()
        epoch = self._load_epoch
        source = self.source

        def defaults() -> Tuple[Tuple[str, str], List[str]]:
            row = (source.route_map() or {}).get(self.ROUTE_KEY)
            pair = (str(getattr(row, "provider", "") or ""), str(getattr(row, "model", "") or "")) if row is not None else ("", "")
            return pair, [str(v) for v in (source.reasoning_levels() or [])]

        self._run(defaults, lambda ok, v: self._defaults_read(epoch, ok, v))
        self._run(lambda: list(source.provider_choices(route_key=self.ROUTE_KEY) or []),
                  lambda ok, v: self._providers_read(epoch, ok, v))
        if self._value.get("provider"):
            self._fetch_models(str(self._value["provider"]))
        self._fetch_caps()

    def _model_error(self, which: str, error: Any) -> str:
        """The words file's sentence for a catalog that could not be read, with the reason."""
        return str(self._words["model_errors"][which]).replace("{reason}", AutomationsHub.error_text(error))

    def _run(self, work: Callable[[], Any], done: Callable[[bool, Any], None]) -> None:
        if self.runner is None:
            raise RuntimeError("AutomationModelPicker has no runner: catalog reads never run on the GUI thread.")
        self.runner(work, done)

    # ---------------------------------------------------------- catalogs

    def _defaults_read(self, epoch: int, ok: bool, value: Any) -> None:
        if epoch != self._load_epoch:
            return
        if ok:
            self._gateway_default, self._levels = value
        else:
            self._gateway_default, self._levels = ("", ""), []
            self.provider_combo.setToolTip(self._model_error("default", value))
        self._render_all()
        if not self._value.get("provider"):
            self._fetch_caps()  # the default's own model decides what Reasoning and MTP offer

    def _providers_read(self, epoch: int, ok: bool, value: Any) -> None:
        if epoch != self._load_epoch:
            return
        self._providers = [(str(getattr(c, "id", "") or ""), str(getattr(c, "label", "") or getattr(c, "id", "") or "")) for c in (value if ok else [])]
        if not ok:
            self.provider_combo.setToolTip(self._model_error("providers", value))
        self._render_providers()

    def _fetch_models(self, provider: str) -> None:
        self._models_epoch += 1
        epoch = self._models_epoch
        self._models, self._models_ok, self._models_for = [], False, ""
        source = self.source
        self._run(lambda: list(source.model_choices(route_key=self.ROUTE_KEY, provider=provider) or []),
                  lambda ok, v: self._models_read(epoch, provider, ok, v))

    def _models_read(self, epoch: int, provider: str, ok: bool, value: Any) -> None:
        if epoch != self._models_epoch:
            return
        self._models = [(str(getattr(c, "id", "") or ""), str(getattr(c, "label", "") or getattr(c, "id", "") or "")) for c in (value if ok else [])]
        self._models_ok = bool(ok)
        self._models_for = provider
        self.model_combo.setToolTip("" if ok else self._model_error("models", value))
        self._render_models()

    def _effective_pair(self) -> Tuple[str, str]:
        provider, model = str(self._value.get("provider") or ""), str(self._value.get("model") or "")
        return (provider, model) if provider and model else self._gateway_default

    def _fetch_caps(self) -> None:
        self._caps_epoch += 1
        epoch = self._caps_epoch
        provider, model = self._effective_pair()
        self._card, self._execution = None, {}
        if not model:
            self._caps_loading = False
            self._render_options()
            return
        self._caps_loading = True
        self._render_options()
        source = self.source

        def read() -> Tuple[Any, Any]:
            card = source.model_capabilities(model)
            try:
                execution = source.execution_capabilities(provider, model)
            except Exception as exc:  # noqa: BLE001 - said under MTP (the Settings picker's rule)
                execution = {"error": str(exc)}
            return card, execution

        self._run(read, lambda ok, v: self._caps_read(epoch, ok, v))

    def _caps_read(self, epoch: int, ok: bool, value: Any) -> None:
        if epoch != self._caps_epoch:
            return
        from ..model_options import usable_reasoning, usable_speculation

        self._caps_loading = False
        card, execution = value if ok else (None, {"error": AutomationsHub.error_text(value)})
        self._card = dict(card) if isinstance(card, dict) and card else None
        self._execution = execution if isinstance(execution, dict) else {}
        # The kit's clearUnusableModelOptions: a stored level or depth the model rules out is
        # dropped (and is sent only if the person then changes something).
        if self._card is not None and self._value.get("reasoning"):
            if not usable_reasoning(self._value["reasoning"], self._card):
                self._value.pop("reasoning", None)
        if "speculation" in self._value and not self._execution.get("error"):
            usable = usable_speculation(self._value["speculation"], self._execution)
            if usable is None:
                self._value.pop("speculation", None)
        self._render_options()

    # ------------------------------------------------------------ render

    def _render_all(self) -> None:
        self._render_providers()
        self._render_models()
        self._render_options()

    def _held(self, render: str, *combos: "_CatalogPickerCombo") -> bool:
        """True (and remembered) when one of these lists has its popup open: never rebuilt under the pointer."""
        if any(c.popup_open for c in combos):
            self._deferred.add(render)
            return True
        return False

    def _flush_deferred(self, render: str) -> None:
        if render in self._deferred:
            self._deferred.discard(render)
            {"providers": self._render_providers, "models": self._render_models, "options": self._render_options}[render]()

    def _render_providers(self) -> None:
        combo = self.provider_combo
        if self._held("providers", combo):
            return
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(self.default_label(), "")
        for pid, label in getattr(self, "_providers", []):
            combo.addItem(label, pid)
        current = str(self._value.get("provider") or "")
        if current and combo.findData(current) < 0:
            combo.addItem(current, current)  # chosen once, not listed now: kept selectable
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.blockSignals(False)

    def _render_models(self) -> None:
        combo = self.model_combo
        provider = str(self._value.get("provider") or "")
        model = str(self._value.get("model") or "")
        if self._held("models", combo):
            return
        combo.blockSignals(True)
        combo.clear()
        if not provider:
            combo.addItem(self.default_label(), "")
        else:
            combo.addItem(self._placeholder_model, "")
            if self._models_for == provider:
                for mid, label in self._models:
                    combo.addItem(label, mid)
        saved = (str(self._saved.get("provider") or ""), str(self._saved.get("model") or ""))
        listed = {mid for mid, _ in self._models}
        self.not_listed = bool(
            provider and model and (provider, model) == saved and self._models_for == provider
            and self._models_ok and self._models and model not in listed
        )
        if provider and model and combo.findData(model) < 0:
            suffix = f" {self._words['model_not_listed_suffix']}" if self.not_listed else ""
            combo.addItem(f"{model}{suffix}", model)
        combo.setCurrentIndex(max(0, combo.findData(model)))
        combo.blockSignals(False)
        self.not_listed_label.setVisible(self.not_listed)

    def _render_options(self) -> None:
        from ..model_options import reasoning_facts
        from ..preferences import REASONING_EFFORT_LEVELS
        from ..speculation import speculation_view
        from .settings.route_editor import LEVEL_NOT_ADVERTISED, _REASONING_LABELS

        if self._held("options", self.reasoning_combo, self.speculation_combo):
            return
        base = str(self._words["model_default"])
        current = str(self._value.get("reasoning") or "")
        combo = self.reasoning_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(base, "")
        levels = list(self._levels or REASONING_EFFORT_LEVELS)
        if current and current not in levels:
            levels.append(current)
        facts = reasoning_facts(self._card) if self._card else {"levels": [], "support": None}
        model = combo.model()
        for level in levels:
            combo.addItem(_REASONING_LABELS.get(level, level), level)
            usable = facts["support"] is not False and (not facts["levels"] or level in facts["levels"])
            item = model.item(combo.count() - 1) if hasattr(model, "item") else None
            if item is not None:
                item.setEnabled(usable)
            combo.setItemData(combo.count() - 1, "" if usable else LEVEL_NOT_ADVERTISED, Qt.ToolTipRole)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.blockSignals(False)

        view = speculation_view(self._execution or {}, self._value.get("speculation"), loading=self._caps_loading)
        spec = self.speculation_combo
        spec.blockSignals(True)
        spec.clear()
        selected = 0
        for index, (value, label) in enumerate(view["choices"]):
            # Item 0 is the inherited value: the automation inherits from its workflow, then the gateway.
            spec.addItem(base + label[len("Gateway default"):] if index == 0 else label, value)
            if value is not None and value == view["selected"]:
                selected = index
        spec.setCurrentIndex(selected)
        spec.setEnabled(bool(view["enabled"]))
        spec.setToolTip("\n".join(x for x in (self._mtp_label, view["note"], view["detail"]) if x))
        spec.blockSignals(False)

    # ----------------------------------------------------------- choices

    def _on_provider(self, _index: int) -> None:
        provider = str(self.provider_combo.currentData() or "")
        if provider == str(self._value.get("provider") or ""):
            return
        # A new provider or model resets Reasoning and MTP (the kit's resetModelOptions).
        self._value = {"provider": provider, "model": ""}
        self.chosen = True
        self._models, self._models_ok, self._models_for = [], False, ""
        self._render_models()
        if provider:
            self._fetch_models(provider)
        self._fetch_caps()
        self.changed.emit()

    def _on_model(self, _index: int) -> None:
        model = str(self.model_combo.currentData() or "")
        if model == str(self._value.get("model") or ""):
            return
        self._value = {"provider": str(self._value.get("provider") or ""), "model": model}
        self.chosen = True
        self._render_models()
        self._fetch_caps()
        self.changed.emit()

    def _on_reasoning(self, _index: int) -> None:
        level = str(self.reasoning_combo.currentData() or "")
        if level:
            self._value["reasoning"] = level
        else:
            self._value.pop("reasoning", None)
        self.chosen = True
        self.changed.emit()

    def _on_speculation(self, _index: int) -> None:
        value = self.speculation_combo.currentData()
        if value is None:
            self._value.pop("speculation", None)
        else:
            self._value["speculation"] = copy.deepcopy(value)
        self.chosen = True
        self.changed.emit()

__all__ = [
    "AUTOMATION_GATEWAY_DEFAULT_TARGET",
    "AUTOMATIONS_POLL_VISIBLE_MS",
    "AUTOMATIONS_POLL_HIDDEN_MS",
    "AUTOMATIONS_RECONCILE_MS",
    "AutomationView",
    "AutomationsHub",
    "ScheduleSheet",
    "automation_row_qss",
]

# The palette polls the full automation list every 60 s while it is visible
# (mission A). While it is hidden it keeps a slower cadence so a final failure
# or a human wait still reaches the tray.
AUTOMATIONS_POLL_VISIBLE_MS = 60_000
AUTOMATIONS_POLL_HIDDEN_MS = 300_000
# While the person's event stream is live the list is refetched on automation
# events; the timer only reconciles what emits no event (created/renamed elsewhere).
AUTOMATIONS_RECONCILE_MS = 300_000

_EXCERPT_MAX = 160


def _clip(text: Any, limit: int = _EXCERPT_MAX) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


# ----------------------------------------------------------------- styles


def automation_row_qss() -> str:
    """Rules for the automation widgets (appended to the switcher's and the
    palette's stylesheets; rebuilt on a theme switch)."""
    return f"""
    QLabel#autoBadge {{
        color: {THEME.attention_text};
        background: {THEME.attention_bg};
        border: 1px solid {THEME.attention_border};
        border-radius: 7px;
        padding: 0px 6px;
        font-size: 9px;
        font-weight: 800;
        letter-spacing: 0.06em;
    }}
    QPushButton#aboutAutomation {{
        color: {THEME.accent_text};
        background: {alpha(THEME.accent, 0.10)};
        border: 1px solid {THEME.accent_border};
        border-radius: 7px;
        padding: 0px 6px;
        font-size: 9px;
        font-weight: 700;
    }}
    QLabel#autoCadence {{ color: {THEME.text_muted}; font-size: 10px; font-weight: 600; }}
    QLabel#autoExcerpt {{ color: {THEME.text_muted}; font-size: 11px; }}
    QLabel#autoExcerpt[tone="warn"] {{ color: {THEME.attention_text}; }}
    QFrame#autoView {{ background: transparent; border: none; }}
    QScrollArea#autoScroll, QWidget#autoList {{ background: transparent; border: none; }}
    QLabel#autoViewTitle {{ color: {THEME.text_strong}; font-size: 14px; font-weight: 800; }}
    QLabel#autoViewMeta {{ color: {THEME.text_muted}; font-size: 11px; }}
    QLabel#autoSubHeading {{ color: {THEME.text_strong}; font-size: 12px; font-weight: 700; }}
    /* Design pass 2026-10-28: the header is chips and icons, not sentences. */
    QLabel#autoChip {{
        color: {THEME.text_secondary}; background: {THEME.overlay_faint};
        border: 1px solid {THEME.border_subtle}; border-radius: 9px;
        padding: 2px 8px; font-size: 11px; font-weight: 600;
    }}
    QLabel#autoStatusChip {{
        color: {THEME.text_secondary}; background: {THEME.overlay_faint};
        border: 1px solid {THEME.border_subtle}; border-radius: 9px;
        padding: 2px 8px; font-size: 11px; font-weight: 700;
    }}
    QLabel#autoStatusChip[tone="active"] {{
        color: {THEME.positive}; background: {THEME.positive_bg}; border-color: {alpha(THEME.positive, 0.45)};
    }}
    QLabel#autoStatusChip[tone="running"] {{
        color: {THEME.accent_text}; background: {THEME.accent_bg}; border-color: {THEME.accent_border};
    }}
    QLabel#autoStatusChip[tone="paused"] {{
        color: {THEME.attention_text}; background: {THEME.attention_bg}; border-color: {THEME.attention_border};
    }}
    QLabel#autoStatusChip[tone="failed"] {{
        color: {THEME.danger_text}; background: {THEME.danger_bg}; border-color: {alpha(THEME.danger, 0.55)};
    }}
    QPushButton#autoIconButton, QPushButton#autoRunMore {{
        background: transparent; border: 1px solid transparent; border-radius: 8px; padding: 0px;
        min-height: 0px; min-width: 0px;
    }}
    QPushButton#autoIconButton:hover, QPushButton#autoRunMore:hover {{
        background: {THEME.overlay_hover}; border-color: {THEME.border_subtle};
    }}
    QPushButton#autoIconButton:focus, QPushButton#autoRunMore:focus {{ border-color: {THEME.accent_border}; }}
    QPushButton#autoIconButton:disabled {{ background: transparent; border-color: transparent; }}
    QLabel#autoSystemLine {{ color: {THEME.text_muted}; font-size: 11px; font-weight: 600; }}
    QLabel#autoContinued {{ font-size: 11px; font-weight: 600; padding: 0px 2px; }}
    QLabel#autoSelection {{ color: {THEME.text_secondary}; font-size: 11px; }}
    QLabel#autoViewError {{
        color: {THEME.danger_text}; background: {THEME.danger_bg};
        border-radius: 8px; padding: 6px 8px; font-size: 11px;
    }}
    QLabel#autoViewNotice {{ color: {THEME.text_secondary}; font-size: 11px; }}
    QLabel#autoFailed {{
        color: {THEME.danger_text}; background: {THEME.danger_bg};
        border: 1px solid {alpha(THEME.danger, 0.55)}; border-radius: 8px; padding: 5px 8px; font-size: 11px;
    }}
    QLabel#autoLiveLine {{ color: {THEME.accent_text}; font-size: 11px; font-weight: 600; }}
    QLabel#autoAttention {{
        color: {THEME.attention_text}; background: {THEME.attention_bg};
        border: 1px solid {THEME.attention_border}; border-radius: 8px; padding: 3px 8px; font-size: 11px;
    }}
    QWidget#autoOccurrence, QWidget#autoAnswerColumn {{ background: transparent; border: none; }}
    /* An answer side that is not an answer (failure, wait, nothing yet): the
       chat's assistant bubble shape, toned by the occurrence. */
    QFrame#autoNote {{
        background: {THEME.overlay_faint};
        border: 1px solid {THEME.border_subtle};
        border-radius: 16px;
    }}
    QFrame#autoNote[tone="quiet"] {{ background: transparent; border-color: {alpha(THEME.text_faint, 0.18)}; }}
    QFrame#autoNote[tone="failed"] {{ background: {THEME.danger_bg}; border: 1px solid {alpha(THEME.danger, 0.55)}; }}
    QFrame#autoNote[tone="waiting"] {{ background: {THEME.attention_bg}; border: 1px solid {THEME.attention_border}; }}
    /* Opened from the attention badge: the item that needs the person, outlined for a moment. */
    QFrame#autoNote[attentionFocus="true"] {{ border: 2px solid {THEME.accent_border}; }}
    QWidget#autoOccurrence[attentionFocus="true"] {{ border: 2px solid {THEME.accent_border}; border-radius: 16px; }}
    QLabel#autoTurnMeta {{ color: {THEME.text_faint}; font-size: 10px; font-weight: 700; }}
    QLabel#autoTurnMeta[tone="failed"] {{ color: {THEME.danger_text}; }}
    QLabel#autoTurnMeta[tone="waiting"] {{ color: {THEME.attention_text}; }}
    QLabel#autoTurnText {{ color: {THEME.text_primary}; font-size: 12px; }}
    QLabel#autoTurnHeading {{ color: {THEME.text_primary}; font-size: 12px; font-weight: 700; }}
    QLabel#autoTurnText[tone="quiet"] {{ color: {THEME.text_muted}; }}
    QLabel#autoTurnBadge {{ color: {THEME.attention_text}; font-size: 11px; font-weight: 700; }}
    QLabel#autoTurnBadge[tone="failed"] {{ color: {THEME.danger_text}; }}
    QLabel#autoTurnBadge[tone="notified"] {{ color: {THEME.accent_text}; }}
    QLabel#autoNewBadge {{
        color: {THEME.attention_text}; background: {THEME.attention_bg};
        border: 1px solid {THEME.attention_border}; border-radius: 8px;
        padding: 1px 7px; font-size: 11px; font-weight: 700;
    }}
    QPushButton#autoControl, QPushButton#autoSmall {{
        color: {THEME.text_secondary};
        background: {THEME.overlay_faint};
        border: 1px solid {THEME.border_subtle};
        border-radius: 8px;
        padding: 3px 9px;
        font-size: 11px;
        font-weight: 600;
        min-height: 20px;
    }}
    QPushButton#autoControl:hover, QPushButton#autoSmall:hover {{ background: {THEME.overlay_hover}; }}
    /* Round 16: the weekly day chips are state-showing toggles (tint + the check
       mark in their text), the time-zone "Change in preferences" is a link. */
    QPushButton#autoDayChip {{
        color: {THEME.text_secondary};
        background: {THEME.overlay_faint};
        border: 1px solid {THEME.border_subtle};
        border-radius: 10px;
        padding: 2px 7px;
        font-size: 11px;
        font-weight: 600;
        min-height: 20px;
    }}
    QPushButton#autoDayChip:checked {{
        color: {THEME.accent_text};
        background: {alpha(THEME.accent, 0.16)};
        border: 1px solid {THEME.accent_border};
    }}
    QPushButton#autoLink {{
        color: {THEME.accent_text};
        background: transparent;
        border: none;
        padding: 0px;
        font-size: 11px;
        text-decoration: underline;
    }}
    QPushButton#autoControl:disabled, QPushButton#autoSmall:disabled {{ color: {THEME.text_faint}; }}
    QPushButton#autoDanger {{
        color: {THEME.text_strong}; background: {THEME.danger_bg};
        border: 1px solid {alpha(THEME.danger, 0.55)}; border-radius: 8px; padding: 3px 10px; font-size: 11px;
    }}
    QPushButton#autoPrimary {{
        color: {THEME.primary_text}; background: {THEME.primary};
        border: none; border-radius: 8px; padding: 4px 12px; font-size: 11px; font-weight: 700;
    }}
    QPushButton#autoPrimary:disabled {{ background: {alpha(THEME.primary, 0.45)}; }}
    QLineEdit#autoInput, QPlainTextEdit#autoInput, QComboBox#autoInput, QSpinBox#autoInput, QTimeEdit#autoInput {{
        background: {THEME.surface_raised}; border: 1px solid {THEME.border_subtle};
        border-radius: 7px; padding: 3px 7px; color: {THEME.text_primary}; font-size: 12px;
    }}
    """


# ---------------------------------------------------------- switcher rows


# ------------------------------------------------------------ the view

# (role, markdown content, timestamp, bubble width) -> the chat's message widget.
# The palette provides it (its `MessageCard`), so an occurrence reads exactly
# like a chat turn.
TurnRenderer = Callable[[str, str, str, int], QWidget]
# (list viewport width, role) -> that role's bubble width: the chat's own rule
# (`app._message_bubble_width`), so the task bubble's right edge and the answer
# card's left edge land where a chat's do.
BubbleWidth = Callable[..., int]


def _button(text: str, name: str = "autoControl", *, parent: Optional[QWidget] = None, tooltip: str = "") -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    if tooltip:
        button.setToolTip(tooltip)
    return button


# DESIGN 2026-09-30 §6: an email switch without a mailbox says what to do.
NOTIFY_UNAVAILABLE_REASON = "Connect a mailbox first."


TOOL_APPROVAL_HEADING = "The Assistant wants to use these tools:"


def tool_call_line(call: Mapping[str, Any]) -> str:
    """One call as the single line the approval card shows after its chip (the kit's
    `toolCallLine`): the lead and the key argument, the options in parentheses; a tool without a
    template reads "Key: value · Key: value"."""
    w = describe_tool_call(call)
    if w.fallback is not None:
        return " · ".join(f"{f['label']}: {f['value']}" for f in w.fallback) if w.fallback else "no arguments"
    head = " ".join(x for x in (w.lead, w.key) if x)
    return f"{head} ({', '.join(w.details)})" if w.details else head


LIVE_STATES = ("starting", "thinking", "tool", "waiting", "retry")


def elapsed_clock(started_at: Any, now: Optional[Any] = None) -> str:
    """ "2:14" (m:ss), "1:02:09" past an hour, since ``started_at``, clamped at zero; "" unreadable."""
    from datetime import datetime, timezone

    from ..core.automations import _parse_ts

    start = _parse_ts(started_at)
    if start is None:
        return ""
    seconds = max(0, int(((now or datetime.now(timezone.utc)) - start).total_seconds()))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def live_line(current: Optional[Mapping[str, Any]], now: Optional[Any] = None) -> str:
    """The one line under a run in progress (spec C), from the detail's ``current_occurrence``:
    "2:14 · Searching the web: "AI news" · 7 steps so far". A run waiting to retry (``backoff``)
    and one only admitted are said from the occurrence's own status (the gateway serves no
    ``live`` for them); "" when nothing can be said (no ``live``: the row reads "Running")."""
    if not isinstance(current, Mapping):
        return ""
    words = EDIT_WORDS["live"]
    status = current.get("status")
    if status == "backoff":
        return str(words["retry"]).replace("{attempt}", str(int(current.get("attempt") or 1)))
    if status == "admitted":
        return str(words["starting"])
    live = current.get("live")
    if not isinstance(live, Mapping) or live.get("state") not in LIVE_STATES:
        return ""
    state = str(live["state"])
    if state == "tool" and isinstance(live.get("tool"), Mapping) and live["tool"].get("name"):
        what = f"{describe_tool_call(live['tool']).verb} {tool_call_line(live['tool'])}"
    elif state == "retry":
        what = str(words["retry"]).replace("{attempt}", str(int(live.get("attempt") or 1)))
    elif state == "tool":
        return ""  # a tool state without its call: nothing true to say beyond "Running"
    else:
        what = str(words[state])
    parts = [p for p in (elapsed_clock(live.get("started_at"), now), what) if p]
    steps = live.get("steps_done")
    if isinstance(steps, int) and not isinstance(steps, bool) and steps > 0:
        parts.append(str(words["steps_one"]) if steps == 1 else str(words["steps_many"]).replace("{count}", str(steps)))
    return " · ".join(parts)


class _ToolCallLine(QLabel):
    """One bullet per call on ONE line (operator ruling 2026-10-29): the verb as the coloured chip
    word, then plain text (no bold on the parameters), cut with an ellipsis to the width it has;
    the whole call is its tooltip."""

    def __init__(self, call: Mapping[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        w = describe_tool_call(call)
        self.verb = w.verb
        self.rest = tool_call_line(call)
        self.setObjectName("autoTurnText")
        self.setTextFormat(Qt.RichText)
        self.setWordWrap(False)
        self.setToolTip(f"{w.verb} {self.rest}  ({call.get('name') or ''})".replace("  ()", ""))
        self.setAccessibleName(f"{w.verb} {self.rest}")
        from PyQt5.QtWidgets import QSizePolicy

        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self._render(10_000)

    def shown_rest(self) -> str:
        return self._shown

    def _render(self, width: int) -> None:
        fm = self.fontMetrics()
        prefix = f"• {self.verb} "
        room = max(20, int(width) - fm.horizontalAdvance(prefix) - 4)
        self._shown = fm.elidedText(self.rest, Qt.ElideRight, room)
        verb = f'<span style="color:{THEME.accent_text}; font-weight:650">{html.escape(self.verb)}</span>'
        self.setText(f"• {verb} {html.escape(self._shown)}")

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        self._render(self.width())


def _tool_call_label(call: Mapping[str, Any], *, parent: QWidget) -> QLabel:
    """One tool call of the approval card: one bullet, one line (see `_ToolCallLine`)."""
    return _ToolCallLine(call, parent)


def _text_label(text: str, name: str, *, parent: QWidget, tone: str = "") -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName(name)
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    label.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if tone:
        label.setProperty("tone", tone)
    return label


# The web panel's help for discussing a run (ui-kit 12f736a), word for word;
# it is the tooltip of a run's "Discuss here".
def discuss_help(index: int) -> str:
    return (
        f"Starts a new session that forks this automation at #{index} with its full history (runs 1–{index}). "
        "It works in its own writable workspace; the automation's files are mounted read-only for the file "
        "tools (shell commands are not sandboxed), and nothing is written back into the automation's session."
    )


DISCUSS_HERE_LABEL = "Discuss here"
CONTINUE_PLACEHOLDER = "Write to continue as a session…"
CONTINUE_PENDING = "Continuing as a session…"


def _icon_button(glyph: str, tooltip: str, *, parent: QWidget, name: str = "autoIconButton", size: int = 28) -> QPushButton:
    """A compact icon control: its label lives in the tooltip and the
    accessible name (the header's Run now / Stop / Edit / Archive / ⋯)."""
    button = QPushButton("", parent)
    button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    button.setFixedSize(size, size)
    button.setIcon(symbol_icon(glyph, color=THEME.text_secondary, size=15))
    button.setIconSize(QSize(15, 15))
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip.split("\n", 1)[0])
    return button


def _chip(text: str, name: str, *, parent: QWidget, tone: str = "") -> QLabel:
    chip = QLabel(text, parent)
    chip.setObjectName(name)
    chip.setTextFormat(Qt.PlainText)
    if tone:
        chip.setProperty("tone", tone)
    return chip


class ElidedLabel(QLabel):
    """One line, cut with "…" to the width it gets; the full text is its
    tooltip (the automation's title in the header)."""

    def __init__(self, text: str = "", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.full_text = ""
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.set_full_text(text)

    def set_full_text(self, text: str) -> None:
        self.full_text = str(text or "")
        self.setToolTip(self.full_text)
        self.setAccessibleName(self.full_text)
        self._elide()

    def _elide(self) -> None:
        width = max(0, self.width() - 2)
        shown = self.fontMetrics().elidedText(self.full_text, Qt.ElideRight, width) if width > 0 else self.full_text
        super().setText(shown)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._elide()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (Qt API)
        hint = super().minimumSizeHint()
        return QSize(40, hint.height())


class OccurrencePair(QWidget):
    """One run as one exchange of the chat: a compact system line (what
    started it, when, in words — never the runtime's bracketed envelope), the
    task as the chat's user bubble, the result as the chat's assistant card
    (a failure or a wait keeps its own card). A run's ⋯ menu offers
    "Discuss here": the composer's next message continues from THIS run."""

    discuss_here = pyqtSignal(int)
    wait_answered = pyqtSignal(str, str, str, object)  # run_id, wait_key, kind, answer

    def __init__(
        self,
        view,
        *,
        discuss_enabled: bool,
        discuss_reason: str,
        render_turn: "TurnRenderer",
        bubble_width: "BubbleWidth",
        viewport_width: int,
        is_new: bool = False,
        is_failure: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("autoOccurrence")
        self.view = view
        # An unseen result (the "N new results" the person clicked Open on): marked,
        # and the view opens on it (QA 2026-10-28 (g)).
        self.is_new = bool(is_new)
        self._bubble_width = bubble_width
        # The turns are rendered by the palette's own chat message widget
        # (markdown, tables, code, JSON, the footer with speaker and copy) —
        # never by a second renderer here.
        self.turn_cards: List[QWidget] = []
        self._turn_roles: List[str] = []
        row = view.row
        self.index = int(row.get("index") or 0)
        quiet = view.tone == "quiet"
        user_width = bubble_width(viewport_width, role="user")
        answer_width = bubble_width(viewport_width, role="assistant")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)  # the chat's gap between turns

        # -- the system line: what started the run and when, in words -------
        line, tip = occurrence_system_line(row)
        system = QHBoxLayout()
        system.setContentsMargins(0, 4, 0, 0)
        system.setSpacing(6)
        system.addStretch(1)
        self.system_line = _chip(line, "autoSystemLine", parent=self)
        self.system_line.setToolTip(tip)
        system.addWidget(self.system_line, 0, Qt.AlignVCenter)
        self.new_badge = _chip("New failure" if is_failure else "New result", "autoNewBadge", parent=self)
        self.new_badge.setVisible(self.is_new)
        system.addWidget(self.new_badge, 0, Qt.AlignVCenter)
        self.badge = _chip(view.badge, "autoTurnBadge", parent=self, tone=view.tone)
        self.badge.setVisible(bool(view.badge))
        system.addWidget(self.badge, 0, Qt.AlignVCenter)
        system.addStretch(1)
        can_discuss = bool(discuss_enabled and view.can_discuss)
        self.more_button = _icon_button("ellipsis", f"More for run {self.index}", parent=self, name="autoRunMore", size=22)
        self.more_menu = QMenu(self.more_button)
        self.more_menu.setToolTipsVisible(True)
        self.discuss_action = self.more_menu.addAction(DISCUSS_HERE_LABEL)
        self.discuss_action.setEnabled(can_discuss)
        self.discuss_action.setToolTip(discuss_help(self.index) if can_discuss else (discuss_reason or "Not while it is running."))
        self.discuss_action.triggered.connect(lambda _=False: self.discuss_here.emit(self.index))
        self.more_button.clicked.connect(
            lambda _=False: self.more_menu.exec_(self.more_button.mapToGlobal(QPoint(0, self.more_button.height())))
        )
        system.addWidget(self.more_button, 0, Qt.AlignVCenter)
        layout.addLayout(system)
        # The live line of the run in progress (spec C), under its badge: one line, its height
        # fixed so nothing below moves when the words change; hidden when nothing is served.
        self.live_label = ElidedLabel("", self)
        self.live_label.setObjectName("autoLiveLine")
        self.live_label.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        self.live_label.ensurePolished()
        self.live_label.setFixedHeight(self.live_label.fontMetrics().height() + 4)
        self.live_label.hide()
        layout.addWidget(self.live_label)

        # -- the task: the chat's user bubble, without the envelope ---------
        _envelope, task_text = split_trigger_envelope(row.get("user_turn"))
        self.task_text = task_text
        self.trigger_text: Optional[QWidget] = None
        if task_text:
            self.trigger_text = self._turn("user", task_text, str(row.get("fired_at") or ""), user_width, render_turn)
            layout.addWidget(self.trigger_text)

        # -- the answer side: a column exactly as wide as the chat's card ----
        self.answer = QWidget(self)
        self.answer.setObjectName("autoAnswerColumn")
        self.answer.setProperty("tone", view.tone)
        self.answer.setFixedWidth(answer_width)
        al = QVBoxLayout(self.answer)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(4)

        notify = row.get("notify") if isinstance(row.get("notify"), Mapping) else None
        if notify is not None and notify.get("title"):
            al.addWidget(_text_label(f"Notified: {notify.get('title')}", "autoTurnBadge", parent=self.answer, tone="notified"))

        # A failure, a wait or "nothing yet" is said in a card of the chat's
        # assistant-bubble shape, toned by the run.
        self.note: Optional[QFrame] = None
        failure = row.get("failure") if isinstance(row.get("failure"), Mapping) else None
        waits = [w for w in (row.get("waits") or []) if isinstance(w, Mapping)]
        answer_text = str(row.get("answer") or "")
        self.wait_inputs: List[Dict[str, Any]] = []
        if failure is not None or waits or not answer_text:
            self.note = QFrame(self.answer)
            self.note.setObjectName("autoNote")
            self.note.setProperty("tone", view.tone)
            nl = QVBoxLayout(self.note)
            nl.setContentsMargins(12, 10, 12, 12)
            nl.setSpacing(6)
            if failure is not None:
                # The gateway's message as it is; the attempts are on the run's badge (no raw code).
                message = str(failure.get("message") or "").strip()
                if not message:
                    message = "This run failed; the gateway gave no reason."
                nl.addWidget(_text_label(message, "autoTurnText", parent=self.note))
            # Pending waits, answered from here by their KIND (decision D1).
            for wait in waits:
                nl.addWidget(self._wait_box(wait, row, parent=self.note))
            if failure is None and not waits and not answer_text:
                empty = "Still running…" if view.tone == "running" else "This run gave no answer."
                nl.addWidget(_text_label(empty, "autoTurnText", parent=self.note, tone="quiet"))
            al.addWidget(self.note)
        self.answer_text: Optional[QWidget] = None
        if answer_text:
            self.answer_text = self._turn(
                "assistant", answer_text, str(row.get("finished_at") or row.get("fired_at") or ""), answer_width, render_turn
            )
            al.addWidget(self.answer_text)
        if quiet:
            # Quiet runs stay readable but recede.
            from PyQt5.QtWidgets import QGraphicsOpacityEffect

            for card in [*self.turn_cards, *([self.note] if self.note is not None else [])]:
                effect = QGraphicsOpacityEffect(card)
                effect.setOpacity(0.62)
                card.setGraphicsEffect(effect)

        artifacts = row.get("artifacts") if isinstance(row.get("artifacts"), list) else []
        if artifacts:
            # Names only: an artifact id is not for people (QA 2026-10-28 rule).
            names = ", ".join(str(a.get("name") or "a file") for a in artifacts if isinstance(a, Mapping))
            al.addWidget(_text_label(f"Files: {names}", "autoTurnMeta", parent=self.answer))

        side = QHBoxLayout()
        side.setContentsMargins(0, 0, 0, 0)
        side.addWidget(self.answer, 0)
        side.addStretch(1)
        layout.addLayout(side)

    def set_live(self, text: str) -> None:
        """The live line's words ("" = hidden: the badge alone says "Running")."""
        if text != self.live_label.full_text:
            self.live_label.set_full_text(text)
        self.live_label.setVisible(bool(text))

    def _turn(self, role: str, content: str, ts: str, width: int, render_turn: "TurnRenderer") -> QWidget:
        card = render_turn(role, content, ts, width)
        self.turn_cards.append(card)
        self._turn_roles.append(role)
        return card

    def fit(self, viewport_width: int) -> None:
        """The chat's widths for this list width (a resize, a first layout)."""
        for role, card in zip(self._turn_roles, self.turn_cards):
            card.set_bubble_width(self._bubble_width(viewport_width, role=role))
        self.answer.setFixedWidth(self._bubble_width(viewport_width, role="assistant"))

    def _wait_box(self, wait: Mapping[str, Any], row: Mapping[str, Any], *, parent: QWidget) -> QWidget:
        box = QWidget(parent)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 2, 0, 0)
        bl.setSpacing(4)
        run_id = str(wait.get("run_id") or row.get("run_id") or "")
        wait_key = str(wait.get("wait_key") or "")
        kind = str(wait.get("kind") or "")
        entry: Dict[str, Any] = {"run_id": run_id, "wait_key": wait_key, "kind": kind, "choices": [], "edit": None, "send": None, "box": box}
        self.wait_inputs.append(entry)
        if kind not in WAIT_KINDS:
            # Fail loudly: without a kind there is no answer this client may send.
            bl.addWidget(_text_label(
                f"This run is waiting, but the gateway did not say what answer it expects (kind {kind or 'missing'}). "
                "Answer it from the Observer.", "autoTurnText", parent=box))
            return box
        if kind == "tool_approval":
            # Operator ruling 2026-10-29: the bold first line (the card's only bold), no count line,
            # one bullet per call on one line; Approve / Deny unchanged.
            heading = _text_label(TOOL_APPROVAL_HEADING, "autoTurnHeading", parent=box)
            bl.addWidget(heading)
            # `details` = the tool calls this approval would run: [{name, arguments, call_id?}].
            calls = wait.get("details") if isinstance(wait.get("details"), list) else []
            if not calls:
                bl.addWidget(_text_label("The gateway did not list the tool calls to approve.", "autoTurnText", parent=box))
            # Each call in words (kit 0068/0073): the chip, then plain text; never the raw JSON.
            listed = [c for c in calls if isinstance(c, Mapping)]
            for call in listed:
                bl.addWidget(_tool_call_label(call, parent=box))
            buttons = QHBoxLayout()
            approve = _button("Approve", "autoPrimary", parent=box)
            deny = _button("Deny", "autoControl", parent=box)
            approve.clicked.connect(lambda _=False: self.wait_answered.emit(run_id, wait_key, kind, True))
            deny.clicked.connect(lambda _=False: self.wait_answered.emit(run_id, wait_key, kind, False))
            buttons.addWidget(approve)
            buttons.addWidget(deny)
            buttons.addStretch(1)
            bl.addLayout(buttons)
            entry.update(approve=approve, deny=deny)
            return box
        if kind == "event":
            # The answer is the event's payload: a JSON value typed here
            # (no choice buttons: the runtime defines none for events).
            bl.addWidget(_text_label(str(wait.get("prompt") or "The run waits for an event."), "autoTurnText", parent=box))
            row_e = QHBoxLayout()
            edit = QLineEdit(box)
            edit.setObjectName("autoInput")
            edit.setPlaceholderText('Event payload (JSON), e.g. {"key": "value"}')
            send = _button("Send event", "autoPrimary", parent=box)
            error = _text_label("", "autoViewError", parent=box)
            error.hide()
            send.clicked.connect(lambda _=False: self._send_event(run_id, wait_key, edit, error))
            edit.returnPressed.connect(lambda: self._send_event(run_id, wait_key, edit, error))
            row_e.addWidget(edit, 1)
            row_e.addWidget(send, 0)
            bl.addLayout(row_e)
            bl.addWidget(error)
            entry.update(edit=edit, send=send, error=error)
            return box
        bl.addWidget(_text_label(str(wait.get("prompt") or "This run is waiting for your answer."), "autoTurnText", parent=box))
        choices_row = QHBoxLayout()
        choices_row.setSpacing(6)
        for choice in wait.get("choices") or []:
            b = _button(str(choice), "autoSmall", parent=box)
            b.clicked.connect(lambda _=False, c=str(choice): self._emit_text(run_id, wait_key, kind, c))
            choices_row.addWidget(b)
            entry["choices"].append(b)
        choices_row.addStretch(1)
        bl.addLayout(choices_row)
        free = QHBoxLayout()
        edit = QLineEdit(box)
        edit.setObjectName("autoInput")
        edit.setPlaceholderText("Or type an answer…")
        send = _button("Answer", "autoPrimary", parent=box)
        send.clicked.connect(lambda _=False: self._send_free(run_id, wait_key, kind, edit))
        edit.returnPressed.connect(lambda: self._send_free(run_id, wait_key, kind, edit))
        free.addWidget(edit, 1)
        free.addWidget(send, 0)
        bl.addLayout(free)
        entry.update(edit=edit, send=send)
        return box

    def _emit_text(self, run_id: str, wait_key: str, kind: str, text: str) -> None:
        self.wait_answered.emit(run_id, wait_key, kind, text)

    def _send_event(self, run_id: str, wait_key: str, edit: QLineEdit, error: QLabel) -> None:
        text = edit.text().strip()
        if not text:
            error.setText("Enter a JSON payload.")
            error.show()
            return
        try:
            payload = json.loads(text)
        except ValueError as exc:
            error.setText(f"The payload is not valid JSON ({exc}).")
            error.show()
            return
        error.hide()
        self.wait_answered.emit(run_id, wait_key, "event", payload)

    def _send_free(self, run_id: str, wait_key: str, kind: str, edit: QLineEdit) -> None:
        text = edit.text().strip()
        if text:
            self._emit_text(run_id, wait_key, kind, text)


class AutomationView(QFrame):
    """An automation opened in the palette's chat surface: a compact header
    (title, one status chip, one schedule chip, one next-run chip, the Active
    switch, icon controls and a ⋯ menu), its runs as the chat's exchanges, and
    the palette's own composer underneath (the palette routes what is typed
    there to `discuss_target`: a new session continuing from that run)."""

    back_requested = pyqtSignal()
    control_requested = pyqtSignal(str)  # pause | resume | run_now | stop_current | archive
    revise_requested = pyqtSignal(object)  # changes
    discuss_selected = pyqtSignal(int)  # a run's "Discuss here" (0 = back to the latest run)
    session_requested = pyqtSignal(str)  # "Continued as a session on …" clicked
    target_changed = pyqtSignal()  # the run the composer would continue from may have changed
    wait_answered = pyqtSignal(str, str, str, object)
    load_more_requested = pyqtSignal()
    retry_requested = pyqtSignal()
    edit_requested = pyqtSignal()

    # Names from the shared `automation_controls.json` (the kit's CONTROL_LABELS).
    # Pause/Resume are not buttons: the "Active" switch sends them (operator
    # 2026-09-30: a persistent on/off state is a switch labelled by the
    # feature, never a Pause/Resume verb pair). These are the one-shot actions,
    # drawn as icons with their label in the tooltip (design pass 2026-10-28).
    CONTROL_LABELS = tuple(
        (control, AUTOMATION_CONTROLS["labels"][control])
        for control in ("run_now", "stop_current", "revise", "archive")
    )
    ACTIVE_LABEL = AUTOMATION_CONTROLS["labels"]["active"]
    # The kit's glyph for Run now (the web clients' icon); Lucide for the rest.
    CONTROL_ICONS = {"run_now": "play-circle", "stop_current": "square", "revise": "square-pen", "archive": "archive"}

    def __init__(self, *, render_turn: "TurnRenderer", bubble_width: "BubbleWidth", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._render_turn = render_turn
        self._bubble_width = bubble_width
        self.setObjectName("autoView")
        self.summary: Dict[str, Any] = {}
        self.edit_target: Optional[Dict[str, Any]] = None
        self.edit_definition: Optional[Dict[str, Any]] = None
        self.occurrences: List[Dict[str, Any]] = []
        self.pending_waits: set = set()
        self._pending_wait_roots: Dict[Tuple[str, str], str] = {}
        # A command sent and not yet confirmed by the gateway's state.
        self.pending: Optional[str] = None
        self._pending_before: Dict[str, Any] = {}
        self._pending_token = 0
        # The command in flight came from the stopped automation's Restart (its confirmation line).
        self._restarting = False
        self.next_cursor: Optional[str] = None
        self.busy = False
        self.pairs: List[OccurrencePair] = []
        # Run indices with an unseen result, captured when the view opens
        # (before they are acknowledged): marked "New result".
        self.new_indices: Set[int] = set()
        self.new_failures: Set[int] = set()
        # The run the composer's next message continues from (a run's
        # "Discuss here"); None = the latest run that can be discussed.
        self.discuss_from: Optional[int] = None
        # False while the palette is reading this automation's runs (the
        # composer then says "Loading runs…", never "no run").
        self.runs_loaded = True
        # The overflow menu's lines (readable; no id but the explicit copy action).
        self.workflow_text = ""
        self.workspaces_text = ""
        self.continued: List[Mapping[str, Any]] = []
        # The detail's `current_occurrence` (with its `live` fold, spec C): the run in progress.
        self.live_current: Optional[Dict[str, Any]] = None

        # The list spans the history card's full inner width, exactly like the
        # chat's transcript (same x-edges for the bubbles); only the header is
        # inset.
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 2, 0, 2)
        root.setSpacing(6)
        top = QVBoxLayout()
        top.setContentsMargins(4, 0, 4, 0)
        top.setSpacing(6)
        root.addLayout(top)

        # Row 1: ← · title (ellipsized, full title in its tooltip) · status chip · ⋯
        head = QHBoxLayout()
        head.setSpacing(6)
        self.back_button = _icon_button("chevron-left", "Back to the chat", parent=self)
        self.back_button.clicked.connect(self.back_requested.emit)
        head.addWidget(self.back_button, 0)
        self.title_label = ElidedLabel("", self)
        self.title_label.setObjectName("autoViewTitle")
        head.addWidget(self.title_label, 1)
        self.status_chip = _chip("", "autoStatusChip", parent=self)
        head.addWidget(self.status_chip, 0, Qt.AlignVCenter)
        self.more_button = _icon_button("ellipsis", "More", parent=self)
        self.more_menu = QMenu(self.more_button)
        self.more_menu.setToolTipsVisible(True)
        self.workflow_action = self.more_menu.addAction("Workflow: loading…")
        self.workflow_action.setEnabled(False)
        # The model each run uses (the web Details row), once the definition is read.
        self.model_action = self.more_menu.addAction("")
        self.model_action.setEnabled(False)
        self.model_action.setVisible(False)
        self.workspaces_action = self.more_menu.addAction("Workspaces…")
        self.workspaces_action.setEnabled(False)
        self.workspaces_action.triggered.connect(self._show_workspaces)
        self.context_action = self.more_menu.addAction("")
        self.context_action.setEnabled(False)
        self.more_menu.addSeparator()
        self.copy_id_action = self.more_menu.addAction("Copy automation id")
        self.copy_id_action.triggered.connect(self._copy_id)
        self.more_button.clicked.connect(
            lambda _=False: self.more_menu.exec_(self.more_button.mapToGlobal(QPoint(0, self.more_button.height())))
        )
        head.addWidget(self.more_button, 0)
        top.addLayout(head)

        # Row 2: schedule chip · next-run chip · (stretch) · Active · icon controls
        controls = QHBoxLayout()
        controls.setSpacing(5)
        self.schedule_chip = _chip("", "autoChip", parent=self)
        self.next_chip = _chip("", "autoChip", parent=self)
        controls.addWidget(self.schedule_chip, 0, Qt.AlignVCenter)
        controls.addWidget(self.next_chip, 0, Qt.AlignVCenter)
        controls.addStretch(1)
        # The switch shows the gateway's status and changes only when the
        # gateway confirms: a click sends pause/resume and the switch is busy
        # until then. Why it cannot change is in its tooltip.
        self.active_switch = AfSwitch(self.ACTIVE_LABEL, self)
        self.active_switch.set_hint(control_hint("active"))
        self.active_switch.clicked.connect(lambda _checked=False: self._on_active_clicked())
        controls.addWidget(self.active_switch, 0, Qt.AlignVCenter)
        controls.addSpacing(4)
        self.control_buttons: Dict[str, QPushButton] = {}
        for control, label in self.CONTROL_LABELS:
            button = _icon_button(self.CONTROL_ICONS[control], f"{label}\n{control_hint(control)}", parent=self)
            button.setAccessibleName(label)
            button.clicked.connect(lambda _=False, c=control: self._on_control(c))
            controls.addWidget(button, 0, Qt.AlignVCenter)
            self.control_buttons[control] = button
        top.addLayout(controls)

        # Archive confirmation, inside the palette (never a modal).
        self.archive_confirm = QWidget(self)
        ac = QHBoxLayout(self.archive_confirm)
        ac.setContentsMargins(0, 0, 0, 0)
        ac.addWidget(_text_label("Archive this automation? Its history is kept; nothing runs any more.", "autoViewNotice", parent=self.archive_confirm), 1)
        self.archive_yes = _button("Archive", "autoDanger", parent=self.archive_confirm)
        self.archive_yes.clicked.connect(self._confirm_archive)
        self.archive_no = _button("Cancel", "autoControl", parent=self.archive_confirm)
        self.archive_no.clicked.connect(self.archive_confirm.hide)
        ac.addWidget(self.archive_yes)
        ac.addWidget(self.archive_no)
        self.archive_confirm.hide()
        top.addWidget(self.archive_confirm)

        # Edit: the automation editor sheet (operator QA 2026-10-29), one section per question.
        self.edit_box = AutomationEditSheet(self)
        sheet = self.edit_box
        self.edit_title = QLineEdit(sheet)
        self.edit_title.setObjectName("autoInput")
        self.edit_title.setPlaceholderText("Title")
        self.edit_prompt = QPlainTextEdit(sheet)
        self.edit_prompt.setObjectName("autoInput")
        self.edit_prompt.setPlaceholderText("What the automation does each time it runs")
        self.edit_prompt.setFixedHeight(96)
        self.edit_prompt.setAccessibleName("Task")
        self.edit_every = QLineEdit(sheet)
        self.edit_every.setObjectName("autoInput")
        self.edit_every.setPlaceholderText("every (e.g. 30m, 8h, 7d)")
        self.edit_every.setMaximumWidth(160)
        self.edit_context = QComboBox(sheet)
        self.edit_context.setObjectName("autoInput")
        self.edit_context.addItem("Independent", "independent")
        self.edit_context.addItem("Growing", "growing")
        self.edit_context.setToolTip(GROWING_CONTEXT_HELP)
        self.edit_max_tokens = QSpinBox(sheet)
        self.edit_max_tokens.setObjectName("autoInput")
        self.edit_max_tokens.setRange(1, 2_147_483_647)
        self.edit_max_tokens.setValue(DEFAULT_GROWING_MAX_TOKENS)
        self.edit_max_tokens.setPrefix("Max tokens: ")
        self.edit_max_tokens.setAccessibleName("Max growing context (tokens)")
        self.edit_max_tokens.setToolTip(GROWING_CONTEXT_HELP)
        self.edit_max_tokens.setVisible(False)
        self.edit_context.currentIndexChanged.connect(lambda: self.edit_max_tokens.setVisible(self.edit_context.currentData() == "growing"))
        self.edit_save = _button("Save", "autoPrimary", parent=sheet)
        self.edit_tools = AutomationToolsButton(sheet)
        self.edit_tools.setObjectName("autoControl")
        self.edit_save.clicked.connect(self._save_edit)
        self.edit_cancel = _button("Cancel", "autoControl", parent=sheet)
        self.edit_cancel.clicked.connect(self.edit_box.hide)
        # The schedule's kind (spec E, the operator's "every day at 8am"): Repeat · Daily · Weekly ·
        # Monthly, the create sheet's kinds without "Once". A calendar rule has the Schedule sheet's
        # fields and the gateway's line in THIS automation's time zone (kept on revise; never
        # edited here). A change of kind writes schedule@2 (`revise_changes`).
        self.edit_calendar_kind = QComboBox(sheet)
        self.edit_calendar_kind.setObjectName("autoInput")
        for kind in ("every", *CALENDAR_KINDS):
            self.edit_calendar_kind.addItem(str(SCHEDULE_TEXT[f"kind_{kind}"]), kind)
        self.edit_calendar_kind.setAccessibleName("Schedule kind")
        self.edit_calendar_kind.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        self.edit_calendar_host = QWidget(sheet)
        cal = QVBoxLayout(self.edit_calendar_host)
        cal.setContentsMargins(0, 0, 0, 0)
        cal.setSpacing(4)
        self.edit_calendar = CalendarRuleEditor(self.edit_calendar_host)
        cal.addWidget(self.edit_calendar)
        self.edit_served = ServedScheduleLine(whose="automation", parent=self.edit_calendar_host)
        cal.addWidget(self.edit_served)
        self.edit_calendar_kind.currentIndexChanged.connect(lambda *_: self._sync_edit_kind())
        self.edit_calendar.changed.connect(self._preview_edit_rule)
        self.edit_calendar_host.hide()
        # An automation started by an event has no schedule to edit: said, nothing offered.
        self.edit_no_schedule = _text_label(str(EDIT_WORDS["edit"]["no_schedule"]), "autoViewMeta", parent=sheet)
        self.edit_no_schedule.hide()
        self.edit_schedule_kind_base: Optional[str] = None
        self.edit_workflow = AutomationWorkflowCombo(sheet)
        self.edit_workflow.setObjectName("autoInput")
        self.edit_workflow.setEnabled(False)
        # Workspaces (R13.2): the run-level chooser; part of this form, stored by Save.
        self.edit_workspaces = RunWorkspaces(sheet)
        self.edit_workspace_base: Optional[Dict[str, Any]] = None
        self.edit_email = AfSwitch("Email result", sheet)
        self.edit_email.setEnabled(False)
        self.edit_recipients = QLineEdit(sheet)
        self.edit_recipients.setObjectName("autoInput")
        self.edit_recipients.setPlaceholderText("self or colleague@example.com, another@example.com")
        self.edit_recipients.setAccessibleName("Email result recipients")
        self.edit_recipients.setToolTip("Email results to yourself (self) or other addresses, comma-separated.")
        self.edit_recipients.setVisible(False)
        self.edit_email.toggled.connect(self.edit_recipients.setVisible)
        # Tools: the automation-level state at a glance, then each offered tool's Off / Ask / Auto.
        self.edit_modes: Optional[Dict[str, str]] = None
        self.edit_modes_base: Optional[Dict[str, str]] = None
        self.edit_tools_state = QLabel(sheet)
        self.edit_tools_state.setObjectName("autoViewMeta")
        self.edit_tools_state.setProperty("toolsState", "1")
        self.edit_tool_rows_host = QWidget(sheet)
        self.edit_tool_rows = QVBoxLayout(self.edit_tool_rows_host)
        self.edit_tool_rows.setContentsMargins(0, 0, 0, 0)
        self.edit_tool_rows.setSpacing(4)
        self.edit_tool_controls: Dict[str, Any] = {}
        self.edit_tools.modes_chosen.connect(self._set_edit_modes)

        sheet.field("what", "Title", self.edit_title)
        sheet.field("what", "Task", self.edit_prompt)
        when_row = QWidget(sheet)
        wr = QHBoxLayout(when_row)
        wr.setContentsMargins(0, 0, 0, 0)
        wr.setSpacing(6)
        wr.addWidget(self.edit_every, 0)
        wr.addStretch(1)
        # The section is titled "When" already (the legend's word): the kind needs no second label.
        self.edit_kind_field = sheet.field("when", "", self.edit_calendar_kind)
        self.edit_every_field = sheet.field("when", "Repeat every", when_row)
        sheet.field("when", "", self.edit_calendar_host)
        sheet.field("when", "", self.edit_no_schedule)
        sheet.field("how", "Workflow", self.edit_workflow)
        # Spec D: the pinned flow is not installed (the gateway's `flow_missing`): Save needs another.
        self.edit_flow_missing = _text_label(str(EDIT_WORDS["edit"]["flow_not_installed"]), "autoViewError", parent=sheet)
        self.edit_flow_missing.hide()
        sheet.field("how", "", self.edit_flow_missing)
        self.edit_workflow.currentIndexChanged.connect(lambda *_: self._sync_flow_missing())
        # The model each run uses (spec: "fully editable"): Provider · Model · Reasoning & speed.
        self.edit_model = AutomationModelPicker(sheet)
        sheet.field("how", "", self.edit_model)
        memory_row = QWidget(sheet)
        mr = QHBoxLayout(memory_row)
        mr.setContentsMargins(0, 0, 0, 0)
        mr.setSpacing(6)
        mr.addWidget(self.edit_context, 0)
        mr.addWidget(self.edit_max_tokens, 1)
        sheet.field("how", "Memory of earlier runs", memory_row)
        sheet.field("how", "", self.edit_workspaces.card)
        tools_head = QWidget(sheet)
        th = QHBoxLayout(tools_head)
        th.setContentsMargins(0, 0, 0, 0)
        th.setSpacing(6)
        self.edit_tools_icon = QLabel(tools_head)
        th.addWidget(self.edit_tools_icon, 0, Qt.AlignVCenter)
        th.addWidget(self.edit_tools_state, 1)
        sheet.field("tools", "", tools_head)
        sheet.field("tools", "", self.edit_tool_rows_host)
        sheet.field("tools", "", self.edit_tools)
        sheet.field("delivery", "", self.edit_email)
        sheet.field("delivery", "", self.edit_recipients)
        sheet.footer.addWidget(self.edit_cancel)
        sheet.footer.addWidget(self.edit_save)
        self.edit_save.setDefault(True)
        self.edit_box.hide()

        self.error_row = QWidget(self)
        er = QHBoxLayout(self.error_row)
        er.setContentsMargins(0, 0, 0, 0)
        self.error_label = _text_label("", "autoViewError", parent=self.error_row)
        er.addWidget(self.error_label, 1)
        self.retry_button = _button("Retry", "autoControl", parent=self.error_row, tooltip="Send the same request again (same command id)")
        self.retry_button.clicked.connect(self.retry_requested.emit)
        er.addWidget(self.retry_button, 0)
        self.error_row.hide()
        top.addWidget(self.error_row)

        self.notice_label = _text_label("", "autoViewNotice", parent=self)
        self.notice_label.hide()
        top.addWidget(self.notice_label)
        # A failed automation (it stopped, spec D): what happened, the gateway's own sentence, and
        # the Restart that fixes it (the kit's notice: `automation.resume`), always together.
        self.failed_row = QWidget(self)
        fr = QHBoxLayout(self.failed_row)
        fr.setContentsMargins(0, 0, 0, 0)
        self.failed_label = _text_label("", "autoFailed", parent=self.failed_row)
        fr.addWidget(self.failed_label, 1)
        failed_words = EDIT_WORDS["failed"]
        self.restart_button = _button(str(failed_words["restart"]), "autoPrimary", parent=self.failed_row, tooltip=str(failed_words["restart_hint"]))
        self.restart_button.setAccessibleDescription(str(failed_words["restart_hint"]))
        self.restart_button.clicked.connect(lambda _=False: self._on_restart())
        fr.addWidget(self.restart_button, 0, Qt.AlignBottom)
        self.restart_button.hide()
        self.failed_label.hide()
        self.failed_row.hide()
        top.addWidget(self.failed_row)
        self.paused_label = _text_label("", "autoAttention", parent=self)
        self.paused_label.hide()
        top.addWidget(self.paused_label)
        # Slim: "2 runs waiting for you".
        self.attention_label = _text_label("", "autoAttention", parent=self)
        self.attention_label.hide()
        top.addWidget(self.attention_label)
        # "Continued as a session on Oct 27" → that session (the gateway's
        # session list names the discussions of this automation).
        self.continued_label = QLabel("", self)
        self.continued_label.setObjectName("autoContinued")
        self.continued_label.setTextFormat(Qt.RichText)
        self.continued_label.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        self.continued_label.linkActivated.connect(self._open_continued)
        self.continued_label.hide()
        top.addWidget(self.continued_label)

        self.scroll = QScrollArea(self)
        self.scroll.setObjectName("autoScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_host = QWidget()
        self.list_host.setObjectName("autoList")
        self.list_layout = QVBoxLayout(self.list_host)
        # The chat's transcript: no margins, 8 px between turns.
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(8)
        self.list_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.list_host)
        self.scroll.viewport().installEventFilter(self)
        # The chat's jump buttons and gutter ("Go to the beginning" / "Go to the latest").
        self.jump = install_jump_buttons(self.scroll, self.list_layout)
        root.addWidget(self.scroll, 1)

        # Above the composer: which run the next message continues from, when
        # the person chose one ("Discuss here").
        self.selection_bar = QWidget(self)
        sb = QHBoxLayout(self.selection_bar)
        sb.setContentsMargins(4, 0, 4, 0)
        sb.setSpacing(6)
        self.selection_label = _text_label("", "autoSelection", parent=self.selection_bar)
        sb.addWidget(self.selection_label, 1)
        self.selection_clear = _button("Use the latest run", "autoLink", parent=self.selection_bar)
        self.selection_clear.clicked.connect(lambda _=False: self.select_discuss_run(None))
        sb.addWidget(self.selection_clear, 0)
        self.selection_bar.hide()
        root.addWidget(self.selection_bar)
        self.restyle()

    def restyle(self) -> None:
        self.setStyleSheet(automation_row_qss())
        self.edit_workspaces.restyle()
        for glyph, button in [(self.CONTROL_ICONS[c], b) for c, b in self.control_buttons.items()] + [
            ("chevron-left", self.back_button), ("ellipsis", self.more_button)
        ]:
            if self.pending is None or self.control_buttons.get(self.pending) is not button:
                button.setIcon(symbol_icon(glyph, color=THEME.text_secondary, size=15))

    # ------------------------------------------------------------ state

    @property
    def automation_id(self) -> str:
        return str(self.summary.get("automation_id") or "")

    def controls(self) -> Dict[str, Any]:
        return automation_controls(self.summary, busy=self.busy)

    def set_summary(self, summary: Mapping[str, Any]) -> None:
        """Re-render the header and controls. The chat pairs are rebuilt only
        when what they show changes (the discuss gate): a 60-s poll must not
        wipe an answer being typed."""
        incoming = dict(summary)
        if incoming == self.summary:
            return
        before = self.controls()["discuss"] if self.summary else None
        self.summary = incoming
        self._check_pending()
        self.title_label.set_full_text(str(summary.get("title") or "Automation"))
        trigger = summary.get("trigger") if isinstance(summary.get("trigger"), Mapping) else {}
        status_text, tone = status_chip(summary)
        self.status_chip.setText(status_text)
        self.status_chip.setProperty("tone", tone)
        current = current_run(summary)
        self.status_chip.setToolTip(f"Run {current.get('index')} is running." if current is not None else "")
        refresh_style(self.status_chip)
        chip, tip = schedule_chip(summary)
        self.schedule_chip.setText(chip)
        self.schedule_chip.setToolTip(tip)
        self.schedule_chip.setVisible(bool(chip))
        nxt, nxt_tip = next_run_chip(summary)
        self.next_chip.setText(nxt)
        self.next_chip.setToolTip(nxt_tip)
        self.next_chip.setVisible(bool(nxt))
        self.context_action.setText(context_mode_text(summary))
        lines = attention_lines(summary)
        self.attention_label.setText("\n".join(lines))
        self.attention_label.setVisible(bool(lines))
        failed = summary.get("status") == "failed"
        reason = summary.get("failed_reason")
        # Two lines, as the kit's notice: the words file's explain line ("… has not restarted by
        # itself. You can restart it now.") with the Restart button, on the button's own condition
        # (the kit's `automationControls().resume.enabled`), then the served `failed_reason` (a plain
        # fact: what happened and when) on its own line. Without Restart the served reason alone:
        # the explain line would promise a restart nobody can do.
        restartable = failed and automation_controls(summary)["resume"][0]
        failed_lines = [str(EDIT_WORDS["failed"]["explain"])] if restartable else []
        if isinstance(reason, str) and reason.strip():
            failed_lines.append(reason.strip())
        self.failed_label.setText("\n".join(failed_lines) if failed else "")
        self.failed_label.setVisible(failed and bool(failed_lines))
        self.restart_button.setVisible(restartable)
        self.failed_row.setVisible(failed and bool(failed_lines))
        # A paused automation says why when the gateway does (`paused_reason`: its flow is not
        # installed, an admin made its workflow unavailable), as served.
        paused = summary.get("paused_reason")
        paused_text = paused.strip() if summary.get("status") == "paused" and isinstance(paused, str) else ""
        self.paused_label.setText(paused_text)
        self.paused_label.setVisible(bool(paused_text))
        if not self.edit_box.isVisibleTo(self):  # never under the user's typing
            self.edit_title.setText(str(summary.get("title") or ""))
            config = trigger.get("config") if isinstance(trigger.get("config"), Mapping) else {}
            kind = schedule_kind_of(trigger)
            rule = calendar_when_from(config) if kind in CALENDAR_KINDS else None
            has_interval = (trigger.get("source_id") == "schedule" or is_email_trigger(trigger)) and isinstance(config.get("every"), str)
            every = config.get("every") if has_interval else None
            self.edit_every.setText(str(every or ""))
            # A calendar rule can become an interval: the field is offered once Repeat is chosen.
            self.edit_every.setEnabled(has_interval or kind is not None)
            self._edit_has_interval = has_interval
            self.edit_schedule_kind_base = kind
            self.edit_rule_base = rule
            self.edit_kind_field.setVisible(kind is not None)
            self.edit_no_schedule.setVisible(is_event_trigger(trigger) and not is_email_trigger(trigger))
            self.edit_calendar.blockSignals(True)
            self.edit_calendar_kind.blockSignals(True)
            self.edit_calendar_kind.setCurrentIndex(max(0, self.edit_calendar_kind.findData(kind or "every")))
            if rule is not None:
                self.edit_calendar.set_rule(rule)
            self.edit_calendar_kind.blockSignals(False)
            self.edit_calendar.blockSignals(False)
            self._sync_edit_kind(preview=False)
            self.edit_context.setCurrentIndex(1 if summary.get("context_mode") == "growing" else 0)
            self.edit_max_tokens.setValue(int(summary.get("growing_max_tokens", DEFAULT_GROWING_MAX_TOKENS)))
        self._apply_controls()
        if self.controls()["discuss"] != before:
            self._rebuild_pairs()
        self._revalidate_selection()
        self.target_changed.emit()

    def set_occurrences(self, rows: Sequence[Mapping[str, Any]], *, next_cursor: Optional[str], append: bool = False) -> None:
        incoming = [dict(r) for r in rows if isinstance(r, Mapping)]
        if not append and self.runs_loaded and incoming == self.occurrences and next_cursor == self.next_cursor:
            return
        if append:
            known = {r.get("run_id") for r in self.occurrences}
            self.occurrences.extend(r for r in incoming if r.get("run_id") not in known)
        else:
            self.occurrences = incoming
        live_waits = {
            (str(w.get("run_id") or row.get("run_id") or ""), str(w.get("wait_key") or ""))
            for row in self.occurrences for w in row.get("waits") or [] if isinstance(w, Mapping)
        }
        observed_runs = {str(row.get("run_id") or "") for row in self.occurrences}
        for key in tuple(self.pending_waits):
            # A first-page refresh says nothing about an older, off-page run.
            root = self._pending_wait_roots.get(key, key[0])
            if root in observed_runs and key not in live_waits:
                self.pending_waits.discard(key)
                self._pending_wait_roots.pop(key, None)
        self.next_cursor = next_cursor if isinstance(next_cursor, str) and next_cursor else None
        self.runs_loaded = True
        self._apply_controls()
        self._rebuild_pairs()
        self._revalidate_selection()
        self.target_changed.emit()

    def set_wait_pending(self, run_id: str, wait_key: str, pending: bool) -> None:
        key = (run_id, wait_key)
        if pending:
            self.pending_waits.add(key)
            root = next((str(row.get("run_id") or run_id) for row in self.occurrences
                         if any((str(w.get("run_id") or row.get("run_id") or ""), str(w.get("wait_key") or "")) == key
                                for w in row.get("waits") or [] if isinstance(w, Mapping))), run_id)
            self._pending_wait_roots[key] = root
        else:
            self.pending_waits.discard(key)
            self._pending_wait_roots.pop(key, None)
        self._apply_pending_waits()

    def _apply_pending_waits(self) -> None:
        for pair in self.pairs:
            for entry in pair.wait_inputs:
                pending = (entry["run_id"], entry["wait_key"]) in self.pending_waits
                entry["box"].setEnabled(not pending)
                approve = entry.get("approve")
                if approve is not None:
                    approve.setText("Answer pending…" if pending else "Approve")

    def set_busy(self, busy: bool) -> None:
        self.busy = bool(busy)
        self._apply_controls()

    def set_error(self, text: str, *, retry: bool = False) -> None:
        value = str(text or "").strip()
        self.error_label.setText(value)
        self.retry_button.setVisible(bool(retry))
        self.error_row.setVisible(bool(value))

    def set_notice(self, text: str) -> None:
        value = str(text or "").strip()
        self.notice_label.setText(value)
        self.notice_label.setVisible(bool(value))

    # ------------------------------------------- continuing as a session

    def discuss_target(self) -> Tuple[Optional[int], str]:
        """``(run index, reason)``: the run the composer's next message continues
        from — the one chosen with "Discuss here", else the LATEST run that can
        be discussed (a run in progress cannot) — or ``(None, why not)``."""
        if not self.summary or not self.runs_loaded:
            return None, "Loading runs…"
        enabled, reason = self.controls()["discuss"]
        if not enabled:
            return None, reason or "This automation cannot be continued as a session."
        views = [v for v in occurrence_views(self.occurrences) if v.can_discuss]
        indices = [int(v.row.get("index") or 0) for v in views]
        if self.discuss_from is not None and self.discuss_from in indices:
            return self.discuss_from, ""
        if not indices:
            return None, "No finished run to continue from yet."
        return max(indices), ""

    def _revalidate_selection(self) -> None:
        """A chosen run that can no longer be discussed (a refresh) is let go,
        visibly: the bar hides and the composer goes back to the latest run."""
        if self.discuss_from is None or not self.runs_loaded:
            return
        target, _reason = self.discuss_target()
        if target != self.discuss_from:
            self.discuss_from = None
            self.selection_bar.hide()

    def select_discuss_run(self, index: Optional[int]) -> None:
        """A run's "Discuss here" (``None`` = back to the latest run)."""
        self.discuss_from = int(index) if index else None
        target, _reason = self.discuss_target()
        chosen = self.discuss_from is not None and target == self.discuss_from
        self.selection_label.setText(f"Your next message continues from run {target}." if chosen else "")
        self.selection_bar.setVisible(chosen)
        self.discuss_selected.emit(int(target) if chosen else 0)

    def set_continued(self, sessions: Sequence[Mapping[str, Any]]) -> None:
        """The discussion sessions the gateway lists for this automation
        (newest first): "Continued as a session on Oct 27" links the newest."""
        self.continued = [dict(s) for s in sessions if isinstance(s, Mapping) and s.get("session_id")]
        if not self.continued:
            self.continued_label.clear()
            self.continued_label.hide()
            return
        newest = self.continued[0]
        text = continued_line(newest.get("created_at"), len(self.continued) - 1)
        color = THEME.accent_text
        self.continued_label.setText(
            f'<a href="session:0" style="color:{color}; text-decoration:none;">{html.escape(text)} →</a>'
        )
        self.continued_label.setToolTip("Open that session")
        self.continued_label.show()

    def _open_continued(self, href: str) -> None:
        try:
            position = int(str(href).split(":", 1)[1])
            session_id = str(self.continued[position].get("session_id") or "")
        except (IndexError, ValueError):
            return
        if session_id:
            self.session_requested.emit(session_id)

    # --------------------------------------------------------- rendering

    def _apply_active_switch(self, state: Optional[Dict[str, Any]]) -> None:
        switch = self.active_switch
        switch.blockSignals(True)
        switch.setChecked(self.summary.get("status") == "active")
        switch.blockSignals(False)
        if state is None:  # nothing loaded, or a command waiting for the gateway
            switch.set_busy(self.pending is not None)
            switch.set_unavailable(None if self.pending is not None else "Not loaded yet.")
            if self.pending is not None:
                switch.setToolTip(PENDING_TEXT.get(self.pending, "Waiting for the gateway…"))
            return
        switch.set_busy(False)
        enabled, reason = state["active"]
        switch.set_unavailable(None if enabled else reason, short=active_short_reason(self.summary, reason))

    def _apply_controls(self) -> None:
        # Restart: one command at a time, like every control (disabled while one is in flight).
        self.restart_button.setEnabled(bool(self.summary) and self.pending is None and not self.busy)
        if not self.summary:
            self._apply_active_switch(None)
            for button in self.control_buttons.values():
                button.setEnabled(False)
            return
        if self.pending is not None:
            self._apply_active_switch(None)
            for control, button in self.control_buttons.items():
                button.setEnabled(False)
                button.setToolTip(PENDING_TEXT[self.pending] if control == self.pending else "Waiting for the gateway…")
            return
        state = self.controls()
        self._apply_active_switch(state)
        labels = dict(self.CONTROL_LABELS)
        for control, button in self.control_buttons.items():
            enabled, reason = state[control]
            button.setEnabled(bool(enabled))
            # The label first (the button is an icon), what the control does
            # (the kit's hint, with the next scheduled time for Run now); a
            # disabled control first says why.
            hint = control_hint(control, self.summary)
            button.setToolTip(f"{labels[control]}\n{hint}" if enabled else f"{labels[control]}: {reason}\n{hint}")
            button.setAccessibleDescription(hint)

    def _rebuild_pairs(self) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.pairs = []
        discuss_enabled, discuss_reason = self.controls()["discuss"] if self.summary else (False, "")
        views = occurrence_views(self.occurrences)
        if self.next_cursor:
            more = _button("Load older runs", "autoSmall", parent=self.list_host)
            more.clicked.connect(self.load_more_requested.emit)
            self.load_more_button = more
            self.list_layout.addWidget(more, 0, Qt.AlignHCenter)
        else:
            self.load_more_button = None
        if not views:
            self.list_layout.addWidget(_text_label("No run yet.", "autoViewNotice", parent=self.list_host))
        for view in views:
            pair = OccurrencePair(
                view,
                discuss_enabled=discuss_enabled,
                discuss_reason=discuss_reason,
                render_turn=self._render_turn,
                bubble_width=self._bubble_width,
                viewport_width=self.list_width(),
                is_new=int(view.row.get("index") or 0) in self.new_indices,
                is_failure=int(view.row.get("index") or 0) in self.new_failures,
                parent=self.list_host,
            )
            pair.discuss_here.connect(self.select_discuss_run)
            pair.wait_answered.connect(self.wait_answered.emit)
            self.list_layout.addWidget(pair)
            self.pairs.append(pair)
        self._apply_pending_waits()
        self._apply_live()
        if getattr(self, "_focus_until", 0.0):
            from PyQt5.QtCore import QTimer

            QTimer.singleShot(0, self._apply_attention_focus)  # the outline follows a rebuild

    # ------------------------------------------------------ the live line

    def set_live(self, current: Optional[Mapping[str, Any]]) -> None:
        """The detail's ``current_occurrence`` (None: no run in progress)."""
        self.live_current = copy.deepcopy(dict(current)) if isinstance(current, Mapping) else None
        self._apply_live()

    def live_pair(self) -> Optional[OccurrencePair]:
        """The run in progress among the shown runs: by its run id, else (admitted: no run yet) its index."""
        current = self.live_current
        if not current:
            return None
        run_id = str(current.get("run_id") or "")
        for pair in self.pairs:
            if run_id and str(pair.view.row.get("run_id") or "") == run_id:
                return pair
        index = current.get("index")
        return next((p for p in self.pairs if not run_id and p.index == index), None)

    def tick_live(self, now: Optional[Any] = None) -> None:
        """The elapsed time moves on the client (every second); nothing else is re-read."""
        self._apply_live(now)

    def _apply_live(self, now: Optional[Any] = None) -> None:
        target = self.live_pair()
        text = live_line(self.live_current, now) if target is not None else ""
        for pair in self.pairs:
            pair.set_live(text if pair is target else "")

    # ------------------------------------------------- where the view opens

    def scroll_to_newest_start(self) -> bool:
        """Open on the newest run: its START (the system line) at the top of the list, after the
        rebuilt pairs are laid out. False when there is no run."""
        from PyQt5.QtCore import QTimer

        import time as _time

        if not self.pairs:
            return False
        bar = self.scroll.verticalScrollBar()
        placed: List[int] = []
        deadline = _time.monotonic() + 1.0

        def _show_top(*_args: Any) -> None:
            # The cards settle their heights over a few layout passes after the palette has its
            # size: placed again while the opening settles (one second), unless the person
            # scrolled meanwhile — the decision is the opening's, never a later refresh's.
            if _time.monotonic() > deadline or not self.pairs or (placed and bar.value() != placed[-1]):
                try:
                    bar.rangeChanged.disconnect(_show_top)
                except (TypeError, RuntimeError):
                    pass
                return
            pair = self.pairs[-1]  # found again: the runs may have been rebuilt meanwhile
            host = self.scroll.widget()
            try:
                self._flush_layout()
                y = pair.mapTo(host, QPoint(0, 0)).y() if host is not None else pair.y()
            except RuntimeError:  # rebuilt meanwhile
                return
            bar.setValue(max(0, int(y) - 12))
            placed.append(bar.value())

        bar.rangeChanged.connect(_show_top)
        QTimer.singleShot(0, _show_top)
        QTimer.singleShot(150, _show_top)
        QTimer.singleShot(1050, _show_top)  # disconnects
        return True

    def _flush_layout(self) -> None:
        """The rows laid out and the scroll range updated NOW (both are otherwise posted events)."""
        from PyQt5.QtCore import QCoreApplication

        self.list_layout.activate()
        host = self.scroll.widget()
        if host is not None:
            QCoreApplication.sendPostedEvents(host, QEvent.LayoutRequest)
        QCoreApplication.sendPostedEvents(self.scroll, QEvent.LayoutRequest)

    def append_older(self, rows: Sequence[Mapping[str, Any]], *, next_cursor: Optional[str]) -> None:
        """"Load older runs": the older runs go above, and what the person is looking at stays in
        place (the offset grows by the height added above it)."""
        from PyQt5.QtCore import QTimer

        bar = self.scroll.verticalScrollBar()
        viewport = self.scroll.viewport()
        self._flush_layout()
        # The run at the top of the view and where it is: found again after the rebuild.
        anchor: Optional[Tuple[int, int]] = None
        for pair in self.pairs:
            y = pair.mapTo(viewport, QPoint(0, 0)).y()
            if y + pair.height() > 0:
                anchor = (pair.index, y)
                break
        self.set_occurrences(rows, next_cursor=next_cursor, append=True)
        if anchor is None:
            return

        def _restore() -> None:
            again = next((p for p in self.pairs if p.index == anchor[0]), None)
            if again is None:
                return
            try:
                self._flush_layout()
                y = again.mapTo(viewport, QPoint(0, 0)).y()
            except RuntimeError:  # rebuilt meanwhile
                return
            bar.setValue(bar.value() + (y - anchor[1]))

        _restore()
        QTimer.singleShot(0, _restore)
        QTimer.singleShot(150, _restore)

    def list_width(self) -> int:
        """The width the turns are laid out in: the list's viewport less the
        jump buttons' gutter, as the chat sizes its bubbles."""
        return thread_width(self.scroll.viewport().width() or self.width())

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (Qt API)
        # The bubbles follow the list's own width (the viewport is sized after
        # this frame, and pairs built before the first layout start narrow).
        if obj is self.scroll.viewport() and event.type() == QEvent.Resize:
            self._fit_turns()
        return super().eventFilter(obj, event)

    def _fit_turns(self) -> None:
        width = self.list_width()
        for pair in self.pairs:
            pair.fit(width)

    def set_new_runs(self, indices: Iterable[int], failures: Iterable[int] = ()) -> None:
        """The runs whose results the person has not seen yet (attention items);
        ``failures``: those of them that failed (marked "New failure")."""
        self.new_indices = {int(i) for i in indices if str(i).strip().lstrip("-").isdigit()}
        self.new_failures = {int(i) for i in failures if str(i).strip().lstrip("-").isdigit()}
        for pair in self.pairs:
            pair.is_new = pair.index in self.new_indices
            pair.new_badge.setText("New failure" if pair.index in self.new_failures else "New result")
            pair.new_badge.setVisible(pair.is_new)

    def attention_widget(self, run_id: str = "") -> Optional[QWidget]:
        """What the attention badge opens on: the run's waiting card (``run_id``), else the first
        unresolved wait (the oldest waiting run), else the first unseen result."""
        waiting = [(pair, entry) for pair in self.pairs for entry in pair.wait_inputs if entry.get("box") is not None]
        if run_id:
            for pair, entry in waiting:
                if entry.get("run_id") == run_id:
                    return pair.note or entry["box"]
        if waiting:
            pair, entry = waiting[0]
            return pair.note or entry["box"]
        return self.first_new_pair()

    def scroll_to_attention(self, run_id: str = "", *, flash_ms: int = 2600) -> bool:
        """Scroll the item that needs the person into view and outline it for a moment
        (operator 2026-10-29: the badge opened the automation at its top, the approval card out of
        view). The item is found again at each step: the runs may be rebuilt meanwhile (a detail
        read, a refresh), and the outline follows them. False when nothing waits and nothing is new."""
        import time as _time

        from PyQt5.QtCore import QTimer

        if self.attention_widget(run_id) is None:
            return False
        self._focus_run = run_id
        self._focus_until = _time.monotonic() + flash_ms / 1000.0
        QTimer.singleShot(0, self._apply_attention_focus)
        QTimer.singleShot(150, self._apply_attention_focus)  # once the palette has its size
        QTimer.singleShot(int(flash_ms) + 50, self._apply_attention_focus)  # the outline goes
        return True

    def _apply_attention_focus(self) -> None:
        import time as _time

        active = _time.monotonic() < float(getattr(self, "_focus_until", 0.0) or 0.0)
        target = self.attention_widget(str(getattr(self, "_focus_run", "") or "")) if active else None
        for pair in self.pairs:
            for widget in (pair, pair.note):
                if widget is None:
                    continue
                # `focus` is QWidget's own (read-only) property: a dynamic one of that name never sets.
                value = "true" if widget is target else ""
                try:
                    if (widget.property("attentionFocus") or "") != value:
                        widget.setProperty("attentionFocus", value)
                        widget.style().unpolish(widget)
                        widget.style().polish(widget)
                except RuntimeError:  # rebuilt meanwhile
                    continue
        if target is not None:
            # Its top in view (as for a new result), the card read from its first line.
            host = self.scroll.widget()
            try:
                y = target.mapTo(host, QPoint(0, 0)).y() if host is not None else target.y()
            except RuntimeError:
                return
            self.scroll.verticalScrollBar().setValue(max(0, int(y) - 12))

    def first_new_pair(self) -> Optional["OccurrencePair"]:
        return next((pair for pair in self.pairs if pair.is_new), None)

    def scroll_to_first_new(self) -> bool:
        """Open on the oldest unseen result (its top in view); False when none is listed."""
        from PyQt5.QtCore import QTimer

        pair = self.first_new_pair()
        if pair is None:
            return False
        def _show_top() -> None:
            host = self.scroll.widget()
            try:
                y = pair.mapTo(host, QPoint(0, 0)).y() if host is not None else pair.y()
            except RuntimeError:  # rebuilt meanwhile
                return
            self.scroll.verticalScrollBar().setValue(max(0, int(y) - 12))

        QTimer.singleShot(0, _show_top)
        return True

    # ------------------------------------------------------------ actions

    def _on_active_clicked(self) -> None:
        # The click already flipped the QCheckBox; the switch shows the
        # gateway's state until it confirms, so put it back and send the
        # transition the kit's activeToggleCommand names.
        self._apply_controls()
        if not self.summary or not self.controls()["active"][0]:
            return
        self._on_control(active_toggle_command(self.summary))

    def _on_control(self, control: str) -> None:
        if control == "revise":
            self.archive_confirm.hide()
            self.edit_box.setVisible(not self.edit_box.isVisibleTo(self))
            if self.edit_box.isVisibleTo(self):
                self.edit_box.heading.setText(f"Edit · {self.summary.get('title') or 'automation'}" if self.summary else "Edit automation")
                self.edit_modes = None
                self.edit_modes_base = None
                self._rebuild_tool_rows()
                self.edit_target = None
                self.edit_definition = None
                self.edit_model.hide()  # shown with this automation's model once its definition is read
                self.edit_flow_missing.hide()
                self.edit_email.setEnabled(False)
                self.edit_workflow.setEnabled(False)
                self.edit_tools.setEnabled(False)
                self.edit_requested.emit()
                self._preview_edit_rule()
            return
        if control == "archive":
            self.edit_box.hide()
            self.archive_confirm.show()
            return
        if self.pending is not None:
            return  # one command at a time; the buttons are disabled anyway
        self.begin_pending(control)
        self.control_requested.emit(control)

    def _on_restart(self) -> None:
        """The stopped automation's Restart (the kit's notice action): `automation.resume`, once;
        once the gateway has it running again the view says "Back on. Next run: …"."""
        # Only a stopped (failed) automation the gateway lets restart: the condition that shows the
        # button (a paused one is turned back on with its switch; an archived one never resumes).
        if self.pending is not None or not self.summary or self.summary.get("status") != "failed":
            return
        if not automation_controls(self.summary, busy=self.busy)["resume"][0]:
            return
        self._restarting = True
        self._on_control("resume")

    def _confirm_archive(self) -> None:
        self.archive_confirm.hide()
        if self.pending is not None:
            return
        self.begin_pending("archive")
        self.control_requested.emit("archive")

    def _copy_id(self) -> None:
        """The overflow menu's "Copy automation id" (support detail, ADR 0043)."""
        from PyQt5.QtWidgets import QApplication

        if self.automation_id:
            QApplication.clipboard().setText(self.automation_id)
            self.set_notice("Automation id copied.")

    def _show_workspaces(self) -> None:
        """"Workspaces…": the gateway's dry-run summary for the stored payload."""
        from PyQt5.QtWidgets import QDialogButtonBox

        dialog = QDialog(self)
        dialog.setWindowTitle("Workspaces")
        dialog.setStyleSheet(dialog_stylesheet())
        layout = QVBoxLayout(dialog)
        layout.addWidget(_text_label("Workspaces", "dialogTitle", parent=dialog))
        layout.addWidget(_text_label(self.workspaces_text or "Not loaded yet.", "dialogSubtitle", parent=dialog))
        buttons = QDialogButtonBox(QDialogButtonBox.Close, dialog)
        buttons.rejected.connect(dialog.reject)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        dialog.setMinimumWidth(360)
        self.workspaces_dialog = dialog
        dialog.open()

    # ---------------------------------------------------------- pending

    PENDING_TIMEOUT_MS = 30_000

    def begin_pending(self, control: str) -> None:
        """The clicked control shows a loader, every control is disabled and
        the notice says what is happening in words (ADR 0039) until the
        gateway's state confirms the command (or it fails)."""
        from PyQt5.QtCore import QTimer

        self.pending = control
        self._pending_before = dict(self.summary)
        self._pending_token += 1
        token = self._pending_token
        button = self.control_buttons.get(control)  # pause/resume: the Active switch (busy)
        if button is not None:
            button.setIcon(symbol_icon("loader", color=THEME.accent_text, size=15))
        self.set_notice(PENDING_TEXT[control])
        self._apply_controls()
        # Owned by the view: it dies with the view, never fires into a deleted one.
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: self._expire_pending(token))
        timer.timeout.connect(timer.deleteLater)
        timer.start(self.PENDING_TIMEOUT_MS)

    def end_pending(self, error: str = "", *, confirmed: bool = False) -> None:
        """Back to the normal controls: ``confirmed`` by the gateway's state, or failed (``error``,
        or the caller sets it)."""
        if self.pending is None:
            return
        button = self.control_buttons.get(self.pending)
        if button is not None:
            button.setIcon(symbol_icon(self.CONTROL_ICONS[self.pending], color=THEME.text_secondary, size=15))
        if self.notice_label.text() == PENDING_TEXT[self.pending]:
            self.set_notice("")
        self.pending = None
        self._pending_before = {}
        restarted = self._restarting
        self._restarting = False
        self._apply_controls()
        if error:
            self.set_error(error)
        elif restarted and confirmed:
            self.set_notice(restarted_notice(self.summary))

    def _expire_pending(self, token: int) -> None:
        if self.pending is not None and token == self._pending_token:
            self.end_pending("The gateway has not confirmed the change yet; it may still be applying it. Refresh or try again.")

    def _check_pending(self) -> None:
        if self.pending is not None and self.summary and command_confirmed(self.pending, self._pending_before, self.summary):
            self.end_pending(confirmed=True)

    def _edit_kind(self) -> Optional[str]:
        """The schedule kind chosen in Edit (None: this automation's kind is not edited here)."""
        if self.edit_schedule_kind_base is None:
            return None
        return str(self.edit_calendar_kind.currentData())

    def _sync_edit_kind(self, *, preview: bool = True) -> None:
        """Repeat shows the interval, a calendar kind its rule and the gateway's line."""
        kind = self._edit_kind()
        calendar = kind in CALENDAR_KINDS
        if calendar:
            self.edit_calendar.set_kind(str(kind))
        self.edit_every_field.setVisible(kind == "every" or (kind is None and bool(getattr(self, "_edit_has_interval", False))))
        self.edit_calendar_host.setVisible(calendar)
        if preview:
            self._preview_edit_rule()

    def _edit_rule_trigger(self) -> Optional[Dict[str, Any]]:
        """The edited calendar rule as the gateway will store it (schedule@2; the binding's time
        zone and limits kept, never its start_at / anchor)."""
        trigger = self.summary.get("trigger") if isinstance(self.summary.get("trigger"), Mapping) else {}
        rule, errors = calendar_config(self.edit_calendar.when())
        if errors:
            return None
        rules_keep = {k: v for k, v in (trigger.get("config") or {}).items() if k in ("time_zone", "count", "until")}
        rule.update(rules_keep)
        return {"source_id": "schedule", "source_version": SCHEDULE_VERSION, "config": rule}

    def _preview_edit_rule(self) -> None:
        if self._edit_kind() not in CALENDAR_KINDS:
            return
        self.edit_served.request(self._edit_rule_trigger(), incomplete=" ".join(calendar_config(self.edit_calendar.when())[1]))

    def edit_changes(self) -> Tuple[Optional[Dict[str, Any]], List[str]]:
        """The whole PATCH the sheet holds (`revise_changes`, the one pure function), or errors."""
        loaded = self.edit_target is not None
        kind = self._edit_kind()
        # The interval field is read only for the interval kind (or a kind Edit does not change):
        # hidden behind a calendar kind, whatever it holds is not part of the form.
        every = self.edit_every.text().strip() if self.edit_every.isEnabled() and kind in (None, "every") else None
        return revise_changes(
            self.summary,
            title=self.edit_title.text(),
            every=every or None,
            context=str(self.edit_context.currentData()),
            growing_max_tokens=self.edit_max_tokens.value(),
            definition=self.edit_definition,
            notify_email=self.edit_email.isChecked() if self.edit_definition is not None else None,
            email_recipients=("self", "") if self.edit_recipients.text().strip() == "self" else ("list", self.edit_recipients.text()),
            calendar=self.edit_calendar.when() if kind in CALENDAR_KINDS else None,
            schedule_kind=kind,
            prompt=self.edit_prompt.toPlainText() if loaded and getattr(self, "edit_prompt_base", None) is not None else None,
            tool_modes=self.edit_modes if loaded else None,
            tools=self.edit_tools.selection if loaded else UNCHANGED,
            model=self.edit_model.value() if loaded and self.edit_model.chosen else None,
            retarget=self.edit_workflow.currentData() if loaded and self.edit_workflow.retargeted() else None,
            workspace=self.edit_workspaces.value if loaded else UNCHANGED,
        )

    def _save_edit(self) -> None:
        changes, errors = self.edit_changes()
        if errors:
            self.set_error(" ".join(errors))
            return
        self.edit_box.hide()
        if changes:
            self.revise_requested.emit(changes)

    def set_edit_definition(self, detail: Mapping[str, Any], inventory: Mapping[str, Any]) -> None:
        definition = detail.get("definition") or {}
        self.edit_definition = copy.deepcopy(definition)
        self.edit_target = copy.deepcopy(definition.get("target") or {})
        self.edit_workspace_base = automation_workspace(definition)
        self.edit_workspaces.value = workspace_payload(self.edit_workspace_base)
        self.set_workflow_detail(detail)
        self.edit_tools.configure(inventory if self.edit_target else {}, _target_tools(self.edit_target))
        names = [str(item.get("name")) for item in (inventory or {}).get("items") or [] if isinstance(item, Mapping) and item.get("name")]
        self.edit_modes = automation_tool_modes(definition, names) if self.edit_target else None
        self.edit_modes_base = dict(self.edit_modes) if self.edit_modes is not None else None
        self.edit_tools.modes = dict(self.edit_modes) if self.edit_modes is not None else None
        self.edit_tools._label()
        self._rebuild_tool_rows()
        data = self.edit_target.get("input_data") if isinstance(self.edit_target.get("input_data"), Mapping) else {}
        self.edit_prompt_base = str(data.get("prompt") or "") if isinstance(data.get("prompt"), str) else None
        self.edit_prompt.setPlainText(self.edit_prompt_base or "")
        self.edit_prompt.setEnabled(self.edit_prompt_base is not None)
        self.edit_workflow.missing = self.summary.get("flow_missing") is True
        self.edit_workflow.set_workflows([], self.edit_target)
        self._sync_flow_missing()
        # The Model field exists only when the host gives it the gateway's catalogs (spec E: a
        # section whose options the host does not pass is absent; the palette always does).
        offered = self.edit_model.source is not None
        self.edit_model.setVisible(offered)
        if offered:
            self.edit_model.load(automation_model_from(data))
        notify = definition.get("notify") or {}
        self.edit_email.setEnabled(True)
        self.edit_email.setChecked("email" in (notify.get("channels") or []))
        self.edit_recipients.setText(", ".join(notify.get("recipients") or ["self"]))

    def _sync_flow_missing(self) -> None:
        """The "not installed" sentence stays until another workflow is chosen (Save refuses it)."""
        self.edit_flow_missing.setVisible(bool(self.edit_workflow.missing) and not self.edit_workflow.retargeted())

    def _set_edit_modes(self, modes: Mapping[str, str]) -> None:
        """The full tools dialog saved: its modes replace the editor's (nothing is stored yet)."""
        self.edit_modes = {str(k): str(v) for k, v in modes.items()}
        self._rebuild_tool_rows()

    def _on_tool_mode(self, name: str, mode: str) -> None:
        if self.edit_modes is None:
            return
        self.edit_modes[name] = mode
        self.edit_tools.modes = dict(self.edit_modes)
        self.edit_tools.selection = sorted(n for n, m in self.edit_modes.items() if m != "off")
        self._sync_tools_state()

    def _sync_tools_state(self) -> None:
        modes = self.edit_modes
        if modes is None:
            self.edit_tools_state.setText("The workflow's own tools" if self.edit_target is None else "Loading the tools…")
            self.edit_tools_icon.clear()
            return
        line = tool_approval_line(modes)
        self.edit_tools_state.setText(line)
        asking = any(mode == "ask" for mode in modes.values())
        self.edit_tools_icon.setPixmap(symbol_icon("hand" if asking else "zap", color=THEME.text_secondary, size=14).pixmap(14, 14))
        self.edit_tools_icon.setToolTip("Some tools wait for your approval" if asking else "Every tool runs without asking")

    def _rebuild_tool_rows(self) -> None:
        """One row per tool the automation offers: its name and the Off / Ask / Auto icons."""
        while self.edit_tool_rows.count():
            item = self.edit_tool_rows.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self.edit_tool_controls = {}
        for name in sorted(n for n, m in (self.edit_modes or {}).items() if m != "off"):
            row = QWidget(self.edit_tool_rows_host)
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(8)
            label = QLabel(name, row)
            label.setObjectName("autoToolName")
            line.addWidget(label, 1)
            control = tool_mode_control(self.edit_modes[name], name=name, parent=row)
            control.changed.connect(lambda value, n=name: self._on_tool_mode(n, value))
            line.addWidget(control, 0)
            self.edit_tool_rows.addWidget(row)
            self.edit_tool_controls[name] = control
        self._sync_tools_state()

    def set_preview_provider(self, provider: Optional[PreviewProvider]) -> None:
        """The gateway's schedule-preview (the Edit form's calendar line)."""
        self.edit_served.provider = provider

    def set_workspaces_summary(self, summary: str) -> None:
        """The overflow menu's "Workspaces…": the gateway's dry run for the
        stored payload ("Workspaces: <summary>"; empty = not known yet)."""
        self.workspaces_text = workspaces_line(summary) if summary else ""
        self.workspaces_action.setEnabled(bool(self.workspaces_text))
        self.workspaces_action.setToolTip(self.workspaces_text)

    def reset_details(self) -> None:
        """A newly opened automation: its ⋯ details are being read (ADR 0039)."""
        self.workflow_text = ""
        self.workflow_action.setText("Workflow: loading…")
        self.model_text = ""
        self.model_action.setVisible(False)
        self.set_workspaces_summary("")

    def set_workflow_detail(self, detail: Optional[Mapping[str, Any]]) -> None:
        """The overflow menu's "Workflow: basic-agent 0.0.5" (no flow digest) and the Model row;
        ``None`` = the detail could not be read."""
        if detail is None:
            self.workflow_text = ""
            self.workflow_action.setText("Workflow: could not be read")
            self.model_text = ""
            self.model_action.setVisible(False)
            return
        self.workflow_text = workflow_text(detail)
        self.workflow_action.setText(self.workflow_text or "Workflow: not reported")
        definition = detail.get("definition") if isinstance(detail.get("definition"), Mapping) else {}
        target = definition.get("target") if isinstance(definition.get("target"), Mapping) else None
        # A definition without a target says nothing about its model: no row rather than a guess.
        self.model_text = (
            f"{EDIT_WORDS['edit']['fields']['model']}: {automation_model_words(automation_model_from(target.get('input_data')))}"
            if target is not None else ""
        )
        self.model_action.setText(self.model_text)
        self.model_action.setVisible(bool(self.model_text))


# ------------------------------------------- calendar "When" (round 16)

# (trigger, done(ok, answer_or_exc)) — the gateway's schedule-preview, off the GUI thread.
PreviewProvider = Callable[[Dict[str, Any], Callable[[bool, Any], None]], None]


def _day_chip_text(day: str, checked: bool) -> str:
    # A state-showing toggle: ON carries a check mark (the non-colour cue), as the kit's chip.
    label = str(SCHEDULE_TEXT["days"][day])
    return f"\u2713 {label}" if checked else label


class CalendarRuleEditor(QWidget):
    """The calendar part of "When" (the kit's ``AfCalendarRuleFields``): Weekly
    day chips (checkable, state-showing), Monthly "on day" 1–31 / last, and the
    time of day. The kind is set by the host (``set_kind``); ``changed`` fires on
    every edit."""

    changed = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.kind = "daily"
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(4)
        self.days_host = QWidget(self)
        days_col = QVBoxLayout(self.days_host)
        days_col.setContentsMargins(0, 0, 0, 0)
        days_col.setSpacing(2)
        days_col.addWidget(_text_label(str(SCHEDULE_TEXT["days_legend"]), "autoViewMeta", parent=self.days_host))
        days = QHBoxLayout()
        days.setContentsMargins(0, 0, 0, 0)
        days.setSpacing(4)
        days_col.addLayout(days)
        self.day_chips: Dict[str, QPushButton] = {}
        for d in CALENDAR_DAYS:
            chip = QPushButton(_day_chip_text(d, d == "mon"), self.days_host)
            chip.setObjectName("autoDayChip")
            chip.setCheckable(True)
            chip.setChecked(d == "mon")
            chip.setAccessibleName(str(SCHEDULE_TEXT["days"][d]))
            chip.toggled.connect(lambda on, day=d: self._chip_toggled(day, on))
            days.addWidget(chip)
            self.day_chips[d] = chip
        days.addStretch(1)
        col.addWidget(self.days_host)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.day_label = _text_label(str(SCHEDULE_TEXT["day_label"]), "autoViewMeta", parent=self)
        self.day_label.setWordWrap(False)
        self.month_day = QComboBox(self)
        self.month_day.setObjectName("autoInput")
        for n in range(1, 32):
            self.month_day.addItem(str(n), n)
        self.month_day.addItem(str(SCHEDULE_TEXT["last_day"]), "last")
        self.month_day.setAccessibleName(str(SCHEDULE_TEXT["day_label"]))
        self.month_day.currentIndexChanged.connect(lambda *_: self.changed.emit())
        at_label = _text_label(str(SCHEDULE_TEXT["at_label"]), "autoViewMeta", parent=self)
        at_label.setWordWrap(False)
        self.time_edit = QTimeEdit(QTime(8, 0), self)
        self.time_edit.setObjectName("autoInput")
        self.time_edit.setDisplayFormat("HH:mm")
        self.time_edit.setAccessibleName(str(SCHEDULE_TEXT["time_label"]))
        self.time_edit.timeChanged.connect(lambda *_: self.changed.emit())
        for w in (self.day_label, self.month_day, at_label, self.time_edit):
            row.addWidget(w)
        row.addStretch(1)
        col.addLayout(row)
        self.set_kind("daily")

    def _chip_toggled(self, day: str, on: bool) -> None:
        chip = self.day_chips[day]
        chip.setText(_day_chip_text(day, on))
        self.changed.emit()

    def set_kind(self, kind: str) -> None:
        if kind not in CALENDAR_KINDS:
            raise ValueError(f"CalendarRuleEditor shows daily / weekly / monthly, not {kind!r}")
        # The days, the month day and the time are ONE state kept across kind switches
        # (as the kit's): Weekly → Monthly → Weekly keeps the picked days, an emptied
        # set stays empty. A new editor starts on Monday.
        self.kind = kind
        self.days_host.setVisible(kind == "weekly")
        self.day_label.setVisible(kind == "monthly")
        self.month_day.setVisible(kind == "monthly")
        self.changed.emit()

    def set_rule(self, when: ScheduleWhen) -> None:
        """Prefill from a stored rule (``calendar_when_from``); fields the rule does not
        carry keep their defaults (Monday, day 1), as the kit's state."""
        self.blockSignals(True)
        try:
            if when.kind == "weekly":
                for d, chip in self.day_chips.items():
                    chip.setChecked(d in tuple(when.days or ()))
            if when.kind == "monthly":
                idx = self.month_day.findData(when.day)
                if idx >= 0:
                    self.month_day.setCurrentIndex(idx)
            t = QTime.fromString(str(when.at or ""), "HH:mm")
            if t.isValid():
                self.time_edit.setTime(t)
        finally:
            self.blockSignals(False)
        self.set_kind(when.kind)

    def when(self) -> ScheduleWhen:
        at = self.time_edit.time().toString("HH:mm")
        if self.kind == "weekly":
            return ScheduleWhen("weekly", at=at, days=tuple(d for d in CALENDAR_DAYS if self.day_chips[d].isChecked()))
        if self.kind == "monthly":
            return ScheduleWhen("monthly", at=at, day=self.month_day.currentData())
        return ScheduleWhen("daily", at=at)


class ServedScheduleLine(QWidget):
    """The gateway's line under "When" (the kit's ``AfServedSchedule``): the
    time-zone line with the kit tooltip (and, for a new automation, the
    "Change in preferences" link), then the preview's ``first_run_sentence``
    verbatim; "Checking the schedule…" while asking; the gateway's sentence on a
    refusal. It asks through ``provider`` — debounced, the latest request wins."""

    open_preferences_requested = pyqtSignal()

    DEBOUNCE_MS = 250

    def __init__(self, *, whose: str = "account", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.whose = whose
        self.provider: Optional[PreviewProvider] = None
        self._seq = 0
        self._pending: Optional[Dict[str, Any]] = None
        self.answer: Optional[Dict[str, Any]] = None
        col = QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        tz_row = QHBoxLayout()
        tz_row.setContentsMargins(0, 0, 0, 0)
        tz_row.setSpacing(6)
        self.tz_label = _text_label("", "autoViewMeta", parent=self)
        self.tz_label.setToolTip(str(SCHEDULE_TEXT["time_zone_hint"]))
        self.tz_label.setFocusPolicy(Qt.TabFocus)
        self.tz_link = QPushButton(str(SCHEDULE_TEXT["time_zone_change"]), self)
        self.tz_link.setObjectName("autoLink")
        self.tz_link.setFlat(True)
        self.tz_link.setCursor(Qt.PointingHandCursor)
        self.tz_link.setToolTip(str(SCHEDULE_TEXT["time_zone_change_hint"]))
        self.tz_link.clicked.connect(self.open_preferences_requested.emit)
        tz_row.addWidget(self.tz_label, 1)
        tz_row.addWidget(self.tz_link, 0, Qt.AlignTop)
        self.tz_host = QWidget(self)
        self.tz_host.setLayout(tz_row)
        self.tz_host.hide()
        col.addWidget(self.tz_host)
        self.sentence = _text_label("", "autoViewMeta", parent=self)
        col.addWidget(self.sentence)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(self.DEBOUNCE_MS)
        self._timer.timeout.connect(self.flush)

    def request(self, trigger: Optional[Dict[str, Any]], *, incomplete: str = "", show_zone: bool = True) -> None:
        """Describe ``trigger`` (None = incomplete: show ``incomplete`` or the kit's line).
        ``show_zone`` False = no time-zone line (a Repeat interval is UTC)."""
        self.show_zone = show_zone
        self._seq += 1
        self.answer = None
        self.tz_host.hide()
        if trigger is None:
            self._pending = None
            self._timer.stop()
            self.sentence.setObjectName("autoViewMeta")
            self.sentence.setText(incomplete or str(SCHEDULE_TEXT["incomplete"]))
            refresh_style(self.sentence)
            return
        self._pending = copy.deepcopy(trigger)
        self.sentence.setObjectName("autoViewMeta")
        self.sentence.setText(str(SCHEDULE_TEXT["describing"]))
        refresh_style(self.sentence)
        self._timer.start()

    def flush(self) -> None:
        """Send the pending request now (the debounce timer, or a test)."""
        self._timer.stop()
        trigger, self._pending = self._pending, None
        if trigger is None:
            return
        if self.provider is None:
            raise RuntimeError("ServedScheduleLine has no schedule-preview provider (R16.1 seam): the host must set one.")
        mine = self._seq
        self.provider(trigger, lambda ok, value: self._answered(mine, ok, value))

    def _answered(self, seq: int, ok: bool, value: Any) -> None:
        if seq != self._seq:
            return  # a newer request superseded this one
        if not ok:
            self.sentence.setObjectName("autoViewError")
            # The gateway's own sentence (the create's 422 message), verbatim.
            message = value.message if isinstance(value, AutomationApiError) and value.message else AutomationsHub.error_text(value)
            self.sentence.setText(message)
            refresh_style(self.sentence)
            return
        answer = value if isinstance(value, Mapping) else {}
        self.answer = dict(answer)
        zone = str(answer.get("time_zone") or "")
        self.tz_label.setText(time_zone_line(zone, self.whose))
        self.tz_link.setVisible(self.whose == "account")
        self.tz_host.setVisible(bool(zone) and getattr(self, "show_zone", True))
        self.sentence.setObjectName("autoViewMeta")
        self.sentence.setText(str(answer.get("first_run_sentence") or ""))
        refresh_style(self.sentence)


# ------------------------------------------------------ schedule sheet


class ScheduleSheet(QDialog):
    """"Schedule this conversation…": WHAT (workflow + task), WHEN (fixed UTC
    interval, once, or when an email arrives), CONTEXT (Independent /
    Growing), TOOLS, WORKSPACES (the run-level chooser), EMAIL (Email result,
    allowed recipients). Every section is visible (no disclosure).

    The email options are offered only once ``set_email_status`` received a
    usable ``GET /me/email``; until then (and when it is not usable) they are
    disabled under "Connect a mailbox first — open My email", and nothing
    email-shaped is sent."""

    submitted = pyqtSignal(object)  # the POST /automations body
    open_my_email_requested = pyqtSignal()
    # "Change in preferences" (the time-zone line): the host opens the settings page
    # where the account's default workflow and time zone live.
    open_preferences_requested = pyqtSignal()

    def __init__(
        self,
        *,
        target: Optional[Mapping[str, Any]],
        target_label: str,
        prompt: str,
        preview: PreviewProvider,
        parent: Optional[QWidget] = None,
    ) -> None:
        """``preview`` = the gateway's schedule-preview (required: every schedule kind's
        line under "When" is the gateway's sentence)."""
        super().__init__(parent)
        self.setObjectName("scheduleSheet")
        self.setWindowTitle("Schedule this conversation")
        self.setModal(False)
        self.setStyleSheet(dialog_stylesheet() + automation_row_qss())
        self.target = dict(target) if target else None
        # One id per submit action; kept only for a retry after a failure the
        # gateway never answered (see `submit_failed`).
        self.request_id = uuid.uuid4().hex
        self.schedule_available: Optional[bool] = None

        # The fields scroll inside a height capped to the screen (a 13" laptop
        # has ~800-900 px); the preview, the error and Cancel / Schedule stay
        # in a fixed footer, always visible.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(8)
        self.form_scroll = QScrollArea(self)
        self.form_scroll.setObjectName("autoScroll")
        self.form_scroll.setWidgetResizable(True)
        self.form_scroll.setFrameShape(QFrame.NoFrame)
        self.form_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.form_body = QWidget()
        self.form_body.setObjectName("autoList")
        root = QVBoxLayout(self.form_body)
        root.setContentsMargins(0, 0, 6, 0)
        root.setSpacing(8)
        self.form_scroll.setWidget(self.form_body)
        outer.addWidget(self.form_scroll, 1)

        root.addWidget(_text_label("What", "autoViewTitle", parent=self))
        root.addWidget(_text_label("Workflow", "autoViewMeta", parent=self))
        self.workflow_picker = AutomationWorkflowCombo(self)
        self.workflow_picker.set_workflows([], self.target or {})
        self.workflow_picker.setToolTip("Choose the workflow for this automation")
        root.addWidget(self.workflow_picker)
        # The kit's AfScheduleDialog wording (Code / Observer): Task, Title.
        root.addWidget(_text_label("Task", "autoViewMeta", parent=self))
        self.prompt_edit = QPlainTextEdit(self)
        self.prompt_edit.setObjectName("autoInput")
        self.prompt_edit.setPlainText(str(prompt or ""))
        self.prompt_edit.setPlaceholderText("e.g. Check the price of ACME shares and notify me if it moved more than 2%.")
        self.prompt_edit.setAccessibleName("Task")
        self.prompt_edit.setMinimumHeight(70)
        root.addWidget(self.prompt_edit)
        root.addWidget(_text_label("Title", "autoViewMeta", parent=self))
        self.title_edit = QLineEdit(self)
        self.title_edit.setObjectName("autoInput")
        self.title_edit.setMaxLength(120)
        self.title_edit.setPlaceholderText("Defaults to the task's first line")
        self.title_edit.setAccessibleName("Title")
        root.addWidget(self.title_edit)

        # When (round 16, the kit's AfScheduleDialog wording byte for byte): Repeat ·
        # Daily · Weekly · Monthly · Once at… · When an email arrives. Repeat keeps
        # its presets and the fixed-interval UTC sentence; the others are worded by
        # the gateway (schedule-preview) in the account's time zone.
        root.addWidget(_text_label(str(SCHEDULE_TEXT["legend"]), "autoViewTitle", parent=self))
        # Two rows of three, so the six kinds fit a narrow sheet without clipping.
        kinds = QGridLayout()
        kinds.setContentsMargins(0, 0, 0, 0)
        kinds.setHorizontalSpacing(10)
        kinds.setVerticalSpacing(2)
        self.kind_group = QButtonGroup(self)
        self.kind_buttons: Dict[str, QRadioButton] = {}
        for position, (kind, text) in enumerate((
            ("every", SCHEDULE_TEXT["kind_every"]),
            ("daily", SCHEDULE_TEXT["kind_daily"]),
            ("weekly", SCHEDULE_TEXT["kind_weekly"]),
            ("monthly", SCHEDULE_TEXT["kind_monthly"]),
            ("once", SCHEDULE_TEXT["kind_once"]),
            ("email", EMAIL_TEXT["trigger_label"]),
        )):
            button = QRadioButton(str(text), self)
            button.setObjectName(f"autoKind_{kind}")
            self.kind_group.addButton(button)
            button.toggled.connect(lambda on, _k=kind: on and self._sync_when())
            kinds.addWidget(button, position // 3, position % 3)
            self.kind_buttons[kind] = button
        kinds.setColumnStretch(3, 1)
        self.kinds_host = QWidget(self)
        self.kinds_host.setLayout(kinds)
        root.addWidget(self.kinds_host)
        self.kind_buttons["every"].setChecked(True)
        self.preset_combo = QComboBox(self)
        self.preset_combo.setObjectName("autoInput")
        for label, when in SCHEDULE_PRESETS:
            self.preset_combo.addItem(label, when)
        self.preset_combo.addItem("every N…", "custom")
        self.preset_combo.setCurrentIndex(3)  # every 8 hours
        self.preset_combo.currentIndexChanged.connect(self._sync_when)
        root.addWidget(self.preset_combo)
        self.calendar = CalendarRuleEditor(self)
        self.calendar.changed.connect(self._update_preview)
        root.addWidget(self.calendar)
        custom = QHBoxLayout()
        self.custom_amount = QSpinBox(self)
        self.custom_amount.setObjectName("autoInput")
        self.custom_amount.setRange(1, 10_000)
        self.custom_amount.setValue(2)
        self.custom_unit = QComboBox(self)
        self.custom_unit.setObjectName("autoInput")
        for label, unit in (("minutes", "m"), ("hours", "h"), ("days", "d")):
            self.custom_unit.addItem(label, unit)
        self.custom_unit.setCurrentIndex(1)
        custom.addWidget(self.custom_amount)
        custom.addWidget(self.custom_unit)
        custom.addStretch(1)
        self.custom_host = QWidget(self)
        self.custom_host.setLayout(custom)
        root.addWidget(self.custom_host)
        self.at_edit = QLineEdit(self)
        self.at_edit.setObjectName("autoInput")
        self.at_edit.setPlaceholderText("First run / run once at YYYY-MM-DD HH:MM (UTC); empty = now")
        root.addWidget(self.at_edit)
        # The gateway's line for Once / Daily / Weekly / Monthly (time zone + first run),
        # last in "When" as the kit's preview line.
        self.served_line = ServedScheduleLine(whose="account", parent=self)
        self.served_line.provider = preview
        self.served_line.open_preferences_requested.connect(self.open_preferences_requested.emit)
        root.addWidget(self.served_line)
        # "Stop after this many runs" / "Stop at (UTC)" (kit wording; Repeat only).
        self.stop_host = QWidget(self)
        stop = QVBoxLayout(self.stop_host)
        stop.setContentsMargins(0, 0, 0, 0)
        stop.setSpacing(4)
        count_row = QHBoxLayout()
        count_label = _text_label("Stop after this many runs", "autoViewMeta", parent=self.stop_host)
        count_label.setWordWrap(False)
        count_row.addWidget(count_label)
        self.count_edit = QLineEdit(self.stop_host)
        self.count_edit.setObjectName("autoInput")
        self.count_edit.setPlaceholderText("never")
        self.count_edit.setAccessibleName("Stop after this many runs")
        self.count_edit.setMaximumWidth(120)
        count_row.addWidget(self.count_edit)
        count_row.addStretch(1)
        stop.addLayout(count_row)
        self.until_edit = QLineEdit(self.stop_host)
        self.until_edit.setObjectName("autoInput")
        self.until_edit.setPlaceholderText("Stop at YYYY-MM-DD HH:MM (UTC); empty = never")
        self.until_edit.setAccessibleName("Stop at (UTC)")
        stop.addWidget(self.until_edit)
        root.addWidget(self.stop_host)
        self._build_email_trigger(root)

        root.addWidget(_text_label("Context", "autoViewTitle", parent=self))
        self.independent = QRadioButton("Independent — each run starts fresh", self)
        self.growing = QRadioButton("Growing — each run sees the previous runs", self)
        self.independent.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.independent)
        group.addButton(self.growing)
        root.addWidget(self.independent)
        root.addWidget(self.growing)
        self.growing_max_tokens = QSpinBox(self)
        self.growing_max_tokens.setObjectName("autoInput")
        self.growing_max_tokens.setRange(1, 2_147_483_647)
        self.growing_max_tokens.setValue(DEFAULT_GROWING_MAX_TOKENS)
        self.growing_max_tokens.setPrefix("Max growing context (tokens): ")
        self.growing_max_tokens.setAccessibleName("Max growing context (tokens)")
        self.growing_max_tokens.setToolTip(GROWING_CONTEXT_HELP)
        self.growing_max_tokens.setVisible(False)
        self.growing.toggled.connect(self.growing_max_tokens.setVisible)
        root.addWidget(self.growing_max_tokens)

        root.addWidget(_text_label("Tools", "autoViewTitle", parent=self))
        self.tool_picker = AutomationToolsButton(self)
        self.tool_picker.configure({}, _target_tools(self.target or {}))
        root.addWidget(self.tool_picker)
        self.tools_auto = QRadioButton("Run without asking", self)
        self.tools_ask = QRadioButton("Ask me before each tool call (the run waits for you)", self)
        self.tools_auto.setChecked(True)
        tools_group = QButtonGroup(self)
        tools_group.addButton(self.tools_auto)
        tools_group.addButton(self.tools_ask)
        root.addWidget(self.tools_auto)
        root.addWidget(self.tools_ask)
        # The consent line (auto) or the approval hint (ask), as in the kit.
        self.tools_consent = _text_label(TOOL_APPROVAL_CONSENT + ".", "autoViewMeta", parent=self)
        root.addWidget(self.tools_consent)
        self.tools_auto.toggled.connect(self._sync_tool_consent)
        self.untrusted_label = _text_label(EMAIL_TEXT["untrusted_hint"], "autoViewMeta", parent=self)
        root.addWidget(self.untrusted_label)

        # Workspaces (R13.2): visible, after Tools (as the kit dialog in Code /
        # Observer); the value rides the create body (target.input_data.workspace).
        self.workspaces = RunWorkspaces(self)
        root.addWidget(self.workspaces.card)

        self._build_email_options(root)

        root.addStretch(1)
        self.preview_label = _text_label("", "autoViewMeta", parent=self)
        outer.addWidget(self.preview_label)
        self.error_label = _text_label("", "autoViewError", parent=self)
        self.error_label.hide()
        outer.addWidget(self.error_label)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = _button("Cancel", "autoControl", parent=self)
        self.cancel_button.clicked.connect(self.close)
        self.submit_button = _button("Create automation", "autoPrimary", parent=self)
        self.submit_button.clicked.connect(self._submit)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.submit_button)
        outer.addLayout(buttons)
        for signal in (
            self.prompt_edit.textChanged, self.at_edit.textChanged, self.custom_amount.valueChanged, self.custom_unit.currentIndexChanged,
            self.email_every_amount.valueChanged, self.email_every_unit.currentIndexChanged, self.email_max_batch.valueChanged,
            self.email_from_in.textChanged, self.email_from_domain_in.textChanged, self.email_to_in.textChanged,
            self.email_subject.textChanged, self.email_has_attachment.currentIndexChanged,
            self.notify_email.toggled, self.recipients_list.toggled, self.recipients_edit.textChanged,
            self.count_edit.textChanged, self.until_edit.textChanged,
        ):
            signal.connect(self._update_preview)
        self.email_status: Optional[Dict[str, Any]] = None
        self.email_trigger_available: Optional[bool] = None
        self.set_email_status(None)
        self._sync_when()

    # --------------------------------------------------------------- email

    def _build_email_trigger(self, root: QVBoxLayout) -> None:
        """"When an email arrives": interval (1 hour by default, never under
        60 s — the rule is stated), max batch, typed filters."""
        self.email_box = QWidget(self)
        box = QVBoxLayout(self.email_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(6)
        every = QHBoxLayout()
        every.addWidget(_text_label(EMAIL_TEXT["every_label"], "autoViewMeta", parent=self.email_box))
        self.email_every_amount = QSpinBox(self.email_box)
        self.email_every_amount.setObjectName("autoInput")
        self.email_every_amount.setRange(1, 10_000)
        self.email_every_amount.setValue(1)
        self.email_every_unit = QComboBox(self.email_box)
        self.email_every_unit.setObjectName("autoInput")
        for label, unit in (("minutes", "m"), ("hours", "h"), ("days", "d")):
            self.email_every_unit.addItem(label, unit)
        self.email_every_unit.setCurrentIndex(1)
        every.addWidget(self.email_every_amount)
        every.addWidget(self.email_every_unit)
        every.addStretch(1)
        box.addLayout(every)
        self.email_rule = _text_label(EMAIL_TEXT["interval_rule"], "autoViewMeta", parent=self.email_box)
        box.addWidget(self.email_rule)
        batch = QHBoxLayout()
        batch.addWidget(_text_label(EMAIL_TEXT["max_batch_label"], "autoViewMeta", parent=self.email_box))
        self.email_max_batch = QSpinBox(self.email_box)
        self.email_max_batch.setObjectName("autoInput")
        self.email_max_batch.setRange(1, EMAIL_MAX_BATCH)
        self.email_max_batch.setValue(EMAIL_DEFAULT_MAX_BATCH)
        batch.addWidget(self.email_max_batch)
        batch.addStretch(1)
        box.addLayout(batch)
        box.addWidget(_text_label(EMAIL_TEXT["max_batch_hint"], "autoViewMeta", parent=self.email_box))
        box.addWidget(_text_label(EMAIL_TEXT["filters_legend"], "autoViewTitle", parent=self.email_box))

        def line(key: str) -> QLineEdit:
            edit = QLineEdit(self.email_box)
            edit.setObjectName("autoInput")
            edit.setPlaceholderText(EMAIL_TEXT[key])
            edit.setToolTip(EMAIL_TEXT[key])
            box.addWidget(edit)
            return edit

        self.email_from_in = line("from_in")
        self.email_from_domain_in = line("from_domain_in")
        self.email_to_in = line("to_in")
        self.email_subject = line("subject_contains")
        self.email_subject.setMaxLength(200)
        attach = QHBoxLayout()
        attach.addWidget(_text_label(EMAIL_TEXT["has_attachment"], "autoViewMeta", parent=self.email_box))
        self.email_has_attachment = QComboBox(self.email_box)
        self.email_has_attachment.setObjectName("autoInput")
        for value in ("any", "yes", "no"):
            self.email_has_attachment.addItem(EMAIL_TEXT[f"has_attachment_{value}"], value)
        attach.addWidget(self.email_has_attachment)
        attach.addStretch(1)
        box.addLayout(attach)
        box.addWidget(_text_label(EMAIL_TEXT["list_hint"], "autoViewMeta", parent=self.email_box))
        root.addWidget(self.email_box)

    def _build_email_options(self, root: QVBoxLayout) -> None:
        root.addWidget(_text_label("Mailbox", "autoViewTitle", parent=self))
        full, link = EMAIL_TEXT["not_set_up"], EMAIL_TEXT["open_my_email"]
        lead = full[: len(full) - len(link)] if full.endswith(link) else f"{full} "
        self._email_notice_parts = (lead, link)
        self.email_notice = QLabel("", self)
        self.email_notice.setObjectName("autoViewNotice")
        self.email_notice.setTextFormat(Qt.RichText)
        self.email_notice.setWordWrap(True)
        self.email_notice.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        self.email_notice.linkActivated.connect(lambda _href: self.open_my_email_requested.emit())
        self._render_email_notice()
        root.addWidget(self.email_notice)
        # A switch labelled by the feature; it sets this form's state and the
        # sheet's one primary action (Schedule) saves it.
        self.notify_email = AfSwitch(EMAIL_TEXT["notify_label"], self)
        self.notify_email.set_hint(EMAIL_TEXT["notify_hint"])
        root.addWidget(self.notify_email)
        root.addWidget(_text_label(EMAIL_TEXT["notify_hint"] + " Turn on Email result to choose yourself or other email addresses.", "autoViewMeta", parent=self))
        self.recipients_container = QWidget(self)
        recipients_layout = QVBoxLayout(self.recipients_container)
        recipients_layout.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.recipients_container)
        recipients_layout.addWidget(_text_label(EMAIL_TEXT["recipients_legend"], "autoViewMeta", parent=self))
        self.recipients_self = QRadioButton(EMAIL_TEXT["recipients_self"], self)
        self.recipients_list = QRadioButton(EMAIL_TEXT["recipients_list"], self)
        self.recipients_self.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.recipients_self)
        group.addButton(self.recipients_list)
        self._recipients_group = group
        recipients_layout.addWidget(self.recipients_self)
        recipients_layout.addWidget(self.recipients_list)
        self.recipients_edit = QLineEdit(self)
        self.recipients_edit.setObjectName("autoInput")
        self.recipients_edit.setPlaceholderText("colleague@example.com")
        recipients_layout.addWidget(self.recipients_edit)
        recipients_layout.addWidget(_text_label(EMAIL_TEXT["recipients_hint"], "autoViewMeta", parent=self))

    def _render_email_notice(self) -> None:
        # The link in the theme's accent (Qt's default link blue is unreadable on the dark themes).
        lead, link = self._email_notice_parts
        self.email_notice.setText(
            f'{html.escape(lead, quote=False)}<a href="my-email" style="color: {THEME.accent_text};">{html.escape(link, quote=False)}</a>'
        )

    def set_email_status(self, status: Optional[Mapping[str, Any]]) -> None:
        """``GET /me/email`` (None = unknown or the call failed = not set up)."""
        self.email_status = dict(status) if isinstance(status, Mapping) else None
        usable = email_usable(self.email_status)
        cause = ""
        if isinstance(self.email_status, Mapping) and isinstance(self.email_status.get("admin_disabled"), Mapping):
            cause = str(self.email_status["admin_disabled"].get("cause") or "")
        self.email_notice.setToolTip(cause)
        self.email_notice.setVisible(not usable)
        # Unavailable (still focusable, reason on hover), never a dead checkbox.
        self.notify_email.set_unavailable(None if usable else NOTIFY_UNAVAILABLE_REASON)
        for widget in (self.recipients_self, self.recipients_list):
            widget.setEnabled(usable)
        self._apply_email_gate()

    def _apply_email_gate(self) -> None:
        offered = self.email_is_usable() and self.email_trigger_available is True
        item = self.kind_buttons["email"]
        item.setEnabled(offered)
        item.setToolTip("" if offered or not self.email_is_usable() else "This gateway does not offer the email.received@1 trigger source.")
        if not offered and self.kind() == "email":
            self.set_kind("every")
        self._sync_recipients()
        self._update_preview()

    def email_is_usable(self) -> bool:
        return email_usable(self.email_status)

    def _sync_recipients(self) -> None:
        self.recipients_container.setVisible(self.notify_email.isChecked())
        self.recipients_edit.setEnabled(self.email_is_usable() and self.recipients_list.isChecked())

    def email_form(self) -> EmailTriggerForm:
        return EmailTriggerForm(
            uses_model=True,
            every_amount=int(self.email_every_amount.value()),
            every_unit=str(self.email_every_unit.currentData()),
            max_batch=int(self.email_max_batch.value()),
            from_in=self.email_from_in.text(),
            from_domain_in=self.email_from_domain_in.text(),
            to_in=self.email_to_in.text(),
            subject_contains=self.email_subject.text(),
            has_attachment=str(self.email_has_attachment.currentData()),
        )

    def restyle(self) -> None:
        self.setStyleSheet(dialog_stylesheet() + automation_row_qss())
        self.workspaces.restyle()
        self._render_email_notice()

    # The tallest the sheet may be: a 13" laptop's usable height, or less on a smaller screen.
    MAX_HEIGHT = 900

    def height_cap(self) -> int:
        screen = self.screen() if hasattr(self, "screen") else None
        available = screen.availableGeometry().height() if screen is not None else self.MAX_HEIGHT
        return max(360, min(self.MAX_HEIGHT, available - 48))

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt API)
        """The whole form when it fits, else the height cap (the fields scroll)."""
        margins = self.layout().contentsMargins()
        body = self.form_body.sizeHint()
        footer = sum(
            w.sizeHint().height() + self.layout().spacing()
            for w in (self.preview_label, self.error_label, self.submit_button)
            if w.isVisibleTo(self) or w is self.submit_button
        )
        width = max(body.width() + margins.left() + margins.right() + self.form_scroll.verticalScrollBar().sizeHint().width(), 460)
        height = body.height() + footer + margins.top() + margins.bottom() + self.layout().spacing()
        return QSize(width, min(height, self.height_cap()))

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        # Qt's own first sizing stops at 2/3 of the screen; use the cap instead.
        if not getattr(self, "_sized_once", False):
            self._sized_once = True
            self.resize(self.sizeHint())
        super().showEvent(event)

    def set_trigger_sources(self, items: Sequence[Mapping[str, Any]]) -> None:
        """``schedule@2`` (what this sheet writes, round 16) must be offered by the
        gateway, else nothing can be scheduled."""
        available = any(
            isinstance(i, Mapping) and i.get("id") == "schedule" and i.get("version") == 2 and i.get("available") is True
            for i in items
        )
        self.schedule_available = available
        # `email.received@1` is offered only when the gateway lists it (and the account is usable).
        self.email_trigger_available = any(
            isinstance(i, Mapping) and i.get("id") == "email.received" and i.get("version") == 1 and i.get("available") is True
            for i in items
        )
        if not available:
            self.set_error("This gateway does not offer the schedule@2 trigger source.")
        self._apply_email_gate()

    def set_error(self, text: str) -> None:
        value = str(text or "").strip()
        self.error_label.setText(value)
        self.error_label.setVisible(bool(value))

    def kind(self) -> str:
        """The checked "When" kind: every | daily | weekly | monthly | once | email."""
        return next((k for k, b in self.kind_buttons.items() if b.isChecked()), "every")

    def set_kind(self, kind: str) -> None:
        self.kind_buttons[kind].setChecked(True)

    def when(self) -> ScheduleWhen:
        kind = self.kind()
        if kind == "email":
            return SCHEDULE_PRESETS[3][1]  # unused: the email trigger ignores `when`
        if kind == "once":
            return ScheduleWhen("once", at=self.at_edit.text().strip())
        if kind in CALENDAR_KINDS:
            return self.calendar.when()
        data = self.preset_combo.currentData()
        if data == "custom":
            return ScheduleWhen("every", int(self.custom_amount.value()), str(self.custom_unit.currentData()))
        return data

    def _sync_when(self) -> None:
        if not hasattr(self, "email_status"):
            return  # still building
        self.setMaximumHeight(self.height_cap())
        kind = self.kind()
        data = self.preset_combo.currentData()
        self.preset_combo.setVisible(kind == "every")
        self.custom_host.setVisible(kind == "every" and data == "custom")
        if kind in CALENDAR_KINDS:
            self.calendar.set_kind(kind)
        self.calendar.setVisible(kind in CALENDAR_KINDS)
        self.email_box.setVisible(kind == "email")
        self.untrusted_label.setVisible(kind == "email")
        self.at_edit.setVisible(kind in ("every", "once"))
        self.stop_host.setVisible(kind == "every" or kind in CALENDAR_KINDS)
        self.served_line.setVisible(is_served_preview_kind(kind))
        self.at_edit.setPlaceholderText(
            f"{SCHEDULE_TEXT['once_label']} YYYY-MM-DD HH:MM" if kind == "once" else "First run at YYYY-MM-DD HH:MM (UTC); empty = now"
        )
        self._update_preview()

    def build_body(self):
        when = self.when()
        target = self.target
        if self.workflow_picker.retargeted():
            target = {**self.workflow_picker.currentData(), "input_data": _retarget_input((self.target or {}).get("input_data") or {})}
        return build_create_request(
            prompt=self.prompt_edit.toPlainText(),
            when=when,
            context="growing" if self.growing.isChecked() else "independent",
            growing_max_tokens=self.growing_max_tokens.value(),
            target=self._with_workspaces(_with_target_tools(target, self.tool_picker.selection)) if target else None,
            request_id=self.request_id,
            title=self.title_edit.text(),
            start_at=self.at_edit.text().strip() if self.kind() == "every" else "",
            **(self._stop_fields() if self._repeats() else {}),
            tool_approval="ask" if self.tools_ask.isChecked() else "auto",
            # Nothing email-shaped without a usable account.
            **(
                {
                    "trigger": "email" if self.kind() == "email" and self.email_trigger_available is True else "schedule",
                    "email": self.email_form(),
                    "notify_email": self.notify_email.isChecked(),
                    "email_recipients": ("list" if self.recipients_list.isChecked() else "self", self.recipients_edit.text()),
                }
                if self.email_is_usable()
                else {}
            ),
        )

    def _with_workspaces(self, target: Dict[str, Any]) -> Dict[str, Any]:
        """The target with the Workspaces section's value (absent = "Use my default")."""
        return {**target, "input_data": with_workspace(target.get("input_data") or {}, self.workspaces.value)}

    def _repeats(self) -> bool:
        """Repeat and the calendar rules carry max runs / stop at."""
        return self.kind() not in ("once", "email")

    def _stop_fields(self) -> Dict[str, Any]:
        """``count`` / ``until`` for a repeating schedule (empty = not sent)."""
        out: Dict[str, Any] = {"until": self.until_edit.text().strip()}
        text = self.count_edit.text().strip()
        if text:
            out["count"] = int(text) if text.isdigit() else -1  # -1: refused with the field's sentence
        return out

    def _stop_fields_checked(self) -> Dict[str, Any]:
        """The limits a Repeat or calendar rule's preview carries (count / until), when set."""
        if self.kind() != "every" and self.kind() not in CALENDAR_KINDS:
            return {}
        out = self._stop_fields()
        return {k: v for k, v in out.items() if v not in ("", None)}

    def _sync_tool_consent(self, *_args: Any) -> None:
        auto = self.tools_auto.isChecked()
        self.tools_consent.setText(TOOL_APPROVAL_CONSENT + "." if auto else TOOL_APPROVAL_ASK_HINT)

    def _update_preview(self) -> None:
        if not hasattr(self, "email_status"):
            return  # still building
        self._sync_recipients()
        body, errors = self.build_body()
        kind = self.kind()
        if is_served_preview_kind(kind):
            # Every schedule kind: the GATEWAY's sentence (schedule-preview), Repeat included;
            # the zone line only for the kinds that run in the account's zone. The footer
            # line only carries what still blocks the form.
            limits = self._stop_fields_checked()
            if kind == "every":
                limits["start_at"] = self.at_edit.text().strip()
            trigger, rule_errors = schedule_trigger(self.when(), **limits)
            self.served_line.request(trigger, incomplete=" ".join(rule_errors), show_zone=shows_account_zone(kind))
            self.preview_label.setText("" if body is not None else " ".join(e for e in errors if e not in rule_errors))
        elif body is not None and body["trigger"]["source_id"] != "schedule":
            self.preview_label.setText(trigger_summary(body["trigger"]))
        else:
            self.preview_label.setText(" ".join(errors))
        self.submit_button.setEnabled(body is not None and self.schedule_available is not False)

    def _submit(self) -> None:
        body, errors = self.build_body()
        if body is None:
            self.set_error(" ".join(errors))
            return
        self.set_error("")
        self.submit_button.setEnabled(False)
        self.submitted.emit(body)

    def submit_failed(self, text: str, *, reuse_id: bool) -> None:
        """``reuse_id`` = the gateway never answered, so the next submit is a
        retry of the same request; otherwise it is a new request."""
        if not reuse_id:
            self.request_id = uuid.uuid4().hex
        self.set_error(text)
        self.submit_button.setEnabled(True)
        self._update_preview()


# ------------------------------------------------------------------ the hub


class AutomationsHub(QObject):
    """Every automation call, off the GUI thread; the state the palette shows.

    ``client_factory`` returns an :class:`AutomationsClient` for the current
    gateway connection; ``available`` says whether the gateway advertises the
    Automations API (capabilities ``contracts.common.automations.available``)
    and raises when that cannot be read. ``notify(title, body)`` shows a tray
    notification.
    ``synchronous=True`` runs calls inline (tests).
    """

    summaries_changed = pyqtSignal(object)
    _finished = pyqtSignal(object, object)

    def __init__(
        self,
        *,
        client_factory: Callable[[], AutomationsClient],
        available: Callable[[], bool],
        notify: Callable[[str, str], None],
        ledger: NotificationLedger,
        parent: Optional[QObject] = None,
        notify_notice: Optional[Callable[[Any], None]] = None,
    ) -> None:
        super().__init__(parent)
        self._client_factory = client_factory
        self._available = available
        self._notify = notify
        # When given, it receives each AttentionNotice instead (the palette
        # decides with the event stream whether another device showed it).
        self._notify_notice = notify_notice
        self.ledger = ledger
        self.synchronous = False
        self.summaries: List[Dict[str, Any]] = []
        # The archived ones (`GET /automations?status=archived`): the default listing leaves
        # them out; the switcher draws them under its own "Archived · N" section.
        self.archived: List[Dict[str, Any]] = []
        # The gateway's count of paused automations (`paused_automations_count`); None when it
        # serves none (an older gateway: the switcher draws today's list).
        self.paused_count: Optional[int] = None
        # The gateway's `failed_automations_count` (spec A); None when it serves none.
        self.failed_count: Optional[int] = None
        # None = not asked yet; False = the gateway has no Automations API.
        self.available: Optional[bool] = None
        self.error = ""
        self._polling = False
        self._poll_again = False
        self._retry: Optional[Callable[[], None]] = None
        self._finished.connect(self._deliver)

    # ------------------------------------------------------------ plumbing

    def _submit(self, work: Callable[[], Any], done: Callable[[bool, Any], None]) -> None:
        if self.synchronous:
            try:
                result = (True, work())
            except Exception as exc:  # noqa: BLE001 - handed to `done`
                result = (False, exc)
            done(*result)
            return

        def _run() -> None:
            try:
                outcome = (True, work())
            except Exception as exc:  # noqa: BLE001
                outcome = (False, exc)
            try:
                self._finished.emit(done, outcome)
            except RuntimeError:
                return  # the hub was destroyed (quit mid-call)

        threading.Thread(target=_run, name="automations", daemon=True).start()

    def _deliver(self, done: Any, outcome: Any) -> None:
        ok, value = outcome
        done(ok, value)

    @staticmethod
    def error_text(exc: Any) -> str:
        if isinstance(exc, AutomationApiError):
            return api_error_text(exc.reason_code, exc.message)
        return f"{type(exc).__name__}: {exc}"

    @property
    def unread(self) -> int:
        return attention_total(self.summaries)

    def summary(self, automation_id: str) -> Optional[Dict[str, Any]]:
        for s in self.summaries:
            if s.get("automation_id") == automation_id:
                return s
        return None

    def titles(self) -> Dict[str, str]:
        return {str(s.get("automation_id")): str(s.get("title") or "") for s in self.summaries}

    # --------------------------------------------------------------- poll

    def poll(self, *, on_done: Optional[Callable[[], None]] = None) -> None:
        """Fetch every summary (full pages) + the unseen attention pages, then
        notify what is new. One poll at a time."""
        if self._polling:
            # A poll is in flight: run another right after it (a command result
            # must not wait for the next interval to show its confirmed state).
            self._poll_again = True
            return
        self._polling = True
        self._poll_again = False

        def work():
            if not self._available():
                return None  # not advertised: no Automations surface at all
            client = self._client_factory()
            listed, counts = client.list_all_counted()
            summaries = group_by_automation(listed)
            try:
                archived: Optional[List[Mapping[str, Any]]] = [
                    s for s in group_by_automation(client.list_all(status="archived")) if s.get("status") == "archived"
                ]
            except Exception:  # noqa: BLE001 - the Archived section keeps its last rows; the list still lands
                archived = None
            self._read_trigger_names(client, summaries)
            pages: Dict[str, List[Dict[str, Any]]] = {}
            for summary in summaries:
                attention = summary.get("attention") if isinstance(summary.get("attention"), Mapping) else {}
                if int(attention.get("unseen_count") or 0) > 0:
                    pages[str(summary["automation_id"])] = self._attention_all(client, str(summary["automation_id"]))
            return summaries, pages, archived, counts.get("paused"), counts.get("failed")

        def done(ok: bool, value: Any) -> None:
            self._polling = False
            if ok and value is None:
                self.available = False
                self.error = ""
                self.summaries = []
                self.archived = []
                self.paused_count = None
                self.failed_count = None
            elif ok:
                summaries, pages, archived, self.paused_count, self.failed_count = value
                self.available = True
                self.error = ""
                self.summaries = [dict(s) for s in summaries]
                if archived is not None:
                    self.archived = [dict(s) for s in archived]
                notices = new_attention_notices(self.summaries, pages, self.ledger)
                for notice in notices:
                    if self._notify_notice is not None:
                        self._notify_notice(notice)
                    else:
                        self._notify(notice.title, notice.body or notice.title)
                self.ledger.add(n.key for n in notices)
            else:
                self.error = self.error_text(value)
            self.summaries_changed.emit(list(self.summaries))
            if on_done is not None:
                on_done()
            if self._poll_again:
                self._poll_again = False
                self.poll()

        self._submit(work, done)

    @staticmethod
    def _read_trigger_names(client: AutomationsClient, summaries: List[Mapping[str, Any]]) -> None:
        """The names a trigger is said with (a feed's or a webhook's label, a mailbox's address),
        read only when a row needs them and the gateway did not serve its ``trigger_text``."""
        needs = set()
        for s in summaries:
            if isinstance(s.get("trigger_text"), str) and s.get("trigger_text"):
                continue
            source = (s.get("trigger") or {}).get("source_id") if isinstance(s.get("trigger"), Mapping) else None
            if source in ("feed.item", "webhook.received"):
                needs.add("connections")
            elif source == "email.received":
                needs.add("mailboxes")
        if "connections" in needs:
            try:
                rows = client.trigger_connections().get("connections") or []
                set_trigger_names(connections={str(r.get("connection_id")): str(r.get("label") or "") for r in rows if isinstance(r, Mapping)})
            except Exception:  # noqa: BLE001 - the words fall back to "the feed" / "its web address"
                pass
        if "mailboxes" in needs:
            try:
                rows = client.my_mailboxes().get("items") or []
                set_trigger_names(mailboxes={str(r.get("account_id")): str(r.get("address") or "") for r in rows if isinstance(r, Mapping)})
            except Exception:  # noqa: BLE001 - "When mail arrives in your mailbox"
                pass

    @staticmethod
    def _attention_all(client: AutomationsClient, automation_id: str) -> List[Dict[str, Any]]:
        items: List[Dict[str, Any]] = []
        cursor: Optional[str] = None
        seen = set()
        for _ in range(50):
            page = client.attention(automation_id, cursor=cursor)
            items.extend(i for i in (page.get("items") or []) if isinstance(i, dict))
            nxt = page.get("next_cursor")
            if not isinstance(nxt, str) or not nxt or nxt in seen:
                break
            seen.add(nxt)
            cursor = nxt
        return items

    # ---------------------------------------------------------- one automation

    def load_occurrences(self, automation_id: str, done: Callable[[bool, Any], None], *, cursor: Optional[str] = None) -> None:
        self._submit(lambda: self._client_factory().occurrences(automation_id, cursor=cursor), done)

    def mark_seen(self, summary: Mapping[str, Any], done: Optional[Callable[[bool, Any], None]] = None) -> None:
        """Acknowledge the attention items the view DISPLAYED (the last one's
        cursor), never the summary's latest cursor."""
        cursor = attention_ack_cursor(summary)
        if not cursor:
            return
        aid = str(summary.get("automation_id") or "")

        def finished(ok: bool, value: Any) -> None:
            if ok:
                self.poll()
            if done is not None:
                done(ok, value)

        self._submit(lambda: self._client_factory().seen(aid, cursor), finished)

    @staticmethod
    def no_gateway_answer(exc: Any) -> bool:
        """The request failed before the gateway answered (it may or may not
        have been applied): only then is the same id sent again."""
        return isinstance(exc, AutomationApiError) and exc.status == 0

    @property
    def can_retry(self) -> bool:
        return self._retry is not None

    def _retryable(self, call: Callable[[], Any], done: Callable[[bool, Any], None]) -> None:
        """Send ``call`` (whose ids are fixed by the caller). One user action =
        one id: :meth:`retry` re-sends the SAME id only after a failure with no
        gateway answer; a success or a gateway error ends the action, so the
        next attempt is a new action with a new id."""

        def finished(ok: bool, value: Any) -> None:
            if not ok and self.no_gateway_answer(value):
                self._retry = lambda: self._submit(call, finished)
            else:
                self._retry = None
            done(ok, value)

        self._retry = None
        self._submit(call, finished)

    def retry(self) -> None:
        if self._retry is not None:
            again, self._retry = self._retry, None
            again()

    def command(self, automation_id: str, control: str, done: Callable[[bool, Any], None]) -> None:
        command_id = uuid.uuid4().hex
        type_ = CONTROL_COMMANDS[control]
        self._retryable(lambda: self._client_factory().command(automation_id, type_, command_id=command_id), done)

    def revise(self, summary: Mapping[str, Any], changes: Mapping[str, Any], done: Callable[[bool, Any], None]) -> None:
        command_id = uuid.uuid4().hex
        aid = str(summary.get("automation_id") or "")
        revision = summary.get("revision")
        expected = int(revision) if isinstance(revision, int) and not isinstance(revision, bool) else None
        self._retryable(
            lambda: self._client_factory().revise(aid, changes=dict(changes), expected_revision=expected, command_id=command_id),
            done,
        )

    def discuss(self, automation_id: str, index: int, prompt: str, done: Callable[[bool, Any], None]) -> None:
        request_id = uuid.uuid4().hex
        self._retryable(
            lambda: self._client_factory().discuss(automation_id, occurrence_index=index, prompt=prompt, request_id=request_id),
            done,
        )

    def create(self, body: Mapping[str, Any], done: Callable[[bool, Any], None]) -> None:
        self._submit(lambda: self._client_factory().create(dict(body)), done)

    def trigger_sources(self, done: Callable[[bool, Any], None]) -> None:
        self._submit(lambda: self._client_factory().trigger_sources(), done)

    def detail(self, automation_id: str, done: Callable[[bool, Any], None]) -> None:
        self._submit(lambda: self._client_factory().get(automation_id), done)

    def my_email(self, done: Callable[[bool, Any], None]) -> None:
        """``GET /me/email`` (the Schedule sheet's email options)."""
        self._submit(lambda: self._client_factory().my_email(), done)

    def schedule_preview(self, trigger: Mapping[str, Any], done: Callable[[bool, Any], None]) -> None:
        """``POST /automations/schedule-preview`` (round 16): the gateway's words,
        time zone and next run for a trigger, nothing stored."""
        payload = copy.deepcopy(dict(trigger))
        self._submit(lambda: self._client_factory().schedule_preview(payload), done)

    def run(self, work: Callable[[], Any], done: Callable[[bool, Any], None]) -> None:
        """Any other blocking call (the wait answer), off the GUI thread."""
        self._submit(work, done)
