"""Right column of the « Heures » tab: balances, points to check, codes and calendar.

The mini calendar is the planning's own, at the bottom of the column as in the planning:
it tints the week being edited and marks the days that hold hours (darker for nights).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from projectflow.core.heures.checks import Issue
from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.models import format_hours
from projectflow.ui.planning.mini_calendar import MiniCalendar
from projectflow.ui.widgets.industry import button, label

ISSUE_ROLE = Qt.ItemDataRole.UserRole + 1
PANEL_WIDTH = 300


def _card(*widgets: QWidget) -> QFrame:
    frame = QFrame()
    frame.setProperty("role", "cell")
    frame.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 12)
    layout.setSpacing(2)
    for widget in widgets:
        layout.addWidget(widget)
    return frame


ABSENCES: Final = (
    (EntryCode.CONGE, "Congé"),
    (EntryCode.FERIE, "Férié"),
    (EntryCode.MALADIE, "Maladie"),
    (EntryCode.ABSENT, "Absent"),
)
"""The whole-day absences set with one click."""


class HeuresSidePanel(QWidget):
    issue_chosen = Signal(object)
    """The ``Issue`` clicked in the list."""
    code_chosen = Signal(object)
    """The ``EntryCode`` of the absence button clicked."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedWidth(PANEL_WIDTH)
        self.balance_value = label("—", "num-xl")
        self.balance_detail = label("", "small", wrap=True)
        self.vacation_value = label("—", "num-lg")
        self.vacation_detail = label("", "small", wrap=True)
        self.absence_buttons: dict[EntryCode, QPushButton] = {}
        absences = QGridLayout()
        absences.setContentsMargins(0, 0, 0, 0)
        absences.setSpacing(8)
        for position, (code, text) in enumerate(ABSENCES):
            absence = button(text)
            absence.setMinimumHeight(40)
            absence.setToolTip(f"{text} : toute la journée sélectionnée")
            absence.clicked.connect(
                lambda _checked=False, chosen=code: self.code_chosen.emit(chosen)
            )
            self.absence_buttons[code] = absence
            absences.addWidget(absence, position // 2, position % 2)
        self.issues_title = label("Points à vérifier", "h5")
        self.issues = QListWidget()
        self.issues.setProperty("role", "rail")
        self.issues.setWordWrap(True)
        self.issues.setAccessibleName("Points à vérifier")
        self.issues.itemActivated.connect(self._choose)
        self.issues.itemClicked.connect(self._choose)
        self.calendar = MiniCalendar(accessible_name="Calendrier de la fiche d'heures")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(
            _card(label("Solde heures sup.", "kicker"), self.balance_value, self.balance_detail)
        )
        layout.addWidget(
            _card(label("Vacances", "kicker"), self.vacation_value, self.vacation_detail)
        )
        layout.addWidget(label("Journée d'absence", "h5"))
        layout.addLayout(absences)
        layout.addWidget(self.issues_title)
        layout.addWidget(self.issues, 1)
        layout.addWidget(self.calendar)

    def set_balances(
        self, *, balance: float, report: float, vacation_left: float, vacation_days: float
    ) -> None:
        self.balance_value.setText(f"{format_hours(balance)} h")
        self.balance_detail.setText(f"Report de l'an passé : {format_hours(report)} h · base 40 h")
        used = vacation_days - vacation_left
        if vacation_days:
            self.vacation_value.setText(f"{format_hours(vacation_left)} j restants")
            self.vacation_detail.setText(
                f"{format_hours(used)} j pris sur {format_hours(vacation_days)}"
            )
        else:
            self.vacation_value.setText(f"{format_hours(used)} j pris")
            self.vacation_detail.setText("Jours de vacances de l'année non renseignés")

    def set_issues(self, issues: Sequence[Issue]) -> None:
        self.issues.clear()
        count = len(issues)
        self.issues_title.setText(f"{count} point{'s' if count > 1 else ''} à vérifier")
        self.issues_title.setVisible(bool(count))
        for issue in issues:
            item = QListWidgetItem(f"{issue.day:%d.%m} — {issue.text}")
            item.setData(ISSUE_ROLE, issue)
            item.setToolTip(issue.text)
            self.issues.addItem(item)

    def set_calendar(self, week: date, days: set[date], nights: set[date], today: date) -> None:
        self.calendar.set_today(today)
        self.calendar.set_marked_days(days - nights, nights)
        self.calendar.set_period(week, week + (date.resolution * 6))

    def _choose(self, item: QListWidgetItem) -> None:
        issue = item.data(ISSUE_ROLE)
        if isinstance(issue, Issue):
            self.issue_chosen.emit(issue)
