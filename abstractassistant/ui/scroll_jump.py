"""The transcript's jump buttons (operator 2026-11-28; the web kit's ``ChatThread`` has the same).

Two round buttons at the bottom right of a scroll area's viewport, "Go to the beginning" above
"Go to the latest". The person's own scrolling shows them (the wheel or trackpad over the
viewport, and the scroll bar's actions: dragging it, clicking its track, the scroll keys); they
hide ``JUMP_HIDE_MS`` after the last of it unless the pointer or the keyboard focus is on them.
Each is hidden when the view is already at its end. Programmatic scrolling (``setValue``: the
transcript following its bottom) never shows them. They appear and disappear without animation,
so a reduced-motion preference has nothing to reduce.

A chat thread gets them with ``install_jump_buttons`` (the conversation and an automation's runs
alike): it keeps ``JUMP_GUTTER`` free at the right of the thread's layout, so the buttons sit in it
and cover no message and none of its actions, and ``thread_width`` is the width the thread's
messages are sized from — the same rule in every chat, so their bubble edges match.
"""

from __future__ import annotations

from PyQt5.QtCore import QEvent, QSize, Qt, QTimer
from PyQt5.QtWidgets import QAbstractScrollArea, QApplication, QLayout, QToolButton, QVBoxLayout, QWidget

from ..icons import symbol_icon

#: The buttons' words: their tooltips and accessible names (the web kit's ``CHAT_JUMP_WORDS``).
JUMP_WORDS = {"start": "Go to the beginning", "end": "Go to the latest"}
#: How long the buttons stay after the person stops scrolling (the web kit's ``CHAT_JUMP_HIDE_MS``).
JUMP_HIDE_MS = 1400
#: The buttons' size, and the room the scroll area keeps free at its right for them.
JUMP_BUTTON_PX = 28
JUMP_MARGIN_PX = 4
JUMP_GUTTER = JUMP_BUTTON_PX + 2 * JUMP_MARGIN_PX
#: Pixels from an end that still count as at it.
_EDGE_PX = 4


def install_jump_buttons(area: QAbstractScrollArea, layout: QLayout) -> "ScrollJumpButtons":
    """The jump buttons on a chat thread: ``area`` scrolls ``layout``'s messages."""
    margins = layout.contentsMargins()
    layout.setContentsMargins(margins.left(), margins.top(), JUMP_GUTTER, margins.bottom())
    return ScrollJumpButtons(area)


def thread_width(viewport_width: int) -> int:
    """The width a chat thread's messages are sized from: its viewport less the buttons' gutter."""
    return max(0, int(viewport_width) - JUMP_GUTTER)


class ScrollJumpButtons(QWidget):
    """The jump buttons over ``area``'s viewport (a child of ``area``, outside what scrolls)."""

    def __init__(self, area: QAbstractScrollArea) -> None:
        super().__init__(area)
        self.setObjectName("scrollJump")
        self._area = area
        self._bar = area.verticalScrollBar()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.beginning_button = self._button("jump-to-beginning", JUMP_WORDS["start"], self.jump_to_beginning)
        self.latest_button = self._button("jump-to-latest", JUMP_WORDS["end"], self.jump_to_latest)
        layout.addWidget(self.beginning_button)
        layout.addWidget(self.latest_button)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(JUMP_HIDE_MS)
        self._hide_timer.timeout.connect(self._hide_unless_held)
        # The person's scrolling: the scroll bar's own actions, and the wheel over the viewport
        # (the area's wheel handling sets the value directly, which is not an action).
        # Bound methods (never lambdas): Qt drops the connections when this widget is destroyed.
        self._bar.actionTriggered.connect(self._on_action)
        self._bar.valueChanged.connect(self._on_change)
        self._bar.rangeChanged.connect(self._on_change)
        self._viewport = area.viewport()
        self._viewport.installEventFilter(self)
        area.installEventFilter(self)
        self.hide()

    def _button(self, icon: str, words: str, action) -> QToolButton:
        button = QToolButton(self)
        button.setObjectName("scrollJumpButton")
        button.setIcon(symbol_icon(icon, size=16))
        button.setIconSize(QSize(16, 16))
        button.setFixedSize(JUMP_BUTTON_PX, JUMP_BUTTON_PX)
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip(words)
        button.setAccessibleName(words)
        button.clicked.connect(action)
        return button

    # ── What the person does ──────────────────────────────────────────────────────────────────

    def person_scrolled(self) -> None:
        """Show the buttons (those not at their end) and hide them a moment later."""
        self._hide_timer.start()
        if self._sync():
            self._place()
            self.show()
            self.raise_()

    def jump_to_beginning(self) -> None:
        self._bar.setValue(self._bar.minimum())

    def jump_to_latest(self) -> None:
        # At the bottom, a transcript that follows its bottom follows again.
        self._bar.setValue(self._bar.maximum())

    # ── Internals ─────────────────────────────────────────────────────────────────────────────

    def _on_action(self, _action: int) -> None:
        self.person_scrolled()

    def _on_change(self, *_values: int) -> None:
        self._sync()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        # Only cached references here: this also runs while the area is being torn down.
        kind = event.type()
        if watched is self._viewport and kind == QEvent.Wheel:
            # Before the area scrolls: `valueChanged` then updates which buttons show.
            self.person_scrolled()
        elif watched is self._area and kind == QEvent.Resize and self.isVisible():
            self._place()
        return False

    def _sync(self) -> bool:
        """Hide each button at its end; whether any is left to show."""
        bar = self._bar
        at_top = bar.value() <= bar.minimum() + _EDGE_PX
        at_bottom = bar.value() >= bar.maximum() - _EDGE_PX
        self.beginning_button.setVisible(not at_top)
        self.latest_button.setVisible(not at_bottom)
        any_left = not (at_top and at_bottom)
        if not any_left:
            self.hide()
        elif self.isVisible():
            self._place()
        return any_left

    def _place(self) -> None:
        self.adjustSize()
        viewport = self._area.viewport().geometry()
        self.move(viewport.right() + 1 - JUMP_MARGIN_PX - self.width(),
                  viewport.bottom() + 1 - JUMP_MARGIN_PX - self.height())

    def _held(self) -> bool:
        focus = QApplication.focusWidget()
        return self.underMouse() or (focus is not None and self.isAncestorOf(focus))

    def _hide_unless_held(self) -> None:
        if self._held():
            self._hide_timer.start()
        else:
            self.hide()
