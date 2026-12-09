from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from openpyxl.utils.cell import range_boundaries

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.models import NightSpan, PersonSheet, TimeEntry
from projectflow.core.heures.workbook import (
    TimesheetConflictError,
    TimesheetError,
    TimesheetWorkbook,
    check_sheet_name,
    create_blank_workbook,
    read_clock,
    read_date,
)
from projectflow.core.local_repertoire import LocalWorkbookGateway


class FakeGateway:
    """In-memory workbook that stores what Excel online gives back."""

    def __init__(self, *, text_prefix: str = "") -> None:
        self.sheets: dict[str, list[list[Any]]] = {"Lisez-moi": [["Fiches"]]}
        self.text_prefix = text_prefix

    def session(self) -> AbstractAsyncContextManager[None]:
        return self._session()

    @asynccontextmanager
    async def _session(self) -> AsyncIterator[None]:
        yield

    async def worksheet_names(self) -> list[str]:
        return list(self.sheets)

    async def worksheet_exists(self, worksheet_name: str) -> bool:
        return worksheet_name in self.sheets

    async def add_worksheet(self, worksheet_name: str) -> None:
        self.sheets[worksheet_name] = []

    async def used_range_values(self, worksheet_name: str) -> list[list[Any]]:
        rows = self.sheets[worksheet_name]
        while rows and all(value in ("", None) for value in rows[-1]):
            rows.pop()
        return [list(row) for row in rows]

    async def update_range_values(
        self, worksheet_name: str, address: str, values: list[list[Any]]
    ) -> None:
        min_col, min_row, _max_col, _max_row = range_boundaries(address)
        rows = self.sheets[worksheet_name]
        for offset, row in enumerate(values):
            index = min_row - 1 + offset
            while len(rows) <= index:
                rows.append([])
            target = rows[index]
            while len(target) < min_col - 1 + len(row):
                target.append("")
            for column, value in enumerate(row):
                stored = value
                if isinstance(value, str) and value.startswith("'"):
                    stored = value[1:]
                elif isinstance(value, date):
                    stored = f"{value:%d.%m.%Y}"  # Graph sends dates as text.
                target[min_col - 1 + column] = stored


def sheet() -> PersonSheet:
    return PersonSheet("Romain", full_name="Romain Giuriani", hs_report=12.5, vacation_days=22)


ENTRIES = (
    TimeEntry(day=date(2026, 6, 30), project="5181", hours=5),
    TimeEntry(day=date(2026, 6, 30), project="5050-2", hours=1, designation="Bureau"),
    TimeEntry(
        day=date(2026, 6, 30),
        project="4788",
        hours=7,
        night=NightSpan(19 * 60 + 30, 1440 + 210, 60),
    ),
    TimeEntry(day=date(2026, 7, 3), code=EntryCode.CONGE, hours=8, issue="Importé"),
)


@pytest.mark.asyncio
async def test_round_trip_through_excel_online_values() -> None:
    gateway = FakeGateway(text_prefix="'")
    workbook = TimesheetWorkbook(gateway)
    created = await workbook.add_person(sheet())
    await workbook.save(created.with_entries(ENTRIES))

    assert gateway.sheets["Romain"][5][1] == "5181"
    reread = TimesheetWorkbook(gateway)
    (loaded,) = await reread.load()
    assert loaded.full_name == "Romain Giuriani"
    assert loaded.hs_report == 12.5
    assert loaded.entries == created.with_entries(ENTRIES).entries


@pytest.mark.asyncio
async def test_removed_lines_are_blanked() -> None:
    gateway = FakeGateway()
    workbook = TimesheetWorkbook(gateway)
    created = (await workbook.add_person(sheet())).with_entries(ENTRIES)
    await workbook.save(created)
    shorter = created.remove(ENTRIES[0].entry_id).remove(ENTRIES[1].entry_id)
    await workbook.save(shorter)
    (loaded,) = await TimesheetWorkbook(gateway).load()
    assert len(loaded.entries) == 2


@pytest.mark.asyncio
async def test_change_made_elsewhere_is_not_overwritten() -> None:
    gateway = FakeGateway()
    first = TimesheetWorkbook(gateway)
    created = await first.add_person(sheet())
    other = TimesheetWorkbook(gateway)
    (loaded,) = await other.load()
    await other.save(loaded.with_entries(ENTRIES[:1]))

    with pytest.raises(TimesheetConflictError):
        await first.save(created.with_entries(ENTRIES[1:2]))
    # After the refusal, the newer sheet is the base: saving on it works.
    newer = first.loaded("Romain")
    assert newer is not None
    await first.save(newer.with_entries([*newer.entries, ENTRIES[1]]))


@pytest.mark.asyncio
async def test_other_worksheets_are_ignored_and_names_checked() -> None:
    gateway = FakeGateway()
    workbook = TimesheetWorkbook(gateway)
    assert await workbook.load() == []
    await workbook.add_person(sheet())
    with pytest.raises(TimesheetError):
        await workbook.add_person(PersonSheet("romain"))
    with pytest.raises(TimesheetError):
        check_sheet_name("a/b")


@pytest.mark.asyncio
async def test_local_workbook(tmp_path: Path) -> None:
    path = tmp_path / "Heures.xlsx"
    create_blank_workbook(path)
    workbook = TimesheetWorkbook(LocalWorkbookGateway(path))
    created = await workbook.add_person(sheet())
    await workbook.save(created.with_entries(ENTRIES))
    (loaded,) = await TimesheetWorkbook(LocalWorkbookGateway(path)).load()
    assert loaded.entries == created.with_entries(ENTRIES).entries
    with pytest.raises(TimesheetError):
        create_blank_workbook(path)


def test_value_readers() -> None:
    assert read_date(46132) == date(2026, 4, 20)
    assert read_date("20.04.2026") == date(2026, 4, 20)
    assert read_date("2026-04-20") == date(2026, 4, 20)
    assert read_date("31.09.2026") is None
    assert read_clock("19:30") == 1170
    assert read_clock(0.8125) == 1170
    assert read_clock("1:00") == 60
