"""Local model/voice route overrides — the editor extracted from the old Settings tabs.

Contract (unchanged): the gateway's capability defaults are READ here and never
written. A route either follows the gateway default (nothing stored, nothing
sent) or carries a provider AND model stored in preferences.json and sent with
each request. The editor shows both truths on one state line and never
pre-selects a catalog entry as if it were configured.

SHAPE (2026-09-18, operator ask): the first item of the Provider list IS
"Gateway default" — the same design abstractflow uses — so there is no mode to
arm before a choice counts, and nothing to grey out. A selection applies the
moment it is made, which is what removed the Apply / Reset / Reload buttons:
picking "Gateway default" IS the reset, and the lists retry themselves when
they are opened.

The radio pair this replaced was DISABLED from the second `refresh()` of a
session onward — `route_list.clear()` emits `currentRowChanged(-1)`, which
disabled the form, and nothing ever turned it back on. app.py caches the
Settings window and refreshes it on every reopen, so from the second opening
the page was dead. That is NOT network-dependent: it reproduces against a live
gateway. Being offline is only what sent the operator to Settings and made the
lists empty once they arrived. `_load_selected_route` re-enables on the way in;
`test_the_form_survives_reopening_settings` pins it.
"""

from __future__ import annotations

import dataclasses
import json
import re
import threading
from typing import Any, Callable, Dict, List, Optional

from PyQt5.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QFontMetrics, QIcon, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QSizePolicy,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ...gateway_service import ROUTE_SPECS, CapabilityRouteRow
from ...preferences import REASONING_EFFORT_LEVELS
from ...model_options import reasoning_facts, usable_reasoning
from ...speculation import speculation_view
from ...icons import symbol_icon
from ...theme import THEME
from .common import LABEL_COLUMN_MIN, safe_attr, safe_call


def _prefs(controller: Any) -> Any:
    return safe_attr(controller, "preferences", None)


def _update_prefs(controller: Any, **updates: Any) -> bool:
    return safe_call(controller, "update_preferences", default=None, **updates) is not None

# The model options' words, shared with the automation editor's Model field (one place).
REASONING_LABEL = "Reasoning"
MTP_DEPTH_LABEL = "MTP depth"
LEVEL_NOT_ADVERTISED = "This model does not advertise it"

_REASONING_LABELS = {
    "none": "None",
    "minimal": "Minimal",
    "low": "Low",
    "medium": "Medium",
    "high": "High",
    "xhigh": "Extra high",
}


def json_dumps(value: Dict[str, Any]) -> str:
    if not value:
        return ""
    return json.dumps(value, ensure_ascii=False, indent=2)


def _reason(exc: BaseException) -> str:
    """A short cause for a settings line. ``str(TimeoutError())`` is ``""``, so
    the type name is the floor — an empty parenthesis explains nothing."""
    text = " ".join(str(exc).split())
    if len(text) > 120:
        #[WARNING:TRUNCATION] one settings line; the full text is not shown here
        text = text[:119].rstrip(" ,;:") + "…"
    return text or type(exc).__name__


# The routes the assistant actually drives AND can locally override, with
# app-facing labels. Media routes ride per-run input pins on the managed
# workflow; voice rides the TTS/STT calls; chat rides the run input. 3D is
# absent because the runtime has no scene3d workflow node yet.
OVERRIDE_ROUTE_LABELS = {
    "output.text": "Chat model",
    "output.voice": "Voice output (TTS)",
    "input.voice": "Voice input (STT)",
    "output.image.text_to_image": "Image generation",
    "output.image.image_to_image": "Image edit",
    "output.image.image_upscale": "Image upscale",
    "output.video.text_to_video": "Video generation",
    "output.video.image_to_video": "Image → video",
    "output.music": "Music generation",
    "output.sound": "Sound effects",
}

# Friendlier names for the gateway routes a default can be derived from.
_DERIVED_LABELS = {"input.text": "Text input", **OVERRIDE_ROUTE_LABELS}

# Help lines written for the assistant's user (the gateway's own route
# descriptions are engine-centric, e.g. "Read-only view derived from input.text").
_ROUTE_HELP = {
    # Operator ruling 2026-10-29: two lines at most; the dropdown itself says it uses the gateway default.
    "output.text": "The model that answers chat turns and drives tools; override it for this app only.",
    "output.voice": "The engine and voice that read replies aloud.",
    "input.voice": "The engine that transcribes your microphone.",
}

# Which advanced fields actually reach a request, per route. Everything else
# is hidden rather than saved-and-ignored.
_BASE_URL_ROUTES = {"output.text"}
# Routes whose form shows no "Gateway default … / This app …" lines (the tooltip keeps them).
_QUIET_STATE_ROUTES = {"output.text"}



# A stored voice's id (a clone or designed voice): 32 hex characters, meaningless to a person.
_OPAQUE_VOICE_ID = re.compile(r"^[0-9a-f]{24,}$", re.IGNORECASE)


def _voice_name_only(choice: Any) -> str:
    """The voice's own name (the record's `name`, else its label without the list's suffixes)."""
    meta = getattr(choice, "meta", None) or {}
    name = str(meta.get("name") or meta.get("display_name") or "").strip() if isinstance(meta, dict) else ""
    if name:
        return name
    return str(getattr(choice, "label", "") or "").split(" · ")[0].split("  (")[0].strip()

# The voice sample (the kit's AfVoiceSection preview, ui-kit voice_settings.tsx, in the desktop's
# own widgets): choosing a voice plays a short sample through the desktop's TTS path; the button
# beside the list plays / stops it; a newer choice aborts the older sample.
VOICE_SAMPLE_TEXT = "Hello, this is how I sound when I read your replies."
VOICE_SAMPLE_DEBOUNCE_MS = 200  # ui-kit VOICE_SAMPLE_DEBOUNCE_MS


class VoiceSample(QObject):
    """One voice sample at a time, through ``voice_manager.speak``.

    States: ``idle`` | ``loading`` (synthesizing) | ``playing``. ``run``
    numbers the current sample: a newer choice, a stop or a route change
    moves it on, so a late answer from an older sample is dropped. Never
    starts on its own: only `choose` (a voice picked by the person) and
    `toggle` (the play button) start one.
    """

    changed = pyqtSignal()
    _ended = pyqtSignal(int, str)  # run, failure reason ("" = played or stopped)
    _noticed = pyqtSignal(int, str)

    def __init__(self, voice_manager: Callable[[], Any], parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._voice_manager = voice_manager
        self.state = "idle"
        self.note = ""
        self.tone = ""
        self.run = 0
        self._dispatched = False
        self._pending = QTimer(self)
        self._pending.setSingleShot(True)
        self._pending.setInterval(VOICE_SAMPLE_DEBOUNCE_MS)
        self._pending.timeout.connect(self._start)
        # While synthesizing: notices the audio starting (the voice manager's
        # start callback belongs to the chat window) and turns the spinner.
        self._watch = QTimer(self)
        self._watch.setInterval(100)
        self._watch.timeout.connect(self._tick)
        self.frame = 0
        self._ended.connect(self._on_ended)
        self._noticed.connect(self._on_notice)

    # ---------------------------------------------------------------- actions

    def choose(self) -> None:
        """A voice was chosen: its sample after the debounce (busy meanwhile)."""
        if self._reply_speaking():
            return
        self._abort()
        self._set("loading", "Synthesizing a sample…")
        self._pending.start()

    def toggle(self) -> None:
        """The button: stop (or cancel a sample on its way), else play the current voice."""
        if self.state != "idle":
            self.stop()
            return
        if self._reply_speaking():
            return
        self._abort()
        self._set("loading", "Synthesizing a sample…")
        self._start()

    def stop(self) -> None:
        if self.state == "idle" and not self._pending.isActive():
            return
        self._abort()
        self._set("idle", "")

    # ---------------------------------------------------------------- internals

    def _voice(self) -> Any:
        try:
            return self._voice_manager()
        except Exception:
            return None

    def _reply_speaking(self) -> bool:
        """A reply being read aloud is never cut by a sample."""
        if self.state != "idle":
            return False  # what speaks is our own sample
        voice = self._voice()
        try:
            busy = bool(voice is not None and (voice.is_speaking() or voice.is_paused()))
        except Exception:
            busy = False
        if busy:
            self._set("idle", "Not played: a reply is being read aloud. Play the sample once it ends.", tone="warning")
        return busy

    def _abort(self) -> None:
        self.run += 1
        self._pending.stop()
        if self._dispatched:
            self._dispatched = False
            voice = self._voice()
            try:
                voice.stop_speaking()
            except Exception:
                pass

    def _start(self) -> None:
        voice = self._voice()
        if voice is None or not callable(getattr(voice, "speak", None)):
            self._fail("this build cannot read text aloud")
            return
        run = self.run
        try:
            accepted = voice.speak(
                VOICE_SAMPLE_TEXT,
                callback=lambda: self._ended.emit(run, ""),
                on_failure=lambda reason: self._ended.emit(run, str(reason or "") or "speech failed"),
                on_notice=lambda text: self._noticed.emit(run, str(text or "")),
            )
        except Exception as exc:
            self._fail(_reason(exc))
            return
        if run != self.run or self.state == "idle":
            return  # refused synchronously: already said why
        if not accepted:
            self._fail("the voice is unavailable")
            return
        self._dispatched = True

    def _fail(self, reason: str) -> None:
        self._dispatched = False
        text = str(reason or "").strip().rstrip(".")
        self._set("idle", f"The sample did not play: {text}.", tone="error")

    def _on_ended(self, run: int, reason: str) -> None:
        if run != self.run or self.state == "idle":
            return
        if reason:
            self._fail(reason)
            return
        self._dispatched = False
        self._set("idle", self.note if self.tone == "warning" else "", tone=self.tone if self.tone == "warning" else "")

    def _on_notice(self, run: int, text: str) -> None:
        if run == self.run and text and self.state != "idle":
            self.note, self.tone = text, "warning"
            self.changed.emit()

    def _tick(self) -> None:
        self.frame += 1
        if self.state == "loading" and self._dispatched:
            voice = self._voice()
            try:
                started = bool(voice.is_speaking())
            except Exception:
                started = False
            if started:
                self._set("playing", "Playing a sample…")
                return
        self.changed.emit()

    def _set(self, state: str, note: str, *, tone: str = "") -> None:
        self.state = state
        self.note = note
        self.tone = tone
        if state == "loading":
            self._watch.start()
        elif state == "playing":
            self._watch.stop()
        else:
            self._watch.stop()
        self.changed.emit()


class _CatalogCombo(QComboBox):
    """A list that retries its own fetch when the user opens it — but only when
    the last fetch came back empty.

    Opening the list is the moment the user asks "what can I pick?", and it is
    the only moment a retry is worth a round trip. A catalog that loaded stays
    put (no network on every click); an empty one is retried, so the page
    recovers the instant the gateway answers again instead of making the user
    leave Settings and come back. This is what replaced the Reload button.
    """

    def __init__(self, reload_if_empty: Callable[[], None], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._reload_if_empty = reload_if_empty

    def showPopup(self) -> None:  # noqa: N802 - Qt override
        try:
            self._reload_if_empty()
        except Exception:
            pass
        super().showPopup()


class RouteOverrideEditor(QWidget):
    """Route list + override form. ``changed`` fires after a choice is applied."""

    changed = pyqtSignal()
    _speculation_loaded = pyqtSignal(int, object)

    # Item 0 of the provider list. Choosing it is how a route goes back to the
    # gateway default — there is no separate reset.
    _GATEWAY_DEFAULT = "Gateway default"
    _PLACEHOLDER_MODEL = "Choose a model…"
    _loading_route = False
    # Whether the last fetch produced anything to pick. False is what makes a
    # list retry itself when it is opened.
    _providers_loaded = False
    _models_loaded = False
    # Why a fetch came back empty, for the line that explains a short list.
    _gateway_unread = ""
    _catalog_unread = ""
    # Which row `_load_selected_route` last ran for, so refresh() can load it
    # exactly once instead of twice.
    _loaded_row: Optional[int] = None

    def __init__(self, controller: Any, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._speculation_epoch = 0
        self._speculation_loaded.connect(self._apply_speculation_payload)
        self._route_rows: List[CapabilityRouteRow] = []
        self._gateway_default_by_key: Dict[str, CapabilityRouteRow] = {}

        panel = QHBoxLayout(self)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(12)

        self.route_list = QListWidget()
        self.route_list.setObjectName("routeList")
        self.route_list.setMinimumWidth(180)
        self.route_list.setMaximumWidth(220)
        self.route_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.route_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.route_list.setWordWrap(True)
        self.route_list.currentRowChanged.connect(self._load_selected_route)
        panel.addWidget(self.route_list, 0, Qt.AlignTop)

        right = QVBoxLayout()
        right.setSpacing(8)
        panel.addLayout(right, 1)

        self.route_label = QLabel("")
        self.route_label.setObjectName("routeLabel")
        right.addWidget(self.route_label)

        self.route_help = QLabel("")
        self.route_help.setWordWrap(True)
        self.route_help.setObjectName("routeHelp")
        right.addWidget(self.route_help)

        # What actually applies right now — always visible, always honest.
        self.route_state = QLabel("")
        self.route_state.setWordWrap(True)
        self.route_state.setObjectName("statusNote")
        # A statement of fact, not a warning: neutral, never the accent (amber in some themes).
        self.route_state.setProperty("tone", "neutral")
        right.addWidget(self.route_state)
        # Voice id -> its readable name, from the voice lists read so far (QA 2026-10-28 (i)).
        self._voice_labels: Dict[str, str] = {}

        form = QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.setColumnStretch(1, 1)
        # The same label column as every other settings page, so this form does
        # not read as a third indent level.
        form.setColumnMinimumWidth(0, LABEL_COLUMN_MIN)
        right.addLayout(form)

        # Three lists, each with the gateway's own answer as its first item.
        # Nothing here is ever disabled: "Gateway default" is always reachable,
        # including when the catalogs behind the other items could not be read.
        form.addWidget(QLabel("Provider"), 0, 0)
        self.provider_combo = _CatalogCombo(self._retry_provider_catalog)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_combo_changed)
        form.addWidget(self.provider_combo, 0, 1)

        form.addWidget(QLabel("Model"), 1, 0)
        self.model_combo = _CatalogCombo(self._retry_model_catalog)
        self.model_combo.currentIndexChanged.connect(self._on_model_combo_changed)
        form.addWidget(self.model_combo, 1, 1)

        self.voice_label = QLabel("Voice")
        form.addWidget(self.voice_label, 2, 0)
        self.voice_combo = QComboBox()
        self.voice_combo.currentIndexChanged.connect(self._on_voice_combo_changed)
        # `activated` is the person's choice only (never a programmatic
        # selection), so opening Settings or loading a route never plays.
        self.voice_combo.activated.connect(self._on_voice_chosen)
        voice_row = QHBoxLayout()
        voice_row.setContentsMargins(0, 0, 0, 0)
        voice_row.addWidget(self.voice_combo, 1)
        # Play / stop a sample of the chosen voice (the kit's play-sample toggle).
        self.voice_sample = VoiceSample(lambda: safe_attr(self._controller, "voice_manager", None), self)
        self.voice_sample.changed.connect(self._show_voice_sample)
        self.sample_button = QPushButton("")
        self.sample_button.setObjectName("secondaryButton")
        self.sample_button.setAutoDefault(False)
        self.sample_button.clicked.connect(lambda _checked=False: self._toggle_voice_sample())
        voice_row.addWidget(self.sample_button)
        # Create a voice (from a description or a recording) through the gateway's voice library.
        self.create_voice_button = QPushButton("Create…")
        self.create_voice_button.setToolTip("Create a voice from a description or a recording")
        self.create_voice_button.clicked.connect(self._open_create_voice)
        voice_row.addWidget(self.create_voice_button)
        form.addLayout(voice_row, 2, 1)
        # What the sample is doing, in words; hidden (no height) when idle.
        self.sample_note = QLabel("")
        self.sample_note.setObjectName("routeHelp")
        self.sample_note.setWordWrap(True)
        self.sample_note.hide()
        form.addWidget(self.sample_note, 3, 1)
        self._show_voice_sample()

        # Reasoning belongs to the model that reasons. It is a property of the
        # chat model, like its provider and its name — not of the page, and not
        # of a voice, image, video, music or sound-effect model, none of which
        # has anything to think about.
        self.reasoning_label = QLabel(REASONING_LABEL)
        form.addWidget(self.reasoning_label, 4, 0)
        # A combo, not a 7-button ladder: the ladder could not shrink below
        # 508px, which pushed Apply off the screen at the dialog's own default
        # size — and it makes provider/model/reasoning read as one unit.
        self.reasoning_combo = QComboBox()
        self.reasoning_combo.currentIndexChanged.connect(self._on_reasoning_combo_changed)
        form.addWidget(self.reasoning_combo, 4, 1)
        self.reasoning_note = QLabel("")
        self.reasoning_note.setObjectName("routeHelp")
        # One line, elided: the full sentence is three lines of small print and
        # it dominated the form (and ran off the bottom of the page).
        self.reasoning_note.setWordWrap(False)
        self.reasoning_note.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        form.addWidget(self.reasoning_note, 5, 1)
        self.speculation_label = QLabel(MTP_DEPTH_LABEL)
        self.speculation_combo = QComboBox()
        self.speculation_combo.currentIndexChanged.connect(self._on_speculation_changed)
        # Under the list: why it offers what it offers (the gateway's sentence or the kit's), and
        # the gateway's own reason code or discovery error one click away under "Technical
        # details" — readable in full, never the main text (the kit's SpeculationSelect).
        self.speculation_note_box = QWidget()
        note_box = QVBoxLayout(self.speculation_note_box)
        note_box.setContentsMargins(0, 0, 0, 0)
        note_box.setSpacing(2)
        self.speculation_note = QLabel("")
        self.speculation_note.setObjectName("routeHelp")
        self.speculation_note.setTextFormat(Qt.PlainText)
        self.speculation_note.setWordWrap(True)
        note_box.addWidget(self.speculation_note)
        self.speculation_details_button = QPushButton("")
        self.speculation_details_button.setObjectName("linkButton")
        self.speculation_details_button.setFlat(True)
        self.speculation_details_button.setCheckable(True)
        self.speculation_details_button.setAutoDefault(False)
        self.speculation_details_button.setCursor(Qt.PointingHandCursor)
        self.speculation_details_button.toggled.connect(self._show_speculation_detail)
        note_box.addWidget(self.speculation_details_button, 0, Qt.AlignLeft)
        self.speculation_detail = QLabel("")
        self.speculation_detail.setObjectName("routeHelp")
        self.speculation_detail.setTextFormat(Qt.PlainText)
        self.speculation_detail.setWordWrap(True)
        self.speculation_detail.setTextInteractionFlags(Qt.TextSelectableByMouse)
        note_box.addWidget(self.speculation_detail)
        self._speculation_supported = False
        self._show_speculation_detail(False)
        form.addWidget(self.speculation_label, 6, 0)
        form.addWidget(self.speculation_combo, 6, 1)
        form.addWidget(self.speculation_note_box, 7, 1)

        # Hidden: the per-run override pins carry provider/model only, so an
        # upscale resolution would be saved and silently ignored.
        self.resolution_label = QLabel("Upscale resolution")
        self.resolution_combo = QComboBox()
        self.resolution_combo.addItem("2x", "2x")
        self.resolution_combo.addItem("4x", "4x")
        self.resolution_combo.addItem("auto", "auto")
        self.resolution_label.hide()
        self.resolution_combo.hide()

        # The chat route's optional provider base URL: a plain row of the
        # form (no "Advanced" disclosure, R10.4), shown only for the route it
        # reaches — it rides the chat run only.
        self.base_url_label = QLabel("Provider base URL")
        form.addWidget(self.base_url_label, 8, 0)
        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("Optional, e.g. http://localhost:1234/v1 — rides the chat run only")
        self.base_url_edit.editingFinished.connect(self._reload_catalogs_for_base_url)
        form.addWidget(self.base_url_edit, 8, 1)

        # Raw options JSON is kept as a data field (the voice choice is stored
        # in options.voice) but no longer offered as free text: nothing except
        # the voice key is delivered to a request.
        self.options_label = QLabel("Options JSON")
        self.options_edit = QPlainTextEdit()
        self.options_label.hide()
        self.options_edit.hide()

        self.route_feedback = QLabel("")
        self.route_feedback.setWordWrap(True)
        self.route_feedback.setObjectName("feedbackNote")
        right.addWidget(self.route_feedback)
        # The column stacks from the top. The route list beside it is fixed to
        # every route's height (ten rows), so on a route with a short form
        # (Voice output, Voice input, the media routes) the row is taller than
        # this column; without a trailing stretch the layout handed the surplus
        # to the title, help and state lines, which opened a gap of ~40px under
        # each of them and pushed the form down (operator QA 2026-10-28).
        right.addStretch(1)

    def action_buttons(self) -> List[QWidget]:
        """None: a choice applies when it is made.

        Apply / Reset / Reload were three buttons for one question. Picking a
        model applies it, picking "Gateway default" resets it, and an empty list
        retries itself when opened — so there is nothing left for a footer to
        host.
        """
        return []

    # ------------------------------------------------------------------ data

    def refresh(self) -> None:
        selected_key = ""
        row = self._active_row()
        if row is not None:
            selected_key = row.key
        try:
            self._route_rows = self._build_override_rows()
        except Exception as exc:
            self._route_rows = []
            self._feedback(f"Could not build the route list: {_reason(exc)}", tone="error")
        self.route_list.clear()
        for row in self._route_rows:
            item = QListWidgetItem(row.label)
            item.setIcon(self._route_dot_icon(configured=bool(row.configured)))
            item.setToolTip(self._route_state_text(row))
            self.route_list.addItem(item)
        self._sync_reasoning_options()
        self._fit_list_height()
        if self._route_rows:
            selected_index = 0
            if selected_key:
                for idx, item in enumerate(self._route_rows):
                    if item.key == selected_key:
                        selected_index = idx
                        break
            # `clear()` above already reset the current row to -1, so this
            # ALWAYS emits currentRowChanged and loads the route. The old code
            # called `_load_selected_route(0)` unconditionally afterwards on
            # the belief that row 0 would not re-emit — so every catalog fetch
            # on this page was paid TWICE, at up to 30 s each when the gateway
            # is unreachable. The sentinel keeps the load guaranteed without
            # depending on Qt's emit behaviour either way.
            self._loaded_row = None
            self.route_list.setCurrentRow(selected_index)
            if self._loaded_row != selected_index:
                self._load_selected_route(selected_index)
        else:
            self.route_label.setText("No gateway routes available")
            self.route_help.setText("Connect to a gateway account that can read capability defaults.")
            self.route_state.setText("")
            self._set_route_editor_enabled(False)

    def _fit_list_height(self) -> None:
        """Size the list to the rows it actually has.

        Every row is measured, not row 0 multiplied by the count: row 0 is the
        shortest label ("Chat model") and word wrap is on, so one wrapped name
        made the list a line too short per wrap — and with the scrollbar off,
        the routes at the bottom became unreachable. The height is fixed, not a
        minimum, so the list stops claiming the card's whole height.
        """
        count = self.route_list.count()
        if count <= 0:
            self.route_list.setFixedHeight(0)
            return
        # Width first, from the longest route name: at a fixed 180px "Voice
        # output (TTS)" wrapped onto two lines, which then made the measured
        # height wrong as well.
        content = int(self.route_list.sizeHintForColumn(0) or 0)
        frame = 2 * self.route_list.frameWidth()
        self.route_list.setFixedWidth(max(180, min(268, content + frame + 22)))
        total = sum(max(24, int(self.route_list.sizeHintForRow(i) or 0)) for i in range(count))
        self.route_list.setFixedHeight(total + frame + 10)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        # The list narrows with the dialog, so a name that fits at one width
        # wraps at another: re-measure instead of trusting the first pass.
        self._fit_list_height()
        self._elide_reasoning_note()

    def rows(self) -> List[CapabilityRouteRow]:
        return list(self._route_rows)

    def route_summary(self, key: str) -> Dict[str, str]:
        """{value, source} for a route: the local override when set, else the
        gateway default; source in {"app", "gateway", ""}."""
        override = next((item for item in self._route_rows if item.key == key), None)
        if override is not None and override.configured:
            return {"value": self._route_value_summary(override), "source": "app"}
        gw = self._gateway_default_row(key)
        value = self._route_value_summary(gw) if gw is not None else ""
        return {"value": value, "source": "gateway" if value else ""}

    def _build_override_rows(self) -> List[CapabilityRouteRow]:
        gateway_map: Dict[str, CapabilityRouteRow] = {}
        self._gateway_unread = ""
        try:
            gateway_map = self._controller.route_map()
        except Exception as exc:
            # Not fatal: every route is still listed and still choosable. What
            # is unknown is what the gateway would resolve, and the state line
            # says so rather than claiming "not configured".
            self._gateway_unread = _reason(exc)
        self._gateway_default_by_key = dict(gateway_map or {})
        rows: List[CapabilityRouteRow] = []
        for key, label in OVERRIDE_ROUTE_LABELS.items():
            gw = gateway_map.get(key) if gateway_map else None
            spec = ROUTE_SPECS.get(key)
            override = safe_call(self._controller, "route_override", key, default=None) or {}
            options = override.get("options") if isinstance(override.get("options"), dict) else {}
            rows.append(
                CapabilityRouteRow(
                    key=key,
                    label=label,
                    kind=str(getattr(gw, "kind", "") or ""),
                    modality=str(getattr(gw, "modality", "") or ""),
                    task=str(getattr(gw, "task", "") or (spec.task if spec else "")),
                    provider=str(override.get("provider") or ""),
                    model=str(override.get("model") or ""),
                    base_url=str(override.get("base_url") or ""),
                    options=dict(options or {}),
                    configured=bool(override),
                    derived_from=str(getattr(gw, "derived_from", "") or getattr(gw, "covered_by", "") or ""),
                    description=(spec.description if spec else str(getattr(gw, "description", "") or "")),
                )
            )
        return rows

    def _gateway_default_row(self, key: str) -> Optional[CapabilityRouteRow]:
        return dict(self._gateway_default_by_key or {}).get(str(key or "").strip())

    def _active_row(self) -> Optional[CapabilityRouteRow]:
        idx = int(self.route_list.currentRow())
        if idx < 0 or idx >= len(self._route_rows):
            return None
        return self._route_rows[idx]

    def _load_selected_route(self, _index: int) -> None:
        row = self._active_row()
        if row is None:
            self._set_route_editor_enabled(False)
            return
        self._loaded_row = int(self.route_list.currentRow())
        # Another route (or this one reloaded): the sample of the old choice ends.
        self.voice_sample.stop()
        self._loading_route = True
        try:
            # Re-enable on the way IN. `route_list.clear()` inside refresh()
            # emits currentRowChanged(-1), which disables the form; before this
            # line nothing ever turned it back on, so the SECOND refresh of a
            # session (after applying a choice, or reloading) left the page
            # permanently greyed until Settings was closed and reopened.
            self._set_route_editor_enabled(True)
            self.route_feedback.clear()
            self.route_label.setText(row.label)
            self.route_help.setText(_ROUTE_HELP.get(row.key) or row.description or row.package_hint or "")
            self.route_state.setText(self._route_state_text(row))
            # The chat model's box says nothing more (operator ruling 2026-10-29): its dropdown already reads
            # "Gateway default"; the two state lines stay on the route's tooltip.
            self.route_state.setVisible(row.key not in _QUIET_STATE_ROUTES)
            self.base_url_edit.setText(row.base_url)
            self.options_edit.setPlainText(json_dumps(row.options) if row.options else "")

            self._populate_providers(row=row)
            self._refresh_models_for_provider(row=row)
            self._apply_route_specific_state(row)
            self._apply_advanced_visibility()
        finally:
            self._loading_route = False

    def _set_route_editor_enabled(self, enabled: bool) -> None:
        """Only ever called with False, and only when the route list itself is
        empty — there is nothing to pick for a route that is not there.

        A route that IS listed is always editable: greying the form out is how
        the previous design locked the operator out of choosing a model on a
        train, and "Gateway default" needs no gateway to be selectable.
        """
        self.provider_combo.setEnabled(enabled)
        self.model_combo.setEnabled(enabled)
        self.base_url_edit.setEnabled(enabled)
        self.options_edit.setEnabled(enabled)
        self.voice_combo.setEnabled(enabled)
        self.create_voice_button.setEnabled(enabled)
        self.sample_button.setEnabled(enabled)
        self.resolution_combo.setEnabled(enabled)
        self.reasoning_combo.setEnabled(enabled)
        # MTP depth is choosable only for a model the gateway says supports MTP.
        self.speculation_combo.setEnabled(enabled and bool(getattr(self, "_speculation_supported", False)))

    def _route_dot_icon(self, *, configured: bool) -> QIcon:
        size = 10
        pixmap = QPixmap(size * 2, size * 2)
        pixmap.setDevicePixelRatio(2.0)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(THEME.accent) if configured else QColor(255, 255, 255, 56))
        painter.drawEllipse(2, 2, size - 4, size - 4)
        painter.end()
        return QIcon(pixmap)

    def focus_route(self, route_key: str) -> None:
        target = str(route_key or "").strip()
        for idx, row in enumerate(self._route_rows):
            if row.key == target:
                self.route_list.setCurrentRow(idx)
                break

    # alias kept for callers of the old dialog method
    _focus_route = focus_route

    def _route_value_summary(self, row: Optional[CapabilityRouteRow]) -> str:
        if row is None:
            return ""
        provider = str(row.provider or "").strip()
        model = str(row.model or "").strip()
        if not provider and not model:
            return ""
        value = " / ".join(part for part in (provider, model) if part)
        voice = str((row.options or {}).get("voice") or (row.options or {}).get("profile") or "").strip()
        if voice:
            value += f" · voice {self._voice_display_name(voice)}"
        return value

    def _voice_display_name(self, voice_id: str) -> str:
        """The voice's name as the voice list shows it; never a stored voice's raw id."""
        known = str(getattr(self, "_voice_labels", {}).get(voice_id) or "").strip()
        if known:
            return known
        if _OPAQUE_VOICE_ID.match(voice_id):
            return "a saved voice"
        return voice_id

    def _route_state_text(self, row: CapabilityRouteRow) -> str:
        """Two honest lines: the gateway's own default, then what THIS app uses."""
        gw = self._gateway_default_row(row.key)
        gw_value = self._route_value_summary(gw) if gw is not None else ""
        derived = str(getattr(gw, "derived_from", "") or getattr(gw, "covered_by", "") or "").strip() if gw is not None else ""
        if gw_value:
            origin = f" (derived from {_DERIVED_LABELS.get(derived, derived)})" if derived and derived != row.key else ""
            gw_line = f"Gateway default{origin}: {gw_value}."
        elif self._gateway_unread:
            # "Not configured" would be a claim about the gateway. All we know
            # is that we could not ask it.
            gw_line = f"Gateway default: could not be read ({self._gateway_unread})."
        else:
            gw_line = (
                "Gateway default: not configured — the gateway's engine picks "
                "its own default at call time."
            )
        hint = str(getattr(gw, "hint", "") or "").strip() if gw is not None and gw_value else ""
        if hint:
            # The gateway's served sentence, verbatim (round 16: speech input on Apple silicon).
            # The gateway console's "Apply recommended" changes the gateway default.
            gw_line = f"{gw_line}\n{hint}"
        override_value = self._route_value_summary(row)
        if override_value:
            app_line = f"This app: {override_value} (local override)."
        else:
            app_line = "This app: using the gateway default."
        return f"{gw_line}\n{app_line}"

    # ---------------------------------------------------------------- catalogs

    def _populate_providers(self, *, row: CapabilityRouteRow) -> None:
        self.provider_combo.blockSignals(True)
        try:
            self.provider_combo.clear()
            # Item 0 is the gateway's own answer, and it is the item a route
            # with no override sits on. It needs no catalog and no network.
            self.provider_combo.addItem(self._GATEWAY_DEFAULT, "")
            self._catalog_unread = ""
            try:
                choices = self._controller.provider_choices(route_key=row.key, base_url=self.base_url_edit.text().strip())
            except Exception as exc:
                self._catalog_unread = _reason(exc)
                choices = []
            for choice in choices or []:
                self.provider_combo.addItem(choice.label, choice.id)
            self._providers_loaded = self.provider_combo.count() > 1
            saved = str(row.provider or "").strip()
            if saved:
                if self.provider_combo.findData(saved) < 0:
                    # Chosen once, not listed now (the gateway is unreachable, or
                    # the provider went away): keep it selectable so the choice
                    # is not silently lost.
                    self.provider_combo.addItem(f"{saved} (saved)", saved)
                self._set_combo_value(self.provider_combo, saved)
            else:
                self.provider_combo.setCurrentIndex(0)
            self._note_empty_catalog()
        finally:
            self.provider_combo.blockSignals(False)

    def _note_empty_catalog(self) -> None:
        """Say why the list is short, rather than leaving one bare item to
        read as "there is nothing to choose"."""
        if self._providers_loaded:
            self._feedback("")
            return
        because = f" ({self._catalog_unread})" if self._catalog_unread else ""
        self._feedback(
            f"No providers to list{because}. “{self._GATEWAY_DEFAULT}” still works — "
            "open this list again to retry.",
            tone="warning",
        )

    def _retry_provider_catalog(self) -> None:
        """Re-fetch when the list is opened and holds nothing to pick."""
        if self._providers_loaded or self._loading_route:
            return
        row = self._active_row()
        if row is None:
            return
        if self._gateway_unread:
            # The gateway's own defaults were unreadable too, so recover the
            # whole page — the state lines are as stale as the lists are.
            self.refresh()
            return
        wanted = str(self.provider_combo.currentData() or "")
        self._populate_providers(row=row)
        self._set_combo_value(self.provider_combo, wanted)

    def _retry_model_catalog(self) -> None:
        if self._models_loaded or self._loading_route:
            return
        if not str(self.provider_combo.currentData() or "").strip():
            return
        self._refresh_models_for_provider()

    def _on_provider_combo_changed(self) -> None:
        if bool(getattr(self, "_loading_route", False)):
            return
        self._reset_model_options()
        # Repopulating the model list can restore the saved model (when the
        # provider is the one already stored), so apply AFTER it, not before.
        self._refresh_models_for_provider()
        self._apply_selection()

    def _on_model_combo_changed(self) -> None:
        if bool(getattr(self, "_loading_route", False)):
            return
        self._reset_model_options()
        self._refresh_voice_choices()
        self._apply_selection()

    def _reset_model_options(self) -> None:
        """The person changed the chat route's provider or model: reasoning effort and MTP go
        back to the gateway default (nothing sent), and that is saved — the operator's rule
        (2026-11-07), the kit's ``resetModelOptions``. Both are properties of the model just
        left, never of the one just chosen."""
        row = self._active_row()
        if row is None or row.key != "output.text":
            return
        prefs = _prefs(self._controller)
        if not str(safe_attr(prefs, "reasoning_effort", "") or "") and safe_attr(prefs, "speculation", None) is None:
            return
        if not _update_prefs(self._controller, reasoning_effort="", speculation=None):
            self._feedback("Not saved. Reasoning and MTP could not be put back on the gateway default.", tone="error")
            return
        for combo in (self.reasoning_combo, self.speculation_combo):
            combo.blockSignals(True)
            combo.setCurrentIndex(0)  # item 0 of both lists is "Gateway default"
            combo.blockSignals(False)
        self._set_reasoning_note(self._reasoning_caption(""))

    def _on_voice_combo_changed(self) -> None:
        if bool(getattr(self, "_loading_route", False)):
            return
        self._apply_selection()

    def _on_voice_chosen(self, _index: int) -> None:
        """The person picked a voice: hear it, as the kit's picker does.

        Only once the choice is what the next speech uses (saved, and pushed
        to the voice manager by the controller): a choice that could not be
        saved plays nothing, rather than a sample of the previous voice.
        """
        row = self._active_row()
        if row is None or row.key != "output.voice":
            return
        chosen = str(self.voice_combo.currentData() or "").strip()
        saved = str((row.options or {}).get("voice") or (row.options or {}).get("profile") or "").strip()
        if chosen != saved:
            self.voice_sample.stop()
            return
        self.voice_sample.choose()

    def _toggle_voice_sample(self) -> None:
        self.voice_sample.toggle()

    def _show_voice_sample(self) -> None:
        sample = self.voice_sample
        button = self.sample_button
        if sample.state == "playing":
            button.setIcon(symbol_icon("stop", color=THEME.text_secondary, size=14))
            button.setToolTip("Stop")
            button.setAccessibleName("Stop the sample")
        elif sample.state == "loading":
            button.setIcon(symbol_icon(f"spinner{sample.frame % 8}", color=THEME.text_secondary, size=14))
            button.setToolTip("Synthesizing… (click to cancel)")
            button.setAccessibleName("Cancel the sample")
        else:
            button.setIcon(symbol_icon("play", color=THEME.text_secondary, size=14))
            button.setToolTip("Play a sample")
            button.setAccessibleName("Play a sample of this voice")
        button.setProperty("sampleState", sample.state)
        note = self.sample_note
        note.setText(sample.note)
        note.setProperty("tone", sample.tone)
        note.style().unpolish(note)
        note.style().polish(note)
        note.setVisible(bool(sample.note) and self.voice_combo.isVisibleTo(self))

    def hideEvent(self, event) -> None:  # noqa: N802 (Qt API)
        # Leaving the page (another tab, Settings closed) ends the sample, as
        # the kit's section does when it unmounts. (Also reached while Qt
        # tears the widget down, when the Python attributes may be gone.)
        sample = getattr(self, "voice_sample", None)
        if sample is not None:
            sample.stop()
        super().hideEvent(event)

    def _refresh_models_for_provider(self, *, row: Optional[CapabilityRouteRow] = None) -> None:
        active = row if row is not None else self._active_row()
        if active is None:
            return
        provider = str(self.provider_combo.currentData() or "").strip()
        self.model_combo.blockSignals(True)
        try:
            self.model_combo.clear()
            # With no provider the model question does not arise yet, and the
            # answer is the gateway's; with one, a model is what is still owed.
            self.model_combo.addItem(self._GATEWAY_DEFAULT if not provider else self._PLACEHOLDER_MODEL, "")
            choices = []
            if provider:
                try:
                    choices = self._controller.model_choices(
                        route_key=active.key, provider=provider, base_url=self.base_url_edit.text().strip()
                    )
                except Exception as exc:
                    self._catalog_unread = _reason(exc)
                    choices = []
            for choice in choices or []:
                self.model_combo.addItem(choice.label, choice.id)
            self._models_loaded = (not provider) or self.model_combo.count() > 1
            saved_model = str(active.model or "").strip()
            saved_provider = str(active.provider or "").strip()
            if saved_model and provider and provider == saved_provider:
                if self.model_combo.findData(saved_model) < 0:
                    self.model_combo.addItem(f"{saved_model} (saved)", saved_model)
                self._set_combo_value(self.model_combo, saved_model)
            else:
                self.model_combo.setCurrentIndex(0)
        finally:
            self.model_combo.blockSignals(False)
        self._refresh_voice_choices()

    def _reload_catalogs_for_base_url(self) -> None:
        row = self._active_row()
        if row is None:
            return
        current_provider = str(self.provider_combo.currentData() or self.provider_combo.currentText() or "").strip()
        current_model = str(self.model_combo.currentData() or self.model_combo.currentText() or "").strip()
        self._populate_providers(row=row)
        if current_provider:
            if self.provider_combo.findData(current_provider) < 0:
                self.provider_combo.addItem(current_provider, current_provider)
            self._set_combo_value(self.provider_combo, current_provider)
        self._refresh_models_for_provider()
        if current_model:
            if self.model_combo.findData(current_model) < 0:
                self.model_combo.addItem(current_model, current_model)
            self._set_combo_value(self.model_combo, current_model)
        # The base URL rides the override, so a new one is part of the choice.
        self._apply_selection()

    def _open_create_voice(self) -> None:
        """Create a voice, then use it: on its own engine (the route switches to that engine when
        this list offers it), or say plainly where it is when the list does not."""
        from .create_voice_dialog import CreateVoiceDialog

        provider = str(self.provider_combo.currentData() or "").strip()
        dialog = CreateVoiceDialog(self._controller, self, provider=provider)
        try:
            if dialog.exec_() != CreateVoiceDialog.Accepted or not dialog.result_voice:
                return
            created = dict(dialog.result_voice)
        finally:
            dialog.deleteLater()
        engine = str(created.get("engine") or "").strip()
        name = str(created.get("name") or created.get("voice_id") or "").strip()
        # What the route was before: restored, unsaved, when the new voice cannot be selected.
        previous = (
            provider,
            str(self.model_combo.currentData() or "").strip(),
            str(self.voice_combo.currentData() or "").strip(),
        )
        if engine and engine != provider:
            if self.provider_combo.findData(engine) < 0:
                QMessageBox.information(
                    self,
                    "Voice created",
                    f"The voice “{name}” was created on the {engine} engine, which this route's Provider list "
                    f"does not offer here. Use it from a route whose provider is {engine}.",
                )
                return
            # The voice speaks on its engine: the route becomes that engine.
            self.provider_combo.blockSignals(True)
            try:
                self._set_combo_value(self.provider_combo, engine)
            finally:
                self.provider_combo.blockSignals(False)
            self._refresh_models_for_provider()
        self._select_created_voice(str(created.get("voice_id") or ""), name, previous=previous)

    def _restore_route_combos(self, previous: tuple) -> None:
        provider, model, voice = previous
        self.provider_combo.blockSignals(True)
        try:
            if provider and self.provider_combo.findData(provider) < 0:
                self.provider_combo.addItem(provider, provider)
            self._set_combo_value(self.provider_combo, provider)
        finally:
            self.provider_combo.blockSignals(False)
        self._refresh_models_for_provider()
        if model and self.model_combo.findData(model) < 0:
            self.model_combo.addItem(model, model)
        self._set_combo_value(self.model_combo, model)
        self._refresh_voice_choices()
        if voice and self.voice_combo.findData(voice) < 0:
            self.voice_combo.addItem(f"{voice} (saved)", voice)
        self._set_combo_value(self.voice_combo, voice)

    def _select_created_voice(self, voice_id: str, name: str, *, previous: Optional[tuple] = None) -> None:
        """Select a just-created voice on the current provider and save the route with it. When the
        voice is not listed (another model, a listing failure), nothing is saved: the route goes
        back to what it was and the person is told where the voice is."""
        if not str(self.model_combo.currentData() or "").strip() and self.model_combo.count() > 1:
            # Voices are listed per model: take the engine's first model rather than none.
            self.model_combo.blockSignals(True)
            try:
                self.model_combo.setCurrentIndex(1)
            finally:
                self.model_combo.blockSignals(False)
        self._refresh_voice_choices()
        idx = self.voice_combo.findData(voice_id)
        if idx < 0:
            engine = str(self.provider_combo.currentData() or "").strip()
            if previous is not None:
                self._restore_route_combos(previous)
            self._feedback(
                f"Voice created: {name} (on {engine}), but it is not in {engine}'s voice list here, so your route is "
                "unchanged. Reopen the Voice list to look again, or pick it from a route on that engine.",
                tone="warning",
            )
            return
        self.voice_combo.blockSignals(True)
        try:
            self.voice_combo.setCurrentIndex(idx)
        finally:
            self.voice_combo.blockSignals(False)
        self._apply_selection()

    def _refresh_voice_choices(self) -> None:
        row = self._active_row()
        self.voice_combo.blockSignals(True)
        try:
            self.voice_combo.clear()
            if row is None or row.key != "output.voice":
                return
            self.voice_combo.addItem("Engine default voice", "")
            provider = str(self.provider_combo.currentData() or "").strip()
            model = str(self.model_combo.currentData() or "").strip()
            choices = []
            if provider and model:
                try:
                    choices = self._controller.voice_choices(
                        provider=provider, model=model, base_url=self.base_url_edit.text().strip()
                    )
                except Exception as exc:
                    self._feedback(f"Could not list the voices: {_reason(exc)}", tone="warning")
                    choices = []
            for choice in choices or []:
                self.voice_combo.addItem(choice.label, choice.id)
                self._voice_labels[str(choice.id)] = _voice_name_only(choice)
            saved_voice = str((row.options or {}).get("voice") or (row.options or {}).get("profile") or "").strip()
            if saved_voice and provider and provider == str(row.provider or "").strip():
                if self.voice_combo.findData(saved_voice) < 0:
                    self.voice_combo.addItem(
                        f"{self._voice_display_name(saved_voice)} (saved, not listed now)", saved_voice
                    )
                self._set_combo_value(self.voice_combo, saved_voice)
            else:
                self.voice_combo.setCurrentIndex(0)
        finally:
            self.voice_combo.blockSignals(False)
        if choices:
            # The state line and the route's tooltip were written before the names were known.
            state = self._route_state_text(row)
            self.route_state.setText(state)
            item = self.route_list.currentItem()
            if item is not None:
                item.setToolTip(state)

    def _sync_reasoning_options(self) -> None:
        """Build the level buttons once per refresh.

        Never while a route is being selected: rebuilding these widgets inside
        the list's `currentRowChanged` handler aborts the process.
        """
        levels = safe_call(self._controller, "reasoning_levels", default=None) or list(REASONING_EFFORT_LEVELS)
        self._reasoning_options = [("", "Gateway default")] + [
            (lvl, _REASONING_LABELS.get(lvl, lvl)) for lvl in levels
        ]
        self.reasoning_combo.blockSignals(True)
        self.reasoning_combo.clear()
        for value, label in self._reasoning_options:
            self.reasoning_combo.addItem(label, value)
        self.reasoning_combo.blockSignals(False)

    def _refresh_reasoning(self) -> None:
        options = list(getattr(self, "_reasoning_options", None) or [("", "Gateway default")])
        prefs = _prefs(self._controller)
        current = str(safe_attr(prefs, "reasoning_effort", "") or "")
        if current not in dict(options):
            current = ""
        card = self._chat_model_card()
        facts = reasoning_facts(card) if card else {"levels": [], "support": None}
        if card:
            # A saved level this model's card rules out is not shown as chosen, and it is never
            # sent (the kit's usableReasoning; the send-time guard drops it too).
            current = usable_reasoning(current, card)
        model = self.reasoning_combo.model()
        self.reasoning_combo.blockSignals(True)
        for index in range(self.reasoning_combo.count()):
            value = str(self.reasoning_combo.itemData(index) or "")
            usable = not value or (
                facts["support"] is not False and (not facts["levels"] or value in facts["levels"])
            )
            item = model.item(index) if hasattr(model, "item") else None
            if item is not None:
                item.setEnabled(usable)
            self.reasoning_combo.setItemData(
                index, "" if usable else LEVEL_NOT_ADVERTISED, Qt.ToolTipRole
            )
        self.reasoning_combo.setCurrentIndex(max(0, self.reasoning_combo.findData(current)))
        self.reasoning_combo.blockSignals(False)
        self._set_reasoning_note(self._reasoning_caption(current))

    def _set_reasoning_note(self, text: str) -> None:
        """One elided line on screen, the whole sentence in the tooltip."""
        full = str(text or "")
        self._reasoning_full = full
        self.reasoning_note.setToolTip(full)
        self._elide_reasoning_note()

    def _elide_reasoning_note(self) -> None:
        """Elide against the label's REAL width, again on every resize: before
        layout the label reports a placeholder width, so a one-shot elide
        clipped the line with no "…" once it was laid out narrower."""
        full = str(getattr(self, "_reasoning_full", "") or "")
        metrics = QFontMetrics(self.reasoning_note.font())
        width = max(40, self.reasoning_note.contentsRect().width())
        self.reasoning_note.setText(metrics.elidedText(full, Qt.ElideRight, width))

    def _effective_chat_route(self) -> Dict[str, str]:
        """What will serve the next chat turn, answered from what this editor
        ALREADY holds.

        `controller.effective_chat_route()` re-reads the gateway's capability
        defaults, and when that read fails nothing caches the failure — so with
        an unreachable gateway the reasoning caption alone fired several 30 s
        blocking requests per route load, on the GUI thread. The two facts it
        needs are the route row (fetched once by `_build_override_rows`) and the
        stored override (a preferences read), both of which are already here.
        """
        row = next((item for item in self._route_rows if item.key == "output.text"), None)
        if row is not None and row.configured and row.provider and row.model:
            return {"provider": row.provider, "model": row.model, "source": "override"}
        gw = self._gateway_default_row("output.text")
        return {
            "provider": str(getattr(gw, "provider", "") or ""),
            "model": str(getattr(gw, "model", "") or ""),
            "source": "gateway",
        }

    def _chat_model_card(self) -> Optional[Dict[str, Any]]:
        """The capability card of the effective chat model, or None when there is none to read
        (then every level stays selectable: unknown is not unsupported)."""
        model = str(self._effective_chat_route().get("model") or "").strip()
        card = safe_call(self._controller, "model_capabilities", model, default=None) if model else None
        return dict(card) if isinstance(card, dict) and card else None

    def _reasoning_caption(self, current: str) -> str:
        route = self._effective_chat_route()
        provider = str(route.get("provider") or "").strip()
        model = str(route.get("model") or "").strip()
        source = "this app's override" if route.get("source") == "override" else "the gateway default"
        if not model:
            target = "the gateway's default chat model"
        else:
            target = f"{provider + ' / ' if provider else ''}{model} ({source})"
        card = self._chat_model_card() if model else None
        lines = [f"Applies to {target}."]
        if card:
            facts = reasoning_facts(card)
            current = usable_reasoning(current, card)
            if facts["support"] is False:
                lines.append("This model does not report reasoning support, so no level is sent.")
            elif facts["levels"]:
                lines.append(f"This model reports reasoning levels {', '.join(facts['levels'])}.")
            elif facts["support"] is True:
                lines.append("This model reports reasoning support; the level is passed as a best-effort hint.")
        elif model:
            lines.append("No capability card for this model; AbstractCore maps an unsupported level to the nearest one it can honor.")
        if current:
            lines.append(f"Currently sending: {_REASONING_LABELS.get(current, current)}.")
        return " ".join(lines)

    def _on_reasoning_combo_changed(self, _index: int) -> None:
        if bool(getattr(self, "_loading_route", False)):
            return
        self._on_reasoning_changed(str(self.reasoning_combo.currentData() or ""))

    def _on_reasoning_changed(self, value: str) -> None:
        if _update_prefs(self._controller, reasoning_effort=value):
            self._feedback("Saved on this device." if value else "Following the gateway default.")
            self.changed.emit()
        else:
            self._feedback("Not saved. The reasoning effort could not be stored.", tone="error")
        prefs = _prefs(self._controller)
        self._set_reasoning_note(self._reasoning_caption(str(safe_attr(prefs, "reasoning_effort", value) or "")))

    def _refresh_speculation(self) -> None:
        self._speculation_epoch += 1
        epoch = self._speculation_epoch
        self._apply_speculation_payload(epoch, {})
        route = self._effective_chat_route()
        fetch = getattr(self._controller, "execution_capabilities", None)
        if not callable(fetch) or not route.get("model"):
            return
        self._show_speculation(speculation_view({}, loading=True))
        # Discovery is read-only and stays off the Qt thread. Stale results from
        # another provider/model selection can never replace the current choices.
        def discover():
            try:
                payload = fetch(route.get("provider", ""), route["model"])
            except Exception as exc:
                payload = {"error": str(exc)}
            try:
                self._speculation_loaded.emit(epoch, payload)
            except RuntimeError:
                pass  # Widget closed while the read was in flight.
        threading.Thread(target=discover, name="assistant-mtp-discovery", daemon=True).start()

    def _apply_speculation_payload(self, epoch: int, payload: Any) -> None:
        if epoch != self._speculation_epoch:
            return
        current = safe_attr(_prefs(self._controller), "speculation", None)
        self._show_speculation(speculation_view(payload, current))

    def _show_speculation(self, view: Dict[str, Any]) -> None:
        """Operator rule 2026-11-07 (the kit's SpeculationSelect): Off and the depths are offered
        only when the SELECTED model's capability card says MTP is supported. Otherwise the list
        sits disabled on "Gateway default" and says why; a saved depth the model cannot use is
        not shown as chosen (and the send-time guard never sends it)."""
        self.speculation_combo.blockSignals(True)
        self.speculation_combo.clear()
        selected = 0
        for index, (value, label) in enumerate(view["choices"]):
            self.speculation_combo.addItem(label, value)
            if value is not None and value == view["selected"]:
                selected = index
        self.speculation_combo.setCurrentIndex(selected)
        self.speculation_combo.blockSignals(False)
        self._speculation_supported = bool(view["enabled"])
        self.speculation_combo.setEnabled(self._speculation_supported)
        self.speculation_combo.setProperty("speculationState", view["state"])
        self.speculation_note.setText(view["note"])
        self.speculation_note.setVisible(bool(view["note"]))
        self.speculation_detail.setText(view["detail"])
        self.speculation_details_button.setVisible(bool(view["detail"]))
        self._show_speculation_detail(self.speculation_details_button.isChecked())

    def _show_speculation_detail(self, shown: bool) -> None:
        """The disclosure says its state: "▸" closed, "▾" open."""
        has_detail = bool(self.speculation_detail.text())
        open_ = bool(shown) and has_detail
        self.speculation_details_button.setText(("▾ " if open_ else "▸ ") + "Technical details")
        self.speculation_details_button.setAccessibleName(
            "Hide the technical details" if open_ else "Show the technical details"
        )
        self.speculation_detail.setVisible(open_)

    def _on_speculation_changed(self, _index: int) -> None:
        value = self.speculation_combo.currentData()
        if _update_prefs(self._controller, speculation=value):
            self._feedback("Saved on this device." if value is not None else "Following the gateway default.")
            self.changed.emit()
        else:
            self._feedback("Not saved. The MTP override could not be stored.", tone="error")

    def _feedback(self, text: str, *, tone: str = "") -> None:
        self.route_feedback.setText(str(text or ""))
        self.route_feedback.setProperty("tone", tone or "")
        self.route_feedback.style().unpolish(self.route_feedback)
        self.route_feedback.style().polish(self.route_feedback)

    def _apply_route_specific_state(self, row: CapabilityRouteRow) -> None:
        is_chat = row.key == "output.text"
        for widget in (self.reasoning_label, self.reasoning_combo, self.reasoning_note,
                       self.speculation_label, self.speculation_combo, self.speculation_note_box):
            widget.setVisible(is_chat)
        if is_chat:
            self._refresh_reasoning()
            self._refresh_speculation()
        is_voice = row.key == "output.voice"
        self.voice_label.setVisible(is_voice)
        self.voice_combo.setVisible(is_voice)
        self.create_voice_button.setVisible(is_voice)
        self.sample_button.setVisible(is_voice)
        if not is_voice:
            self.voice_sample.stop()
        self._show_voice_sample()
        if is_voice:
            self._refresh_voice_choices()

    def _apply_advanced_visibility(self) -> None:
        """The base URL row exists for the routes it reaches (chat) only."""
        row = self._active_row()
        visible = row is not None and row.key in _BASE_URL_ROUTES
        self.base_url_label.setVisible(visible)
        self.base_url_edit.setVisible(visible)

    def _merged_options(self) -> Dict[str, Any]:
        row = self._active_row()
        if row is None:
            return {}
        options: Dict[str, Any] = {}
        try:
            parsed = safe_call(self._controller, "parse_options", self.options_edit.toPlainText(), default=None)
            if isinstance(parsed, dict):
                options = dict(parsed)
        except Exception:
            options = {}
        if row.key == "output.voice":
            voice = str(self.voice_combo.currentData() or "").strip()
            if voice:
                options["voice"] = voice
            else:
                options.pop("voice", None)
                options.pop("profile", None)
        return options

    # ------------------------------------------------------------------ actions

    def _apply_selection(self) -> None:
        """Make what is on screen true, now.

        There is no Apply button, so there is no window in which the lists say
        one thing and the next request does another. The rule is the one the
        override channel already enforces: an override is a provider AND a
        model, and anything less means "follow the gateway".
        """
        row = self._active_row()
        if row is None:
            return
        provider = str(self.provider_combo.currentData() or "").strip()
        model = str(self.model_combo.currentData() or "").strip()
        if not provider:
            self._clear_override(note="Following the gateway default.")
            return
        if not model:
            # A half-pin is dropped by the override channel, so storing one
            # would show a pin that never rides a request.
            if self._models_loaded:
                note = f"Choose a model to run on {provider}, or set Provider back to “{self._GATEWAY_DEFAULT}”."
            else:
                because = f" ({self._catalog_unread})" if self._catalog_unread else ""
                note = f"No models to list for {provider}{because}. Open the Model list again to retry."
            self._clear_override(note=note, tone="warning")
            return
        try:
            self._controller.save_route_override(
                route_key=row.key,
                provider=provider,
                model=model,
                base_url=self.base_url_edit.text().strip() if row.key in _BASE_URL_ROUTES else "",
                options=self._merged_options(),
            )
        except Exception as exc:
            self._feedback(f"Not saved. {exc}", tone="error")
            return
        self._after_change(f"This app now uses {provider} / {model}.")

    def _clear_override(self, *, note: str, tone: str = "") -> None:
        row = self._active_row()
        if row is None:
            return
        if not row.configured:
            # Nothing stored: say where we stand without pretending to act.
            self._feedback(note, tone=tone)
            return
        try:
            self._controller.clear_route_override(route_key=row.key)
        except Exception as exc:
            self._feedback(f"Could not clear this override: {exc}", tone="error")
            return
        self._after_change(note or "Following the gateway default.", tone=tone)

    def _after_change(self, note: str, tone: str = "") -> None:
        """Repaint what the change affected — WITHOUT re-reading the gateway.

        A full refresh is an HTTP round trip and rebuilds every combo; doing
        that on each selection would fight the user's next click and, offline,
        would replace a working page with an empty one.
        """
        idx = int(self.route_list.currentRow())
        if 0 <= idx < len(self._route_rows):
            row = self._route_rows[idx]
            override = safe_call(self._controller, "route_override", row.key, default=None) or {}
            options = override.get("options") if isinstance(override.get("options"), dict) else {}
            updated = dataclasses.replace(
                row,
                provider=str(override.get("provider") or ""),
                model=str(override.get("model") or ""),
                base_url=str(override.get("base_url") or ""),
                options=dict(options or {}),
                configured=bool(override),
            )
            self._route_rows[idx] = updated
            item = self.route_list.item(idx)
            if item is not None:
                item.setIcon(self._route_dot_icon(configured=bool(updated.configured)))
                item.setToolTip(self._route_state_text(updated))
            self.route_state.setText(self._route_state_text(updated))
            if updated.key == "output.text":
                # The reasoning caption names the model it applies to.
                self._set_reasoning_note(self._reasoning_caption(str(self.reasoning_combo.currentData() or "")))
                # MTP depth and the reasoning LEVELS are properties of the
                # provider/model just chosen, not of the page. Both were
                # discovered ONLY in `_load_selected_route`, so repainting the
                # caption here while leaving the combos alone left them
                # answering for the PREVIOUS route: with no override yet that
                # route is provider "", which the gateway reports as
                # `native_mtp_backend_unavailable` with no depths -- so picking
                # an MLX model with an MTP head offered nothing but "Off" until
                # the page was closed and reopened.
                # `_refresh_speculation` fetches off the GUI thread; the
                # capability card `_refresh_reasoning` reads is controller-cached.
                self._refresh_reasoning()
                self._refresh_speculation()
        self._feedback(note, tone=tone)
        self.changed.emit()

    def _set_combo_value(self, combo: QComboBox, value: str) -> None:
        target = str(value or "").strip()
        if not target:
            return
        idx = combo.findData(target)
        if idx < 0:
            idx = combo.findText(target)
        if idx >= 0:
            combo.setCurrentIndex(idx)


__all__ = ["OVERRIDE_ROUTE_LABELS", "RouteOverrideEditor", "json_dumps"]
