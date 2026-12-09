"""Entering a night: its evening, start, end and unpaid pause; the hours follow."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Final

from PySide6.QtCore import QTime
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from projectflow.core.heures.models import NightSpan, TimeEntry, format_hours
from projectflow.core.heures.nights import (
    default_night,
    night_from_clock,
    night_problem,
    split_night,
)
from projectflow.core.heures.projects import ProjectDirectory, short_number
from projectflow.core.planning.night import night_allowed
from projectflow.core.planning.walltime import MINUTES_PER_DAY, MINUTES_PER_HOUR
from projectflow.ui.widgets.industry import label

WEEKDAY_NAMES: Final = ("Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche")
RULES: Final = (
    "À la demi-heure ou au quart d'heure. Une nuit commence entre 18:00 et 06:00, finit à "
    "06:30 au plus tard, du lundi au jeudi soir. Le jour même, le travail de jour s'arrête "
    "8 h avant la nuit : matin jusqu'à 11:30 pour une nuit à 19:30. Le repos n'est pas payé."
)


def _time(minutes: int) -> QTime:
    minutes %= MINUTES_PER_DAY
    return QTime(minutes // MINUTES_PER_HOUR, minutes % MINUTES_PER_HOUR)


def _minutes(value: QTime) -> int:
    return value.hour() * MINUTES_PER_HOUR + value.minute()


class NightDialog(QDialog):
    """Create or change one night line of a week."""

    REMOVE: Final = 2

    def __init__(
        self,
        days: Sequence[date],
        *,
        day: date,
        entry: TimeEntry | None,
        projects: ProjectDirectory,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Nuit" if entry is None else "Modifier la nuit")
        self._projects = projects
        self._entry = entry
        night = entry.night if entry is not None and entry.night else default_night(day)
        self.evening = QComboBox()
        self._days = [d for d in days if night_allowed(d)] or [day]
        for item in self._days:
            following = WEEKDAY_NAMES[(item.weekday() + 1) % 7].lower()
            self.evening.addItem(f"{WEEKDAY_NAMES[item.weekday()]} {item:%d.%m} → {following}")
        self.evening.setCurrentIndex(self._days.index(day) if day in self._days else 0)
        self.number = QLineEdit(short_number(entry.project) if entry and entry.project else "")
        self.number.setPlaceholderText("n° de projet")
        self.start = self._time_edit(night.start)
        self.end = self._time_edit(night.end)
        self.pause = self._time_edit(night.pause)
        self.pause.setDisplayFormat("H:mm")
        self.result_label = label("", "num-lg")
        self.detail_label = label("", "small")
        self.error_label = label("", tone="error", wrap=True)
        form = QFormLayout()
        form.addRow("Soir du", self.evening)
        form.addRow("N° projet", self.number)
        form.addRow("Début", self.start)
        form.addRow("Fin (lendemain)", self.end)
        form.addRow("Pause non payée", self.pause)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.ok_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        if entry is not None:
            remove = QPushButton("Supprimer la nuit")
            remove.setProperty("variant", "danger")
            buttons.addButton(remove, QDialogButtonBox.ButtonRole.DestructiveRole)
            remove.clicked.connect(lambda: self.done(self.REMOVE))
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.result_label)
        layout.addWidget(self.detail_label)
        layout.addWidget(self.error_label)
        layout.addWidget(label(RULES, "small", wrap=True))
        layout.addWidget(buttons)
        for widget in (self.start, self.end, self.pause):
            widget.timeChanged.connect(self._refresh)
        self.evening.currentIndexChanged.connect(self._refresh)
        self._refresh()

    @staticmethod
    def _time_edit(minutes: int) -> QTimeEdit:
        edit = QTimeEdit(_time(minutes))
        edit.setDisplayFormat("HH:mm")
        return edit

    def day(self) -> date:
        return self._days[self.evening.currentIndex()]

    def night(self) -> NightSpan:
        return night_from_clock(
            _minutes(self.start.time()), _minutes(self.end.time()), _minutes(self.pause.time())
        )

    def entry(self) -> TimeEntry:
        """Return the night line as entered (a new line, or the changed one)."""
        night = self.night()
        project = self._projects.resolve(self.number.text())
        base = self._entry or TimeEntry(day=self.day())
        return base.with_changes(
            day=self.day(), project=project, code=None, night=night, hours=night.hours, issue=""
        )

    def _refresh(self) -> None:
        night = self.night()
        problem = night_problem(self.day(), night)
        split = split_night(night)
        self.result_label.setText(f"= {format_hours(night.hours)} h")
        self.detail_label.setText(
            f"{format_hours(split.evening)} h de soir (avant 20:00) · "
            f"{format_hours(split.night)} h de nuit"
        )
        self.error_label.setText(problem or "")
        self.error_label.setVisible(problem is not None)
        if self.ok_button is not None:
            self.ok_button.setEnabled(problem is None)
