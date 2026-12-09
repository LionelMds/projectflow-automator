from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from datetime import date
from typing import Any

import pytest
from openpyxl import Workbook
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QFileDialog, QLineEdit, QMessageBox

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.models import NightSpan, PersonSheet, TimeEntry
from projectflow.core.heures.projects import ProjectChoice, ProjectDirectory
from projectflow.core.heures.workbook import TimesheetWorkbook
from projectflow.core.repertoire_service import RepertoireRow, RepertoireSnapshot
from projectflow.exceptions import ConfigError
from projectflow.ui.heures.controller import HeuresController, HeuresHooks
from projectflow.ui.heures.heures_tab import HeuresTab
from projectflow.ui.heures.ledger import (
    COL_ACTION,
    COL_DESIGNATION,
    COL_HOURS,
    COL_NUMBER,
    ENTRY_ROLE,
    KIND_ROLE,
    RowKind,
)

TODAY = date(2026, 4, 22)
MONDAY = date(2026, 4, 20)

PROJECTS = ProjectDirectory(
    [
        ProjectChoice("2026-5022", "Gilgen Door Systems", "Portes Gilgen"),
        ProjectChoice("2026-4947", "Aéroport", "Couvert P51"),
        ProjectChoice("2026-5066", "Commune", "Dépannage Veyrier"),
    ]
)


def sebastien() -> PersonSheet:
    return PersonSheet("Sébastien", full_name="Sébastien Olivar", hs_report=32.75).with_entries(
        [
            TimeEntry(day=MONDAY, project="2026-4947", hours=7, entry_id="a"),
            TimeEntry(day=MONDAY, project="2026-5022", hours=2.5, entry_id="b"),
            TimeEntry(day=date(2026, 4, 23), designation="RDV Ortiz", hours=0.5, entry_id="c"),
        ]
    )


@pytest.fixture
def tab(qtbot: Any) -> HeuresTab:
    widget = HeuresTab(today=TODAY)
    qtbot.addWidget(widget)
    widget.resize(1440, 900)
    widget.set_projects(PROJECTS)
    widget.set_sheets([sebastien(), PersonSheet("Romain")])
    return widget


def week_rows(tab: HeuresTab) -> list[QModelIndex]:
    model = tab.ledger.ledger_model()
    week = model.index(model.week_row(MONDAY), 0)
    return [model.index(row, COL_NUMBER, week) for row in range(model.rowCount(week))]


def row_for(tab: HeuresTab, day: date) -> QModelIndex:
    for index in week_rows(tab):
        entry = index.data(ENTRY_ROLE)
        if isinstance(entry, TimeEntry) and entry.day == day and entry.is_blank:
            return index
    raise AssertionError(day)


def test_every_weekday_has_a_line_and_dates_are_not_editable(tab: HeuresTab) -> None:
    rows = week_rows(tab)
    days = {index.data(ENTRY_ROLE).day for index in rows}
    assert days == {date(2026, 4, d) for d in range(20, 25)}
    first = rows[0]
    assert not (first.siblingAtColumn(0).flags() & Qt.ItemFlag.ItemIsEditable)
    assert first.flags() & Qt.ItemFlag.ItemIsEditable
    assert first.siblingAtColumn(COL_DESIGNATION).data() == "Couvert P51"
    assert tab.ledger.edited_week() == MONDAY
    assert tab.side.calendar.period() == (MONDAY, date(2026, 4, 26))


def test_typing_a_short_number_fills_the_designation(tab: HeuresTab) -> None:
    changed: list[PersonSheet] = []
    tab.sheet_changed.connect(changed.append)
    model = tab.ledger.ledger_model()
    friday = row_for(tab, date(2026, 4, 24))
    assert model.setData(friday, "5066")
    assert model.setData(row_for_entry(tab, friday), "4", Qt.ItemDataRole.EditRole)
    sheet = changed[-1]
    line = next(e for e in sheet.entries if e.day == date(2026, 4, 24))
    assert line.project == "5066"  # Kept as typed
    assert line.hours == 4
    index = tab.ledger.ledger_model().find_entry(line.entry_id)
    assert index.siblingAtColumn(COL_DESIGNATION).data() == "Dépannage Veyrier"


def row_for_entry(tab: HeuresTab, index: QModelIndex) -> QModelIndex:
    entry = index.data(ENTRY_ROLE)
    found = tab.ledger.ledger_model().find_entry(entry.entry_id)
    return found.siblingAtColumn(COL_HOURS)


def test_code_and_free_designation(tab: HeuresTab) -> None:
    model = tab.ledger.ledger_model()
    tuesday = row_for(tab, date(2026, 4, 21))
    assert model.setData(tuesday, "co")
    leave = next(e for e in model.sheet.entries if e.day == date(2026, 4, 21))
    assert leave.code is EntryCode.CONGE
    assert leave.hours == 8
    designation = model.find_entry("b").siblingAtColumn(COL_DESIGNATION)
    assert model.setData(designation, "Profils finition")
    assert next(e for e in model.sheet.entries if e.entry_id == "b").designation_custom
    assert model.setData(model.find_entry("b").siblingAtColumn(COL_DESIGNATION), "")
    assert not next(e for e in model.sheet.entries if e.entry_id == "b").designation_custom


def test_search_by_letters_writes_the_number(tab: HeuresTab, qtbot: Any) -> None:
    model = tab.ledger.ledger_model()
    thursday = model.find_entry("c")
    delegate = tab.ledger.itemDelegate()
    editor = QLineEdit()
    qtbot.addWidget(editor)
    editor.setText("gilg")
    delegate.setModelData(editor, model, thursday)
    assert next(e for e in model.sheet.entries if e.entry_id == "c").project == "5022"
    failed: list[tuple[str, int]] = []
    tab.ledger.search_failed.connect(lambda text, count: failed.append((text, count)))
    editor.setText("introuvable")
    delegate.setModelData(editor, model, thursday)
    assert failed == [("introuvable", 0)]


def test_every_day_keeps_an_empty_line_ready(tab: HeuresTab) -> None:
    model = tab.ledger.ledger_model()
    blank = model.blank_of(MONDAY)  # Monday already holds two lines.
    assert blank is not None
    assert model.setData(model.find_entry(blank.entry_id), "5066")
    again = model.blank_of(MONDAY)
    assert again is not None
    assert again.entry_id != blank.entry_id  # A new empty line took its place.
    tab.ledger.setCurrentIndex(model.find_entry("a"))
    event = QKeyEvent(
        QKeyEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier
    )
    tab.ledger.keyPressEvent(event)
    current = tab.ledger.current_entry()
    assert current is not None
    assert (current.day, current.is_blank) == (MONDAY, True)


def test_enter_goes_from_number_to_hours_to_next_line(tab: HeuresTab, qtbot: Any) -> None:
    tab.show()
    qtbot.waitExposed(tab)
    model = tab.ledger.ledger_model()
    friday = date(2026, 4, 24)
    blank = model.blank_of(friday)
    assert blank is not None
    tab.ledger.show_entry(blank.entry_id, edit=True)
    editor = tab.ledger.findChild(QLineEdit)
    assert editor is not None
    qtbot.keyClicks(editor, "5066")
    qtbot.keyClick(editor, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: tab.ledger.currentIndex().column() == COL_HOURS)
    hours = next(e for e in tab.ledger.findChildren(QLineEdit) if e.isVisible())
    qtbot.keyClicks(hours, "4h30")
    qtbot.keyClick(hours, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: tab.ledger.currentIndex().column() == COL_NUMBER)
    line = next(e for e in model.sheet.entries if e.day == friday)
    assert (line.project, line.hours) == ("5066", 4.5)
    current = tab.ledger.current_entry()
    assert current is not None
    assert (current.day, current.is_blank) == (friday, True)  # « + autre n° », same day.


def test_absence_button_undo_and_cross(tab: HeuresTab) -> None:
    model = tab.ledger.ledger_model()
    tuesday = date(2026, 4, 21)
    blank = model.blank_of(tuesday)
    assert blank is not None
    tab.ledger.show_entry(blank.entry_id)
    assert not tab.undo_button.isEnabled()
    tab.side.absence_buttons[EntryCode.CONGE].click()
    leave = next(e for e in model.sheet.entries if e.day == tuesday)
    assert (leave.code, leave.hours) == (EntryCode.CONGE, 8)
    current = tab.ledger.current_entry()
    assert current is not None
    assert current.day == date(2026, 4, 22)  # Ready for the next day.
    assert tab.undo_button.isEnabled()
    tab.undo()
    assert not any(e.day == tuesday for e in model.sheet.entries)

    cross = model.find_entry("a").siblingAtColumn(COL_ACTION)
    tab.ledger.clicked.emit(cross)
    assert not any(e.entry_id == "a" for e in model.sheet.entries)
    tab.undo()
    assert any(e.entry_id == "a" for e in model.sheet.entries)


def test_recent_numbers_and_last_words(tab: HeuresTab) -> None:
    model = tab.ledger.ledger_model()
    assert [number for number, _words in tab._recents(model.sheet)] == [  # noqa: SLF001
        "2026-5022",
        "2026-4947",
    ]  # Newest line first.
    thursday = model.find_entry("c")  # « RDV Ortiz », no number yet.
    assert model.setData(thursday, "9999")
    blank = model.blank_of(date(2026, 4, 24))
    assert blank is not None
    assert model.setData(model.find_entry(blank.entry_id), "9999")
    friday = next(e for e in model.sheet.entries if e.day == date(2026, 4, 24))
    assert friday.designation == "RDV Ortiz"  # No dossier: the words used last.


def test_week_bar(tab: HeuresTab) -> None:
    assert tab.week_label.text().startswith("Semaine 17")
    tab.next_button.click()
    assert tab.ledger.edited_week() == date(2026, 4, 27)
    tab.weekend_button.click()
    assert date(2026, 5, 2) in tab.ledger.ledger_model().shown_days(date(2026, 4, 27))
    assert tab.weekend_button.text() == "+ Dimanche"
    tab.today_button.click()
    assert tab.ledger.edited_week() == MONDAY


def test_issues_and_night_rests(tab: HeuresTab) -> None:
    texts = [tab.side.issues.item(i).text() for i in range(tab.side.issues.count())]
    assert not any("RDV Ortiz" in text for text in texts)  # No number is normal.
    night = TimeEntry(
        day=date(2026, 4, 21),
        project="2026-4947",
        hours=7,
        night=NightSpan(19 * 60 + 30, 1440 + 210, 60),
    )
    tab.ledger.ledger_model().replace_entry(night)
    kinds = [index.data(KIND_ROLE) for index in week_rows(tab)]
    assert kinds.count(RowKind.REST) == 2
    assert date(2026, 4, 21) in tab.side.calendar.marked_days()


class FakeWorkbook(TimesheetWorkbook):
    def __init__(self, sheets: list[PersonSheet]) -> None:
        self.sheets = {sheet.sheet_name: sheet for sheet in sheets}
        self.saved: list[PersonSheet] = []
        self._legacy = {}

    async def load(self) -> list[PersonSheet]:
        return list(self.sheets.values())

    async def save(self, sheet: PersonSheet) -> PersonSheet:
        self.saved.append(sheet)
        self.sheets[sheet.sheet_name] = sheet
        return sheet


@pytest.mark.asyncio
async def test_controller_loads_and_saves(qtbot: Any) -> None:
    tab = HeuresTab(today=TODAY)
    qtbot.addWidget(tab)
    workbook = FakeWorkbook([sebastien()])
    tasks: list[asyncio.Task[None]] = []

    def schedule(coroutine: Coroutine[Any, Any, None]) -> None:
        tasks.append(asyncio.ensure_future(coroutine))

    async def read_repertoire(year: int) -> RepertoireSnapshot:
        rows = [RepertoireRow(5, ["2026-5022", "01.01", "Gilgen", "", "Portes Gilgen"])]
        return RepertoireSnapshot(
            year=year, rows=tuple(rows) if year == TODAY.year else (), next_available=None
        )

    controller = HeuresController(
        tab,
        hooks=HeuresHooks(
            open_workbook=lambda: workbook,
            read_repertoire=read_repertoire,
            schedule=schedule,
            open_workbook_file=lambda: None,
        ),
        today=lambda: TODAY,
    )
    controller.start()
    await asyncio.gather(*tasks)
    assert tab.current_sheet() is not None
    assert tab.ledger.ledger_model().projects.designation("5022") == "Portes Gilgen"

    model = tab.ledger.ledger_model()
    model.setData(row_for(tab, date(2026, 4, 24)), "5022")
    await controller.aclose()
    assert workbook.saved
    assert any(e.project == "5022" for e in workbook.saved[-1].entries)


class ImportWorkbook(FakeWorkbook):
    async def add_person(self, sheet: PersonSheet) -> PersonSheet:
        self.sheets[sheet.sheet_name] = sheet
        return sheet


@pytest.mark.asyncio
async def test_import_asks_outside_the_task_and_writes(
    qtbot: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    legacy = tmp_path / "Fiche Heures 2026.xlsx"
    book = Workbook()
    ws = book.active
    assert ws is not None
    ws.title = "Léo"
    ws["C2"] = "THOZ LEO"
    for row in (
        [],
        [],
        [],
        ["DATE", "REF. CHANTIER", "DESCRIPTION", "HEURES"],
        ["Semaine 17", "x"],
        [date(2026, 4, 20), 5181, "grillage", 9],
        [None, "x", "Total", 9],
    ):
        ws.append(row or [None])
    book.save(legacy)

    tab = HeuresTab(today=TODAY)
    qtbot.addWidget(tab)
    workbook = ImportWorkbook([])
    configured = False
    tasks: list[asyncio.Task[None]] = []

    def open_workbook() -> TimesheetWorkbook:
        if not configured:
            raise ConfigError("Aucune fiche d'heures choisie.")
        return workbook

    async def read_repertoire(year: int) -> RepertoireSnapshot:
        return RepertoireSnapshot(year=year, rows=(), next_available=None)

    controller = HeuresController(
        tab,
        hooks=HeuresHooks(
            open_workbook=open_workbook,
            read_repertoire=read_repertoire,
            schedule=lambda coro: tasks.append(asyncio.ensure_future(coro)),
            open_workbook_file=lambda: None,
        ),
        today=lambda: TODAY,
    )
    chosen: list[str] = []
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        lambda *_a, **_k: (chosen.append("x"), (str(legacy), ""))[1],
    )
    asked: list[bool] = []

    def question(*_args: object, **_kwargs: object) -> QMessageBox.StandardButton:
        if not configured:  # « No workbook: create one? » -> Cancel.
            return QMessageBox.StandardButton.Cancel
        asked.append(asyncio.current_task() is None)  # Never inside a task step.
        return QMessageBox.StandardButton.Yes

    monkeypatch.setattr(QMessageBox, "question", question)

    controller._import()  # noqa: SLF001
    assert not chosen  # No workbook set and none chosen: no file is even asked for.

    configured = True
    controller._import()  # noqa: SLF001
    while tasks:
        await tasks.pop(0)
    assert asked == [True]
    assert "Léo" in workbook.sheets
    assert sum(e.hours for e in workbook.sheets["Léo"].entries) == 9


@pytest.mark.asyncio
async def test_without_workbook_the_tab_asks_for_one(
    qtbot: Any, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    tab = HeuresTab(today=TODAY)
    qtbot.addWidget(tab)
    chosen: list[Any] = []
    tasks: list[asyncio.Task[None]] = []
    state: dict[str, Any] = {"path": None}

    def open_workbook() -> TimesheetWorkbook:
        if state["path"] is None:
            raise ConfigError("Aucune fiche d'heures choisie.")
        return FakeWorkbook([])

    def set_path(path: Any) -> None:
        chosen.append(path)
        state["path"] = path

    async def read_repertoire(year: int) -> RepertoireSnapshot:
        return RepertoireSnapshot(year=year, rows=(), next_available=None)

    controller = HeuresController(
        tab,
        hooks=HeuresHooks(
            open_workbook=open_workbook,
            read_repertoire=read_repertoire,
            schedule=lambda coro: tasks.append(asyncio.ensure_future(coro)),
            open_workbook_file=lambda: None,
            set_workbook_path=set_path,
        ),
        today=lambda: TODAY,
    )
    controller.start()
    while tasks:
        await tasks.pop(0)
    assert not tab.setup_panel.isHidden()
    assert tab.ledger.isHidden()

    target = tmp_path / "Fiches d'heures.xlsx"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, **_k: (str(target), ""))
    tab.create_workbook_button.click()
    while tasks:
        await tasks.pop(0)
    assert target.exists()
    assert chosen == [str(target)]
    assert tab.setup_panel.isHidden()
    assert not tab.ledger.isHidden()


def test_typing_hours_repaints_without_rebuilding(tab: HeuresTab, qtbot: Any) -> None:
    model = tab.ledger.ledger_model()
    resets: list[bool] = []
    model.modelReset.connect(lambda: resets.append(True))
    hours = model.find_entry("a").siblingAtColumn(COL_HOURS)
    assert model.setData(hours, "7.5")
    assert not resets  # Same rows: repainted in place, the view does not jump.
    assert next(e for e in model.sheet.entries if e.entry_id == "a").hours == 7.5


def test_a_click_on_a_week_band_folds_it(tab: HeuresTab) -> None:
    model = tab.ledger.ledger_model()
    week = model.index(model.week_row(MONDAY), 0)
    assert tab.ledger.isExpanded(week)
    tab.ledger.clicked.emit(week)
    assert not tab.ledger.isExpanded(week)
    tab.ledger.clicked.emit(week)
    assert tab.ledger.isExpanded(week)


def test_opening_a_person_shows_today(tab: HeuresTab, qtbot: Any) -> None:
    tab.show()
    qtbot.waitExposed(tab)
    tab.ledger.show_day(date(2026, 1, 6), fold_others=True)  # Looking at January...
    tab.people_group.button(1).click()  # ...then Romain's sheet is opened.
    qtbot.wait(20)
    assert tab.ledger.edited_week() == MONDAY
    current = tab.ledger.current_entry()
    assert current is not None
    assert current.day == TODAY
    week = tab.ledger.ledger_model().index(tab.ledger.ledger_model().week_row(MONDAY), 0)
    bar = tab.ledger.verticalScrollBar()
    # Today's week sits at the top (or as high as the end of the list allows).
    assert tab.ledger.visualRect(week).top() == 0 or bar.value() == bar.maximum()
    assert tab.ledger.viewport().rect().contains(tab.ledger.visualRect(week).topLeft())
    tab.people_group.button(0).click()
    qtbot.wait(20)
    assert tab.ledger.current_entry().day == TODAY  # type: ignore[union-attr]


def test_search_list_takes_the_best_line_for_letters_only(tab: HeuresTab, qtbot: Any) -> None:
    tab.show()
    qtbot.waitExposed(tab)
    model = tab.ledger.ledger_model()
    friday = date(2026, 4, 24)
    blank = model.blank_of(friday)
    assert blank is not None
    tab.ledger.show_entry(blank.entry_id, edit=True)
    editor = tab.ledger.findChild(QLineEdit)
    assert editor is not None
    qtbot.wait(10)  # The numbers used last are offered...
    qtbot.keyClicks(editor, "veyr")  # ...then letters search the projects.
    qtbot.keyClick(editor, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: tab.ledger.currentIndex().column() == COL_HOURS)
    line = next(e for e in model.sheet.entries if e.day == friday)
    assert line.project == "5066"
