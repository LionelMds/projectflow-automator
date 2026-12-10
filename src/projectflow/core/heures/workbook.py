"""The timesheet workbook: one worksheet per person, a flat table readable in Excel.

Layout of a person's worksheet::

    A1 Personne            B1 full name
    A2 Report heures sup.  B2 carried-over overtime balance
    A3 Vacances (jours)    B3 vacation days of the year
    A4 Format              B4 ProjectFlow heures 1      <- marks a timesheet worksheet
    A5..J5 headers: Date | N° projet | Code | Désignation | Heures | Début nuit |
                    Fin nuit | Pause nuit | À vérifier | Id
    A6.. one row per line, in day order

The workbook belongs to ProjectFlow: a person's worksheet is rewritten as values, then
the rows it no longer needs are blanked. Before writing, the worksheet is read again;
when it changed since it was loaded (another poste, a hand edit in Excel) nothing is
written and ``TimesheetConflictError`` asks for a reload.

Dates come back as dates (local workbook), Excel serial numbers or ``dd.mm.yyyy``
text (Microsoft Graph writes dates as text the workbook converts): all are read.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Protocol

from projectflow.core.heures.codes import EntryCode, code_info, fold, parse_code
from projectflow.core.heures.models import NightSpan, PersonSheet, TimeEntry, round_hours
from projectflow.core.heures.nights import night_from_clock
from projectflow.core.planning.walltime import MINUTES_PER_DAY, MINUTES_PER_HOUR, format_hhmm
from projectflow.exceptions import ProjectFlowError

if TYPE_CHECKING:
    from projectflow.core.heures.legacy_workbook import LegacyState

FORMAT_MARK: Final = "ProjectFlow heures 1"
HEADER_ROW: Final = 5
FIRST_ROW: Final = 6
HEADERS: Final = (
    "Date",
    "N° projet",
    "Code",
    "Désignation",
    "Heures",
    "Début nuit",
    "Fin nuit",
    "Pause nuit",
    "À vérifier",
    "Id",
)
WIDTH: Final = len(HEADERS)
COLUMN_WIDTHS: Final = (20.0, 12.0, 16.0, 40.0, 8.0, 10.0, 10.0, 10.0, 40.0, 14.0)
"""Column widths of a person's worksheet, in characters (A is wide enough for labels)."""
LAST_COLUMN: Final = "J"
EXCEL_EPOCH: Final = date(1899, 12, 30)
MAX_SHEET_NAME: Final = 31
_FORBIDDEN_SHEET_CHARS: Final = re.compile(r"[\[\]:*?/\\]")
_DATE_TEXT: Final = re.compile(r"^\s*(\d{1,2})[./](\d{1,2})[./](\d{2,4})\s*$")
_ISO_DATE: Final = re.compile(r"^\s*(\d{4})-(\d{2})-(\d{2})")
_CLOCK: Final = re.compile(r"^\s*(\d{1,2})[:h.](\d{2})\s*$")


SKIPPED_SHEETS: Final = frozenset({"vierge", "calcul heures pour facture"})
"""Worksheets of the old timesheet that are no person's: the template, the invoices."""


class TimesheetError(ProjectFlowError):
    """A timesheet worksheet could not be read or written."""


def is_legacy_sheet(rows: Sequence[Sequence[Any]]) -> bool:
    """Whether ``rows`` are those of an old timesheet: « DATE | REF. CHANTIER » headers."""
    for row in rows[:10]:
        first = read_text(row[0]) if row else ""
        second = read_text(row[1]) if len(row) > 1 else ""
        if first.casefold() == "date" and "chantier" in second.casefold():
            return True
    return False


class TimesheetConflictError(TimesheetError):
    """The worksheet changed since it was loaded: nothing was written."""


class TimesheetGateway(Protocol):
    async def worksheet_names(self) -> list[str]: ...

    async def range_values(self, worksheet_name: str, address: str) -> list[list[Any]]: ...

    async def worksheet_exists(self, worksheet_name: str) -> bool: ...

    async def add_worksheet(self, worksheet_name: str) -> None: ...

    async def used_range_values(self, worksheet_name: str) -> list[list[Any]]: ...

    async def update_range_values(
        self, worksheet_name: str, address: str, values: list[list[Any]]
    ) -> None: ...

    def session(self) -> AbstractAsyncContextManager[None]: ...


# -- values -----------------------------------------------------------------------


def read_date(value: object) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        serial = int(value)
        return EXCEL_EPOCH + timedelta(days=serial) if serial > 0 else None
    if isinstance(value, str):
        iso = _ISO_DATE.match(value)
        if iso:
            return _safe_date(int(iso[1]), int(iso[2]), int(iso[3]))
        match = _DATE_TEXT.match(value)
        if match:
            year = int(match[3])
            return _safe_date(year + 2000 if year < 100 else year, int(match[2]), int(match[1]))  # noqa: PLR2004
    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


SERIAL_FIRST: Final = 36526
"""Excel serial number of 01.01.2000: a smaller number in a date column is no date."""
SERIAL_LAST: Final = 73051
"""Excel serial number of 31.12.2099."""


def read_cell_date(value: object) -> date | None:
    """Read a date cell as Excel gives it: a date, or its serial number (Excel online)."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if SERIAL_FIRST <= value <= SERIAL_LAST:
        return EXCEL_EPOCH + timedelta(days=int(value))
    return None


def read_number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().replace(",", ".").replace("\N{NO-BREAK SPACE}", "")
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def read_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def read_clock(value: object) -> int | None:
    """Minutes of a ``19:30`` text, or of an Excel time (fraction of a day)."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value < 1:
        return round(value * MINUTES_PER_DAY)
    if isinstance(value, datetime):
        return value.hour * MINUTES_PER_HOUR + value.minute
    match = _CLOCK.match(read_text(value))
    if match is None:
        return None
    return int(match[1]) * MINUTES_PER_HOUR + int(match[2])


def clock_text(minutes: int) -> str:
    return format_hhmm(minutes % MINUTES_PER_DAY)


def pause_text(minutes: int) -> str:
    return f"{minutes // MINUTES_PER_HOUR}:{minutes % MINUTES_PER_HOUR:02d}"


def check_sheet_name(name: str) -> str:
    """Return a worksheet name Excel accepts; raise TimesheetError otherwise."""
    text = " ".join(name.split())
    if not text:
        raise TimesheetError("Indiquez un prénom pour la nouvelle fiche.")
    if len(text) > MAX_SHEET_NAME:
        raise TimesheetError("Le nom de la fiche dépasse 31 caractères.")
    if _FORBIDDEN_SHEET_CHARS.search(text) or text.startswith("'") or text.endswith("'"):
        raise TimesheetError("Le nom de la fiche ne peut contenir ni [ ] : * ? / \\ ni '.")
    return text


# -- rows -------------------------------------------------------------------------


def is_timesheet(rows: Sequence[Sequence[Any]]) -> bool:
    return len(rows) >= HEADER_ROW - 1 and _cell(rows, 3, 1) == FORMAT_MARK


def _cell(rows: Sequence[Sequence[Any]], row: int, column: int) -> str:
    if row >= len(rows) or column >= len(rows[row]):
        return ""
    return read_text(rows[row][column])


def parse_sheet(sheet_name: str, rows: Sequence[Sequence[Any]]) -> PersonSheet:
    """Read the person's sheet from the worksheet's used range."""
    if not is_timesheet(rows):
        raise TimesheetError(f"L'onglet « {sheet_name} » n'est pas une fiche d'heures.")
    entries: list[TimeEntry] = []
    for index, row in enumerate(rows[FIRST_ROW - 1 :], start=FIRST_ROW):
        values = list(row) + [None] * (WIDTH - len(row))
        if all(read_text(value) == "" for value in values[:WIDTH]):
            continue
        entries.append(_parse_row(sheet_name, index, values))
    return PersonSheet(
        sheet_name=sheet_name,
        full_name=_cell(rows, 0, 1),
        hs_report=round_hours(read_number(rows[1][1] if len(rows[1]) > 1 else None) or 0.0),
        vacation_days=read_number(rows[2][1] if len(rows[2]) > 1 else None) or 0.0,
    ).with_entries(entries)


def _parse_row(sheet_name: str, index: int, values: list[Any]) -> TimeEntry:
    day = read_date(values[0])
    if day is None:
        raise TimesheetError(
            f"Fiche « {sheet_name} », ligne {index} : date illisible ({read_text(values[0])})."
        )
    code = parse_code(read_text(values[2])) if read_text(values[2]) else None
    start, end = read_clock(values[5]), read_clock(values[6])
    night: NightSpan | None = None
    if start is not None and end is not None:
        night = night_from_clock(start, end, read_clock(values[7]) or 0)
    return TimeEntry(
        day=day,
        project=read_text(values[1]) if code is None else "",
        code=code,
        designation=read_text(values[3]),
        hours=round_hours(read_number(values[4]) or 0.0),
        night=night,
        issue=read_text(values[8]),
        entry_id=read_text(values[9]) or f"{sheet_name}-{index}",
    )


def sheet_rows(sheet: PersonSheet, text_prefix: str = "") -> list[list[Any]]:
    """Return the worksheet's values for ``sheet``, from A1 to the last line.

    ``text_prefix`` (``'`` for Excel online) keeps free text as text: written through
    Microsoft Graph, ``5050-2`` would become a date and an id like ``1e10`` a number.
    """

    def text(value: str) -> str:
        return f"{text_prefix}{value}" if value and text_prefix else value

    rows: list[list[Any]] = [
        ["Personne", text(sheet.full_name), *[""] * (WIDTH - 2)],
        ["Report heures sup.", sheet.hs_report, *[""] * (WIDTH - 2)],
        ["Vacances (jours)", sheet.vacation_days, *[""] * (WIDTH - 2)],
        ["Format", FORMAT_MARK, *[""] * (WIDTH - 2)],
        list(HEADERS),
    ]
    for entry in sheet.entries:
        night = entry.night
        rows.append(
            [
                entry.day,
                text(entry.project) if entry.code is None else "",
                entry.code.value if entry.code is not None else "",
                text(entry.designation),
                entry.hours,
                clock_text(night.start) if night else "",
                clock_text(night.end) if night else "",
                pause_text(night.pause) if night else "",
                text(entry.issue),
                text(entry.entry_id),
            ]
        )
    return rows


def code_label(code: EntryCode | None) -> str:
    return code_info(code).label if code is not None else ""


# -- service ----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class LoadedSheet:
    sheet: PersonSheet
    rows: int
    """Rows the worksheet used when it was read: the ones past the new end are blanked."""


class TimesheetWorkbook:
    """Reads and writes the people's worksheets through a workbook gateway."""

    def __init__(self, gateway: TimesheetGateway) -> None:
        self._gateway = gateway
        self._loaded: dict[str, LoadedSheet] = {}
        self._legacy: dict[str, LegacyState] = {}

    @property
    def legacy(self) -> bool:
        """Whether the workbook is an Excel timesheet in « Semaine N » blocks."""
        return bool(self._legacy)

    def loaded(self, sheet_name: str) -> PersonSheet | None:
        legacy = self._legacy.get(sheet_name)
        if legacy is not None:
            return legacy.sheet
        found = self._loaded.get(sheet_name)
        return found.sheet if found is not None else None

    async def load(self) -> list[PersonSheet]:
        """Every person's sheet, in tab order; other worksheets are left alone."""
        sheets: list[PersonSheet] = []
        self._legacy = {}
        async with self._gateway.session():
            for name in await self._gateway.worksheet_names():
                if fold(name) in SKIPPED_SHEETS:
                    continue  # The old sheets' template and invoice worksheets.
                rows = await self._gateway.used_range_values(name)
                if is_legacy_sheet(rows):
                    from projectflow.core.heures import legacy_workbook  # noqa: PLC0415

                    cells = await self._gateway.range_values(name, legacy_workbook.READ_RANGE)
                    state = legacy_workbook.read_state(name, cells)
                    self._legacy[name] = state
                    sheets.append(state.sheet)
                    continue
                if not is_timesheet(rows):
                    continue
                sheet = parse_sheet(name, rows)
                self._loaded[name] = LoadedSheet(sheet, len(rows))
                sheets.append(sheet)
        return sheets

    async def add_person(self, sheet: PersonSheet) -> PersonSheet:
        if self._legacy:
            raise TimesheetError(
                "Dans la fiche Excel, une personne s'ajoute dans Excel : copiez l'onglet "
                "« Vierge », renommez-le, puis rechargez les fiches."
            )
        name = check_sheet_name(sheet.sheet_name)
        new_sheet = PersonSheet(
            sheet_name=name,
            full_name=sheet.full_name,
            hs_report=sheet.hs_report,
            vacation_days=sheet.vacation_days,
            entries=sheet.entries,
        )
        async with self._gateway.session():
            existing = {n.casefold() for n in await self._gateway.worksheet_names()}
            if name.casefold() in existing:
                raise TimesheetError(f"Le classeur a déjà un onglet « {name} ».")
            await self._gateway.add_worksheet(name)
            set_widths = getattr(self._gateway, "set_column_widths", None)
            if set_widths is not None:
                await set_widths(name, list(COLUMN_WIDTHS))
            await self._write(new_sheet, previous_rows=0)
        return new_sheet

    async def save(self, sheet: PersonSheet) -> PersonSheet:
        """Write ``sheet`` over its worksheet, unless the worksheet changed meanwhile."""
        if sheet.sheet_name in self._legacy:
            return await self._save_legacy(sheet)
        loaded = self._loaded.get(sheet.sheet_name)
        async with self._gateway.session():
            rows = await self._gateway.used_range_values(sheet.sheet_name)
            current = parse_sheet(sheet.sheet_name, rows)
            if loaded is None or current != loaded.sheet:
                self._loaded[sheet.sheet_name] = LoadedSheet(current, len(rows))
                raise TimesheetConflictError(
                    f"La fiche de {sheet.title} a été modifiée ailleurs (autre poste ou Excel). "
                    "Rechargez-la : vos dernières saisies n'ont pas été enregistrées."
                )
            await self._write(sheet, previous_rows=len(rows))
        return sheet

    async def _save_legacy(self, sheet: PersonSheet) -> PersonSheet:
        """Write the changed lines into the « Semaine N » blocks, cell by cell."""
        from projectflow.core.heures.legacy_workbook import (  # noqa: PLC0415
            READ_RANGE,
            plan_writes,
            read_state,
            renamed,
        )

        name = sheet.sheet_name
        known = self._legacy[name]
        prefix = getattr(self._gateway, "text_prefix", "")
        async with self._gateway.session():
            cells = await self._gateway.range_values(name, READ_RANGE)
            current = read_state(name, cells)
            if current.signature != known.signature:
                self._legacy[name] = current
                raise TimesheetConflictError(
                    f"La fiche de {sheet.title} a été modifiée dans Excel ou sur un autre "
                    "poste. Elle est rechargée : vos dernières saisies n'ont pas été "
                    "enregistrées."
                )
            known.cells = current.cells
            writes, placed = plan_writes(known, sheet)
            for write in writes:
                values = [_online_value(value, prefix) for value in write.values]
                last = chr(ord(write.first_column) + len(write.values) - 1)
                address = f"{write.first_column}{write.row}:{last}{write.row}"
                await self._gateway.update_range_values(name, address, [values])
            if writes:
                cells = await self._gateway.range_values(name, READ_RANGE)
        self._legacy[name] = renamed(read_state(name, cells), known, placed)
        return sheet

    async def _write(self, sheet: PersonSheet, *, previous_rows: int) -> None:
        rows = sheet_rows(sheet, getattr(self._gateway, "text_prefix", ""))
        blank = [[""] * WIDTH for _ in range(max(previous_rows - len(rows), 0))]
        values = rows + blank
        await self._gateway.update_range_values(
            sheet.sheet_name, f"A1:{LAST_COLUMN}{len(values)}", values
        )
        self._loaded[sheet.sheet_name] = LoadedSheet(sheet, len(rows))


def excel_serial(day: date) -> int:
    """Excel's own number for ``day`` (``07.12.2026`` -> ``46363``)."""
    return (day - EXCEL_EPOCH).days


def _online_value(value: object, prefix: str) -> object:
    """Return a value as sent to Excel online (``prefix`` set), else unchanged.

    Excel online keeps a date sent as text as text: a date goes as its serial number,
    shown as a date by the cell's date format. Text goes after the ``'`` prefix so that
    ``5050-2`` is no date. A cell to empty goes as an empty text: Microsoft Graph takes
    ``null`` as « leave this cell alone », so a number taken off a line would stay.
    """
    if not prefix:
        return value
    if value is None:
        return ""
    if isinstance(value, date):
        return excel_serial(value if not isinstance(value, datetime) else value.date())
    if isinstance(value, str) and value:
        return f"{prefix}{value}"
    return value


def create_blank_workbook(path: Path) -> None:
    """Write a new timesheet workbook at ``path`` (which must not exist yet)."""
    from openpyxl import Workbook  # noqa: PLC0415

    if path.exists():
        raise TimesheetError(f"Le fichier existe déjà : {path}")
    workbook = Workbook()
    readme = workbook.active
    if readme is None:  # pragma: no cover - openpyxl always creates one sheet
        readme = workbook.create_sheet()
    readme.title = "Lisez-moi"
    readme["A1"] = "Fiches d'heures ProjectFlow"
    readme["A2"] = "Un onglet par personne, rempli depuis l'onglet « Heures » de ProjectFlow."
    readme["A3"] = "Évitez de modifier les onglets à la main pendant qu'une fiche est ouverte."
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
