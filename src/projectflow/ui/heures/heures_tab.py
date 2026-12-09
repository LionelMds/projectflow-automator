"""The « Heures » tab: people along the top, the ledger, balances and calendar on the right.

Made for people who only want to type their hours: no text to read, the current week
open, one empty line ready under every day, big buttons for a day off, « Annuler » for
a slip.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from projectflow.core.heures.checks import Issue, sheet_issues
from projectflow.core.heures.codes import EntryCode, code_info
from projectflow.core.heures.models import PersonSheet, TimeEntry
from projectflow.core.heures.projects import ProjectDirectory
from projectflow.core.heures.weeks import monday_of, overtime_balance, vacation_left
from projectflow.ui.heures.ledger import MONTHS, LedgerView, week_range
from projectflow.ui.heures.night_dialog import NightDialog
from projectflow.ui.heures.side_panel import HeuresSidePanel
from projectflow.ui.widgets.industry import button, label, rule

UNDO_DEPTH: Final = 30
RECENT_NUMBERS: Final = 6
DAYS_PER_WEEK: Final = 7
SATURDAY: Final = 5
WEEKDAY_NAMES: Final = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
CHIP_STYLE: Final = "font-size: 15px; padding: 7px 16px;"
"""People's buttons: bigger than the usual chips, easy to hit."""


def week_caption(monday: date) -> str:
    """``Semaine 49 · 30 novembre - 4 décembre`` (with an en dash), Monday to Friday."""
    friday = monday + timedelta(days=4)
    first = f"{monday.day} {MONTHS[monday.month - 1]}" if monday.month != friday.month else ""
    span = f"{first or monday.day} \N{EN DASH} {friday.day} {MONTHS[friday.month - 1]}"
    return f"Semaine {monday.isocalendar().week} · {span}"


class HeuresTab(QWidget):
    sheet_changed = Signal(object)
    """A ``PersonSheet`` edited in the ledger, to save."""
    person_changed = Signal(str)
    """Worksheet name of the person now shown (remembered for next time)."""
    add_person_requested = Signal()
    import_requested = Signal()
    project_report_requested = Signal()
    """« Heures par projet » asked for: everyone's hours on some project numbers."""
    reload_requested = Signal()
    open_workbook_requested = Signal()
    create_workbook_requested = Signal()
    choose_workbook_requested = Signal()
    link_workbook_requested = Signal()

    def __init__(self, parent: QWidget | None = None, *, today: date | None = None) -> None:
        super().__init__(parent)
        self.setProperty("pfRoot", "true")
        self._today = today or date.today()
        self._sheets: dict[str, PersonSheet] = {}
        self._current = ""
        self._projects = ProjectDirectory()
        self._undo: dict[str, list[PersonSheet]] = {}

        self.people_group = QButtonGroup(self)
        self.people_group.setExclusive(True)
        self.people_group.idClicked.connect(self._on_person_clicked)
        self.people_row = QHBoxLayout()
        self.people_row.setSpacing(6)
        self._excel_mode = False
        self._office_poste = True
        self.add_person_button = button("+ Personne", "ghost")
        self.add_person_button.clicked.connect(self.add_person_requested.emit)
        self.night_button = button("Ajouter une nuit", None, icon="moon")
        self.night_button.clicked.connect(self._new_night)
        self.import_button = button("Importer une fiche Excel…")
        self.import_button.clicked.connect(self.import_requested.emit)
        self.report_button = button("Heures par projet…")
        self.report_button.setToolTip(
            "Les heures de chacun sur un n° de projet, ou sur plusieurs regroupés"
        )
        self.report_button.clicked.connect(self.project_report_requested.emit)
        self.reload_button = button("", "icon", icon="refresh")
        self.reload_button.setToolTip("Relire la fiche d'heures")
        self.reload_button.setAccessibleName("Relire la fiche d'heures")
        self.reload_button.clicked.connect(self.reload_requested.emit)
        self.open_button = button("Ouvrir dans Excel", "ghost")
        self.open_button.clicked.connect(self.open_workbook_requested.emit)

        top = QHBoxLayout()
        top.setContentsMargins(28, 12, 28, 12)
        top.setSpacing(6)
        top.addLayout(self.people_row)
        top.addWidget(self.add_person_button)
        top.addStretch(1)
        top.addWidget(self.night_button)
        top.addWidget(self.report_button)
        top.addWidget(self.import_button)
        top.addWidget(self.open_button)
        top.addWidget(self.reload_button)

        self.title = label("", "h2")
        self.status = label("", "accent-text")
        self.status.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        title_row = QHBoxLayout()
        title_row.setSpacing(12)
        title_row.addWidget(self.title)
        title_row.addWidget(self.status, 1)

        self.previous_button = button("", "icon", icon="chevron-left")
        self.previous_button.setToolTip("Semaine précédente")
        self.previous_button.setAccessibleName("Semaine précédente")
        self.previous_button.clicked.connect(lambda: self._step_week(-1))
        self.next_button = button("", "icon", icon="chevron-right")
        self.next_button.setToolTip("Semaine suivante")
        self.next_button.setAccessibleName("Semaine suivante")
        self.next_button.clicked.connect(lambda: self._step_week(1))
        self.week_label = label("", "h4")
        self.today_button = button("Aujourd'hui")
        self.today_button.clicked.connect(self.show_today)
        self.weekend_button = button("+ Samedi")
        self.weekend_button.setToolTip("Ajouter ce jour à la semaine")
        self.weekend_button.clicked.connect(self._add_weekend_day)
        self.undo_button = button("Annuler", None, icon="undo")
        self.undo_button.setToolTip("Annuler la dernière saisie (Ctrl+Z)")
        self.undo_button.clicked.connect(self.undo)
        undo_shortcut = QShortcut(QKeySequence(QKeySequence.StandardKey.Undo), self)
        undo_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        undo_shortcut.activated.connect(self.undo)
        self.week_bar = QWidget()
        week_row = QHBoxLayout(self.week_bar)
        week_row.setContentsMargins(0, 0, 0, 0)
        week_row.setSpacing(8)
        week_row.addWidget(self.previous_button)
        week_row.addWidget(self.next_button)
        week_row.addWidget(self.week_label)
        week_row.addSpacing(8)
        week_row.addWidget(self.today_button)
        week_row.addStretch(1)
        week_row.addWidget(self.weekend_button)
        week_row.addWidget(self.undo_button)

        self.error_banner = label("", tone="error", wrap=True)
        self.error_banner.setProperty("role", "check-box-warn")
        self.error_banner.setMargin(10)
        self.error_banner.setVisible(False)
        self.setup_panel = self._build_setup_panel()
        self.ledger = LedgerView()
        self.ledger.today = self._today
        self.ledger.ledger_model().sheet_edited.connect(self._on_sheet_edited)
        self.ledger.week_changed.connect(self._on_week_changed)
        self.ledger.night_requested.connect(self._on_night_requested)
        self.ledger.search_failed.connect(self._on_search_failed)
        self.ledger.refused.connect(self._on_refused)
        self.side = HeuresSidePanel()
        self.side.issue_chosen.connect(self._on_issue_chosen)
        self.side.code_chosen.connect(self.apply_absence)
        self.side.calendar.day_chosen.connect(
            lambda day: self.ledger.show_day(day, fold_others=True)
        )

        main = QVBoxLayout()
        main.setSpacing(10)
        main.addLayout(title_row)
        main.addWidget(self.week_bar)
        main.addWidget(self.error_banner)
        main.addWidget(self.setup_panel)
        main.addWidget(self.ledger, 1)
        body = QHBoxLayout()
        body.setContentsMargins(28, 18, 28, 18)
        body.setSpacing(28)
        body.addLayout(main, 1)
        body.addWidget(self.side)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(top)
        layout.addWidget(rule())
        layout.addLayout(body, 1)
        self.set_sheets([])

    # -- content --------------------------------------------------------------

    def today(self) -> date:
        return self._today

    def current_sheet(self) -> PersonSheet | None:
        return self._sheets.get(self._current)

    def sheets(self) -> tuple[PersonSheet, ...]:
        """Everyone's timesheet as shown now, edits not yet saved included."""
        return tuple(self._sheets.values())

    def projects(self) -> ProjectDirectory:
        return self._projects

    def set_projects(self, projects: ProjectDirectory) -> None:
        self._projects = projects
        self.ledger.set_projects(projects)
        self._refresh_side()

    def _build_setup_panel(self) -> QFrame:
        panel = QFrame()
        panel.setProperty("role", "notice")
        panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)
        layout.addWidget(label("Choisissez la fiche d'heures", "h4"))
        layout.addWidget(
            label(
                "Choisissez la fiche d'heures Excel : ProjectFlow écrit directement dedans. "
                "Pour une fiche partagée dans OneDrive, collez plutôt son lien "
                "(OneDrive > Partager > Copier le lien).",
                "muted",
                wrap=True,
            )
        )
        self.create_workbook_button = button("Créer un classeur…", "primary")
        self.create_workbook_button.clicked.connect(self.create_workbook_requested.emit)
        self.choose_workbook_button = button("Choisir un classeur existant…")
        self.choose_workbook_button.clicked.connect(self.choose_workbook_requested.emit)
        self.link_workbook_button = button("Coller un lien OneDrive…")
        self.link_workbook_button.clicked.connect(self.link_workbook_requested.emit)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self.create_workbook_button)
        row.addWidget(self.choose_workbook_button)
        row.addWidget(self.link_workbook_button)
        row.addStretch(1)
        layout.addLayout(row)
        self.setup_message = label("", tone="error", wrap=True)
        self.setup_message.setVisible(False)
        layout.addWidget(self.setup_message)
        panel.setVisible(False)
        return panel

    def show_setup(self, *, visible: bool, message: str = "") -> None:
        """Ask for the workbook (no timesheet can be shown nor saved without one)."""
        self.setup_message.setText(message)
        self.setup_message.setVisible(bool(message))
        self.setup_panel.setVisible(visible)
        self.ledger.setVisible(not visible)
        self.week_bar.setVisible(not visible)
        if visible:
            self.title.setText("Fiches d'heures")

    def set_excel_mode(self, *, excel: bool) -> None:
        """Switch to the Excel timesheet: people and imports are then handled in Excel."""
        self._excel_mode = excel
        self._show_admin_actions()

    def set_office_poste(self, *, office: bool) -> None:
        """Keep adding people and importing sheets for the office: the workshop fills hours."""
        self._office_poste = office
        self._show_admin_actions()

    def _show_admin_actions(self) -> None:
        visible = self._office_poste and not self._excel_mode
        self.add_person_button.setVisible(visible)
        self.import_button.setVisible(visible)
        # Hours per project are the office's business (invoicing), Excel sheet or not.
        self.report_button.setVisible(self._office_poste)

    def set_status(self, text: str, *, error: bool = False) -> None:
        """Say where the saving stands, beside the name; an error shows as a banner."""
        self.error_banner.setText(text if error else "")
        self.error_banner.setVisible(error and bool(text))
        self.status.setText("" if error else text)

    def set_sheets(self, sheets: Sequence[PersonSheet], current: str | None = None) -> None:
        self._sheets = {sheet.sheet_name: sheet for sheet in sheets}
        self._undo = {}
        for old in self.people_group.buttons():
            self.people_group.removeButton(old)
            self.people_row.removeWidget(old)
            old.deleteLater()
        for index, sheet in enumerate(sheets):
            chip = button(sheet.sheet_name, "chip")
            chip.setCheckable(True)
            chip.setToolTip(sheet.title)
            chip.setStyleSheet(CHIP_STYLE)
            self.people_group.addButton(chip, index)
            self.people_row.addWidget(chip)
        names = [sheet.sheet_name for sheet in sheets]
        wanted = current or self._current
        self._current = wanted if wanted in names else (names[0] if names else "")
        empty = not sheets
        self.ledger.setEnabled(not empty)
        self.week_bar.setEnabled(not empty)
        self.night_button.setEnabled(not empty)
        self.report_button.setEnabled(not empty)
        self.side.setEnabled(not empty)
        self._show_current()

    def replace_sheet(self, sheet: PersonSheet) -> None:
        """Take a sheet read again (after a save refused or a reload)."""
        self._sheets[sheet.sheet_name] = sheet
        self._undo.pop(sheet.sheet_name, None)
        if sheet.sheet_name == self._current:
            self._show_current(keep_week=True)

    def _on_person_clicked(self, index: int) -> None:
        names = list(self._sheets)
        if 0 <= index < len(names) and names[index] != self._current:
            self._current = names[index]
            self._show_current()
            self.person_changed.emit(self._current)

    def _show_current(self, *, keep_week: bool = False) -> None:
        names = list(self._sheets)
        for index, chip in enumerate(self.people_group.buttons()):
            chip.setChecked(index < len(names) and names[index] == self._current)
        sheet = self._sheets.get(self._current)
        self._refresh_undo()
        if sheet is None:
            self.title.setText("Aucune fiche")
            self.ledger.ledger_model().set_sheet(
                PersonSheet(""), first=self._today, last=self._today
            )
            self._refresh_side()
            return
        self.title.setText(sheet.title)
        week = self.ledger.edited_week() if keep_week else None
        first, last = week_range(sheet, self._today)
        self.ledger.ledger_model().set_sheet(sheet, first=first, last=last)
        self._refresh_side()
        if week is not None:
            self.ledger.set_edited_week(week)
        else:
            # A sheet just opened always shows today: its week on top, its day selected.
            self.ledger.show_day(self._today, fold_others=True)

    # -- weeks ----------------------------------------------------------------

    def show_today(self) -> None:
        self.ledger.show_day(self._today, fold_others=True)
        self.ledger.setFocus()

    def _step_week(self, weeks: int) -> None:
        monday = self.ledger.edited_week() or monday_of(self._today)
        target = monday + timedelta(days=DAYS_PER_WEEK * weeks)
        if self.ledger.ledger_model().week_row(target) >= 0:
            self.ledger.set_edited_week(target, fold_others=True)

    def _weekend_day(self) -> date | None:
        """Return the next weekend day the edited week does not show yet."""
        monday = self.ledger.edited_week() or monday_of(self._today)
        shown = self.ledger.ledger_model().shown_days(monday)
        for offset in (SATURDAY, SATURDAY + 1):
            day = monday + timedelta(days=offset)
            if day not in shown:
                return day
        return None

    def _add_weekend_day(self) -> None:
        day = self._weekend_day()
        if day is None:
            return
        model = self.ledger.ledger_model()
        model.add_day(day)
        blank = model.blank_of(day)
        if blank is not None:
            self.ledger.show_entry(blank.entry_id, edit=True)
        self._refresh_week_bar()

    def _refresh_week_bar(self) -> None:
        monday = self.ledger.edited_week() or monday_of(self._today)
        self.week_label.setText(week_caption(monday))
        day = self._weekend_day()
        self.weekend_button.setVisible(day is not None)
        if day is not None:
            self.weekend_button.setText(f"+ {WEEKDAY_NAMES[day.weekday()].capitalize()}")
        model = self.ledger.ledger_model()
        self.previous_button.setEnabled(model.week_row(monday - timedelta(days=7)) >= 0)
        self.next_button.setEnabled(model.week_row(monday + timedelta(days=7)) >= 0)

    # -- edits ----------------------------------------------------------------

    def _on_sheet_edited(self, sheet: PersonSheet) -> None:
        previous = self._sheets.get(sheet.sheet_name)
        if previous is not None and previous != sheet:
            stack = self._undo.setdefault(sheet.sheet_name, [])
            stack.append(previous)
            del stack[:-UNDO_DEPTH]
        self._sheets[sheet.sheet_name] = sheet
        self._refresh_side()
        self._refresh_undo()
        self.sheet_changed.emit(sheet)

    def undo(self) -> None:
        """Take back the last change made to the sheet shown."""
        stack = self._undo.get(self._current)
        if not stack:
            return
        sheet = stack.pop()
        self._sheets[sheet.sheet_name] = sheet
        self._show_current(keep_week=True)
        self.sheet_changed.emit(sheet)

    def _refresh_undo(self) -> None:
        self.undo_button.setEnabled(bool(self._undo.get(self._current)))

    def apply_absence(self, code: EntryCode) -> None:
        """Make the selected day (today when none is) a day off, then go to the next day."""
        model = self.ledger.ledger_model()
        current = self.ledger.current_entry()
        day = current.day if current is not None else self._today
        target = current if current is not None and current.is_blank else model.blank_of(day)
        if target is None:
            return
        info = code_info(code)
        model.replace_entry(
            target.with_changes(code=code, project="", designation="", hours=info.hours or 0.0)
        )
        self.set_status(f"{info.designation} : {WEEKDAY_NAMES[day.weekday()]} {day:%d.%m}")
        following = model.blank_of(day + timedelta(days=1))
        if following is not None:
            self.ledger.show_entry(following.entry_id)

    def _recents(self, sheet: PersonSheet) -> list[tuple[str, str]]:
        """Numbers of the latest lines, newest first, with the words written beside them."""
        limit = self._today + timedelta(days=DAYS_PER_WEEK)
        found: dict[str, str] = {}
        for entry in reversed(sheet.entries):
            if entry.code is not None or not entry.project or entry.day > limit:
                continue
            if entry.project not in found:
                found[entry.project] = entry.designation or self._projects.designation(
                    entry.project
                )
                if len(found) == RECENT_NUMBERS:
                    break
        return list(found.items())

    def _refresh_side(self) -> None:
        sheet = self._sheets.get(self._current)
        week = self.ledger.edited_week() or monday_of(self._today)
        self._refresh_week_bar()
        if sheet is None:
            self.side.set_balances(balance=0, report=0, vacation_left=0, vacation_days=0)
            self.side.set_issues([])
            self.side.set_calendar(week, set(), set(), self._today)
            self.ledger.set_recents([])
            return
        issues = sheet_issues(sheet)
        self.side.set_balances(
            balance=overtime_balance(sheet),
            report=sheet.hs_report,
            vacation_left=vacation_left(sheet),
            vacation_days=sheet.vacation_days,
        )
        self.side.set_issues(issues)
        days = {entry.day for entry in sheet.entries if entry.hours or entry.code}
        nights = {entry.day for entry in sheet.entries if entry.night is not None}
        self.side.set_calendar(week, days, nights, self._today)
        self.ledger.set_recents(self._recents(sheet))
        self.ledger.ledger_model().set_warnings(
            frozenset(issue.day for issue in issues if not issue.entry_id),
            frozenset(issue.entry_id for issue in issues if issue.entry_id),
        )

    def _on_week_changed(self, monday: date) -> None:
        sheet = self._sheets.get(self._current)
        days = {e.day for e in sheet.entries if e.hours or e.code} if sheet else set()
        nights = {e.day for e in sheet.entries if e.night is not None} if sheet else set()
        self.side.set_calendar(monday, days, nights, self._today)
        self._refresh_week_bar()

    def _on_issue_chosen(self, issue: Issue) -> None:
        if issue.entry_id:
            self.ledger.set_edited_week(issue.day)
            self.ledger.show_entry(issue.entry_id)
        else:
            self.ledger.show_day(issue.day)
        self.ledger.setFocus()

    def _on_search_failed(self, text: str, count: int) -> None:
        if count:
            self.set_status(f"« {text} » : {count} chantiers, choisissez dans la liste.")
        else:
            self.set_status(f"Aucun chantier ne correspond à « {text} ».", error=True)

    def _on_refused(self, column: int, text: str) -> None:
        del column
        self.set_status(f"« {text} » n'est pas accepté ici.", error=True)

    # -- nights ---------------------------------------------------------------

    def _new_night(self) -> None:
        entry = self.ledger.current_entry()
        day = entry.day if entry else self._today
        self._on_night_requested((day, None))

    def _on_night_requested(self, request: tuple[date, TimeEntry | None]) -> None:
        sheet = self._sheets.get(self._current)
        if sheet is None:
            return
        day, entry = request
        monday = monday_of(day)
        dialog = NightDialog(
            [monday + timedelta(days=offset) for offset in range(4)],
            day=day,
            entry=entry,
            projects=self._projects,
            parent=self,
        )
        result = dialog.exec()
        model = self.ledger.ledger_model()
        if result == NightDialog.REMOVE and entry is not None:
            model.remove_entry(entry.entry_id)
        elif result == QDialog.DialogCode.Accepted:
            night_entry = dialog.entry()
            model.replace_entry(night_entry)
            self.ledger.show_entry(night_entry.entry_id)


__all__ = ["HeuresTab", "Qt"]
