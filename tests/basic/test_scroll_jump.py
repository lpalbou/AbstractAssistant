"""The transcript's jump buttons (operator 2026-11-28): shown by the person's scrolling for a moment,
never by programmatic scrolling, each hidden at its end, in the gutter at the bottom right."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QPoint, QPointF, Qt
from PyQt5.QtGui import QWheelEvent
from PyQt5.QtWidgets import QAbstractSlider, QApplication, QScrollArea, QWidget

from abstractassistant.ui.scroll_jump import (
    JUMP_GUTTER,
    install_jump_buttons,
    thread_width,
    JUMP_HIDE_MS,
    JUMP_MARGIN_PX,
    JUMP_WORDS,
    ScrollJumpButtons,
)

_APP = None


def _area(content_height: int = 2000, area_type=QScrollArea):
    global _APP
    _APP = QApplication.instance() or QApplication([])
    area = area_type()
    area.resize(320, 240)
    content = QWidget()
    content.setFixedSize(320 - JUMP_GUTTER, content_height)
    area.setWidget(content)
    jump = ScrollJumpButtons(area)
    area.show()
    _APP.processEvents()
    return area, jump


def _wheel(area: QScrollArea, delta_y: int) -> None:
    viewport = area.viewport()
    event = QWheelEvent(QPointF(20, 20), QPointF(viewport.mapToGlobal(QPoint(20, 20))), QPoint(0, 0),
                        QPoint(0, delta_y), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
    QApplication.sendEvent(viewport, event)


def _shown(jump: ScrollJumpButtons) -> tuple:
    """(container visible, beginning offered, latest offered)."""
    return jump.isVisible(), not jump.beginning_button.isHidden(), not jump.latest_button.isHidden()


@pytest.mark.basic
def test_words_and_delay_are_the_web_kits() -> None:
    _area_, jump = _area()
    assert JUMP_WORDS == {"start": "Go to the beginning", "end": "Go to the latest"}
    assert JUMP_HIDE_MS == 1400
    assert jump.beginning_button.toolTip() == jump.beginning_button.accessibleName() == "Go to the beginning"
    assert jump.latest_button.toolTip() == jump.latest_button.accessibleName() == "Go to the latest"


@pytest.mark.basic
def test_programmatic_scrolling_never_shows_them() -> None:
    area, jump = _area()
    bar = area.verticalScrollBar()
    bar.setValue(bar.maximum())  # the transcript following its bottom
    bar.setValue(bar.maximum() // 2)
    assert not jump.isVisible()


@pytest.mark.basic
def test_the_persons_scroll_shows_them_each_hidden_at_its_end() -> None:
    area, jump = _area()
    bar = area.verticalScrollBar()
    # At the top, a scroll-bar action (the scroll keys, the track, a drag): only "latest".
    bar.triggerAction(QAbstractSlider.SliderSingleStepSub)
    assert _shown(jump) == (True, False, True)
    bar.triggerAction(QAbstractSlider.SliderPageStepAdd)
    assert _shown(jump) == (True, True, True)
    bar.triggerAction(QAbstractSlider.SliderToMaximum)
    assert _shown(jump) == (True, True, False)


@pytest.mark.basic
def test_the_wheel_over_the_transcript_shows_them() -> None:
    # The conversation's own scroll area: its wheel handling only sets the value (no scroll-bar
    # action), so the viewport's wheel filter is what shows the buttons.
    from abstractassistant.app import DampedScrollArea

    area, jump = _area(area_type=DampedScrollArea)
    _wheel(area, -240)
    assert area.verticalScrollBar().value() > 0
    assert _shown(jump) == (True, True, True)


@pytest.mark.basic
def test_content_shorter_than_the_view_shows_nothing() -> None:
    area, jump = _area(content_height=100)
    _wheel(area, -240)
    assert not jump.isVisible()


@pytest.mark.basic
def test_they_hide_a_moment_after_unless_pointed_at() -> None:
    area, jump = _area()
    area.verticalScrollBar().triggerAction(QAbstractSlider.SliderPageStepAdd)
    assert jump._hide_timer.isActive() and jump._hide_timer.interval() == JUMP_HIDE_MS
    jump.underMouse = lambda: True  # pointed at: kept, and asked again later
    jump._hide_timer.timeout.emit()
    assert jump.isVisible() and jump._hide_timer.isActive()
    jump.underMouse = lambda: False
    jump._hide_timer.timeout.emit()
    assert not jump.isVisible()


@pytest.mark.basic
def test_the_buttons_jump_to_each_end() -> None:
    area, jump = _area()
    bar = area.verticalScrollBar()
    bar.triggerAction(QAbstractSlider.SliderPageStepAdd)
    jump.latest_button.click()
    assert bar.value() == bar.maximum()
    assert _shown(jump) == (True, True, False)
    jump.beginning_button.click()
    assert bar.value() == bar.minimum()
    assert _shown(jump) == (True, False, True)


@pytest.mark.basic
def test_they_sit_at_the_bottom_right_in_the_gutter() -> None:
    area, jump = _area()
    area.verticalScrollBar().triggerAction(QAbstractSlider.SliderPageStepAdd)
    viewport = area.viewport().geometry()
    frame = jump.geometry()
    assert frame.right() == viewport.right() - JUMP_MARGIN_PX
    assert frame.bottom() == viewport.bottom() - JUMP_MARGIN_PX
    assert frame.left() >= viewport.right() + 1 - JUMP_GUTTER
    # One above the other: beginning above latest.
    assert jump.beginning_button.geometry().bottom() < jump.latest_button.geometry().top()


@pytest.mark.basic
def test_install_keeps_the_gutter_and_the_thread_width_leaves_it() -> None:
    from PyQt5.QtWidgets import QVBoxLayout

    global _APP
    _APP = QApplication.instance() or QApplication([])
    area = QScrollArea()
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(3, 4, 0, 5)
    area.setWidget(host)
    jump = install_jump_buttons(area, layout)
    margins = layout.contentsMargins()
    assert (margins.left(), margins.top(), margins.right(), margins.bottom()) == (3, 4, JUMP_GUTTER, 5)
    assert isinstance(jump, ScrollJumpButtons) and jump.parent() is area
    assert thread_width(500) == 500 - JUMP_GUTTER and thread_width(10) == 0


@pytest.mark.basic
def test_the_automation_thread_has_the_same_buttons() -> None:
    """Every chat (operator 2026-11-28): an automation's runs thread too, shown by a scroll and
    hidden after the delay, with the chat's gutter."""
    from abstractassistant.ui.automations import AutomationView

    global _APP
    _APP = QApplication.instance() or QApplication([])
    view = AutomationView(render_turn=lambda *a, **k: None, bubble_width=lambda w, role: w)
    view.resize(400, 300)
    for _ in range(40):
        filler = QWidget()
        filler.setFixedHeight(40)
        view.list_layout.addWidget(filler)
    view.show()
    _APP.processEvents()
    jump = view.jump
    assert view.list_layout.contentsMargins().right() == JUMP_GUTTER
    assert view.list_width() == thread_width(view.scroll.viewport().width())
    assert not jump.isVisible()
    view.scroll.verticalScrollBar().triggerAction(QAbstractSlider.SliderPageStepAdd)
    assert _shown(jump) == (True, True, True)
    assert jump._hide_timer.interval() == JUMP_HIDE_MS
    jump.underMouse = lambda: False
    jump._hide_timer.timeout.emit()
    assert not jump.isVisible()
    view.close()
