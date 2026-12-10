from __future__ import annotations

import shutil
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook
from test_heures_legacy_import import legacy_workbook  # type: ignore[import-not-found]

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.models import NightSpan, TimeEntry
from projectflow.core.heures.workbook import (
    TimesheetConflictError,
    TimesheetError,
    TimesheetWorkbook,
)
from projectflow.core.local_repertoire import LocalWorkbookGateway


@pytest.fixture
def fiche(tmp_path: Path) -> Path:
    path = tmp_path / "Fiche Heures 2026.xlsx"
    legacy_workbook(path)
    return path


@pytest.mark.asyncio
async def test_legacy_sheet_is_read_with_its_lines(fiche: Path) -> None:
    workbook = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (sheet,) = await workbook.load()
    assert workbook.legacy
    assert sheet.sheet_name == "Romain"
    assert sum(e.hours for e in sheet.entries) == 9 + 5 + 1 + 7 + 8 + 8 + 8
    with pytest.raises(TimesheetError):
        await workbook.add_person(sheet)


@pytest.mark.asyncio
async def test_edits_are_written_cell_by_cell(fiche: Path, tmp_path: Path) -> None:
    before = load_workbook(fiche)["Romain"]
    total_formula = [c.value for c in before["C"]].index("Total") + 1
    workbook = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (sheet,) = await workbook.load()

    monday = next(e for e in sheet.entries if e.day == date(2026, 6, 29))
    changed = monday.with_changes(hours=8.5, designation="paroi grillagée")
    removed = next(e for e in sheet.entries if e.code is EntryCode.ABSENT)
    added = TimeEntry(day=date(2026, 7, 3), project="5181", hours=2, entry_id="new-1")
    night = TimeEntry(
        day=date(2026, 6, 30),
        project="4788",
        hours=7,
        night=NightSpan(19 * 60 + 30, 1440 + 210, 60),
        entry_id="new-2",
    )
    edited = sheet.upsert(changed).remove(removed.entry_id).upsert(added)
    # The night read from three rows stays one night once saved.
    await workbook.save(edited)

    again = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (reread,) = await again.load()
    lines = {(e.day, e.project, e.hours, e.designation) for e in reread.entries}
    assert (date(2026, 6, 29), "5181", 8.5, "paroi grillagée") in lines
    assert (date(2026, 7, 3), "5181", 2, "") in lines
    assert not any(e.code is EntryCode.ABSENT and e.day == removed.day for e in reread.entries)
    after = load_workbook(fiche)["Romain"]
    assert after.cell(total_formula, 3).value == "Total"  # Totals and layout untouched.
    assert after.cell(total_formula, 4).value == before.cell(total_formula, 4).value
    assert len([e for e in reread.entries if e.night]) == 1
    del night

    # A second save keeps the ids the ledger knows: nothing is written twice.
    current = workbook.loaded("Romain")
    assert current is not None
    assert any(e.entry_id == "new-1" for e in current.entries)
    await workbook.save(current)
    (third,) = await TimesheetWorkbook(LocalWorkbookGateway(fiche)).load()
    assert len(third.entries) == len(reread.entries)
    shutil.copy(fiche, tmp_path / "kept.xlsx")


@pytest.mark.asyncio
async def test_new_night_and_codes_read_back(fiche: Path) -> None:
    workbook = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (sheet,) = await workbook.load()
    night = TimeEntry(
        day=date(2026, 7, 2),
        project="4788",
        hours=7.5,
        night=NightSpan(19 * 60 + 30, 1440 + 240, 60),
        entry_id="new-n",
    )
    sick = TimeEntry(day=date(2026, 7, 1), code=EntryCode.CARENCE, entry_id="new-c")
    comp = TimeEntry(day=date(2026, 7, 1), code=EntryCode.COMPENSATION_HS, entry_id="new-h")
    await workbook.save(sheet.upsert(night).upsert(sick).upsert(comp))
    (reread,) = await TimesheetWorkbook(LocalWorkbookGateway(fiche)).load()
    nights = [e for e in reread.entries if e.night and e.day == date(2026, 7, 2)]
    assert [(e.night, e.hours, e.project) for e in nights] == [
        (NightSpan(19 * 60 + 30, 1440 + 240, 60), 7.5, "4788")
    ]
    codes = {(e.code, e.designation) for e in reread.entries if e.day == date(2026, 7, 1)}
    assert (EntryCode.CARENCE, "") in codes
    assert (EntryCode.COMPENSATION_HS, "") in codes


@pytest.mark.asyncio
async def test_change_in_excel_meanwhile_is_not_overwritten(fiche: Path) -> None:
    workbook = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (sheet,) = await workbook.load()
    other = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (theirs,) = await other.load()
    first = theirs.entries[0]
    await other.save(theirs.upsert(first.with_changes(hours=first.hours + 1)))
    with pytest.raises(TimesheetConflictError):
        await workbook.save(sheet.upsert(sheet.entries[0].with_changes(hours=1)))


class ExcelOnline:
    """The local gateway seen as Microsoft Graph shows it: dates read as serial numbers."""

    text_prefix = "'"

    def __init__(self, path: Path) -> None:
        self._local = LocalWorkbookGateway(path)
        self.sent: list[list[object]] = []

    def session(self):  # noqa: ANN201
        return self._local.session()

    @staticmethod
    def _serials(rows: list[list[object]]) -> list[list[object]]:
        epoch = date(1899, 12, 30)
        return [
            [(v.date() - epoch).days if isinstance(v, datetime) else v for v in row] for row in rows
        ]

    async def worksheet_names(self) -> list[str]:
        return await self._local.worksheet_names()

    async def worksheet_exists(self, name: str) -> bool:
        return await self._local.worksheet_exists(name)

    async def add_worksheet(self, name: str) -> None:
        await self._local.add_worksheet(name)

    async def used_range_values(self, name: str) -> list[list[object]]:
        return self._serials(await self._local.used_range_values(name))

    async def range_values(self, name: str, address: str) -> list[list[object]]:
        return self._serials(await self._local.range_values(name, address))

    async def update_range_values(
        self, name: str, address: str, values: list[list[object]]
    ) -> None:
        self.sent.extend(values)
        held = await self._local.range_values(name, address)
        typed = [
            [self._received(value, kept) for value, kept in zip(row, kept_row, strict=True)]
            for row, kept_row in zip(values, held, strict=True)
        ]
        await self._local.update_range_values(name, address, typed)

    @staticmethod
    def _received(value: object, kept: object) -> object:
        """Return what the cell holds after the update, as Microsoft Graph does it.

        ``null`` is no instruction at all: the cell keeps what it had. Only an empty
        text empties a cell.
        """
        if value is None:
            return kept
        if value == "":
            return None
        return value[1:] if isinstance(value, str) and value.startswith("'") else value


@pytest.mark.asyncio
async def test_excel_online_serial_dates_keep_their_days(fiche: Path) -> None:
    local = TimesheetWorkbook(LocalWorkbookGateway(fiche))
    (expected,) = await local.load()
    online = TimesheetWorkbook(ExcelOnline(fiche))  # type: ignore[arg-type]
    (sheet,) = await online.load()
    assert sorted((e.day, e.hours) for e in sheet.entries) == sorted(
        (e.day, e.hours) for e in expected.entries
    )
    tuesday = next(e for e in sheet.entries if e.designation == "bureau")
    await online.save(sheet.upsert(tuesday.with_changes(hours=4.5)))
    cell = load_workbook(fiche)["Romain"]
    row = next(c.row for c in cell["C"] if c.value == "bureau")
    assert cell[f"A{row}"].value.date() == date(2025, 6, 30)  # As typed: never rewritten.
    assert cell[f"D{row}"].value == 4.5


@pytest.mark.asyncio
async def test_excel_online_gets_real_dates_and_text_dates_are_repaired(fiche: Path) -> None:
    sheet_cells = load_workbook(fiche)
    ws = sheet_cells["Romain"]
    bureau = next(c.row for c in ws["C"] if c.value == "bureau")
    ws[f"A{bureau}"] = "30.06.2026"  # A date written as text, as before the fix.
    sheet_cells.save(fiche)

    gateway = ExcelOnline(fiche)
    online = TimesheetWorkbook(gateway)  # type: ignore[arg-type]
    (sheet,) = await online.load()
    added = TimeEntry(day=date(2026, 7, 3), project="5181", hours=2, entry_id="new-d")
    await online.save(sheet.upsert(added))

    sent_dates = [row[0] for row in gateway.sent if len(row) in {1, 4}]
    assert sent_dates
    assert all(isinstance(value, int) for value in sent_dates)  # Serial numbers, never text.
    after = load_workbook(fiche)["Romain"]
    assert after[f"A{bureau}"].value.date() == date(2026, 6, 30)  # Repaired, same day.


@pytest.mark.asyncio
async def test_excel_online_empties_what_was_removed(fiche: Path) -> None:
    online = TimesheetWorkbook(ExcelOnline(fiche))  # type: ignore[arg-type]
    (sheet,) = await online.load()
    monday = next(e for e in sheet.entries if e.day == date(2026, 6, 29))
    assert (monday.project, bool(monday.designation)) == ("5181", True)
    removed = next(e for e in sheet.entries if e.code is EntryCode.ABSENT)
    bureau = next(e for e in sheet.entries if e.designation == "bureau")

    # A number taken off a line, a description wiped, a whole line removed.
    edited = (
        sheet.upsert(monday.with_changes(project=""))
        .upsert(bureau.with_changes(designation="", project="5181"))
        .remove(removed.entry_id)
    )
    await online.save(edited)

    (reread,) = await TimesheetWorkbook(LocalWorkbookGateway(fiche)).load()
    again = next(e for e in reread.entries if e.day == date(2026, 6, 29))
    assert (again.project, again.designation, again.hours) == (
        "",
        monday.designation,
        monday.hours,
    )
    assert not any(e.designation == "bureau" for e in reread.entries)
    assert not any(e.code is EntryCode.ABSENT and e.day == removed.day for e in reread.entries)
    assert len(reread.entries) == len(sheet.entries) - 1
    # What the ledger holds is what the worksheet holds: a later save finds no conflict.
    current = online.loaded("Romain")
    assert current is not None
    assert {(e.day, e.project, e.designation, e.hours) for e in current.entries} == {
        (e.day, e.project, e.designation, e.hours) for e in reread.entries
    }
