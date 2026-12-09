from __future__ import annotations

from datetime import date
from pathlib import Path

from openpyxl import Workbook, load_workbook

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.legacy_cleanup import clean_workbook, write_report
from projectflow.core.heures.legacy_import import import_sheet, import_workbook, split_hours
from projectflow.core.heures.models import NightSpan


def legacy_workbook(path: Path) -> None:
    """Write a sheet shaped like « Fiche Heures 2026.xlsx », with its typing slips."""
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "Romain"
    sheet["C2"], sheet["D2"], sheet["E2"] = "DUPONT ROMAIN", "solde 2025", 12.5
    sheet["D4"], sheet["E4"] = "solde vacances", "22 jours"
    sheet.append([])
    sheet["A6"], sheet["B6"], sheet["C6"], sheet["D6"], sheet["E6"] = (
        "DATE",
        "REF. CHANTIER",
        "DESCRIPTION",
        "HEURES",
        "HS",
    )
    rows: list[list[object]] = [
        ["Semaine 27", "x"],
        [date(2026, 6, 29), 5181, "paroie grillagée", 9],
        [date(2025, 6, 30), "5181", "bureau", "5"],  # wrong year, hours as text
        [None, "5031 / 4952", "pose portes", 1],  # same day, several numbers
        ["30.06.26 (jour)", 4788, "de 19h30 à 20h", 0.5],
        ["30.06.26 (nuit)", 4788, "de 20h.0 à 00h", 4],
        ["01.07.26 (nuit)", 4788, "de 00h à 3h30 (incluant une heure de pose)", 2.5],
        ["02,07,26", "CONGE", "VACANCES", 8],  # date as text
        ["31.09.2026", "absent", "maladie", 8],  # impossible date
        [date(2026, 7, 3), "absent", "ABS", "ABS"],  # hours not a number
        [None, None, None, "ABS DECES GRAND PERE"],  # an absence typed as hours
        [],
        [],
        [],
        [],
        [],
        [],
        [None, "x", "Total", 38],
        [None, "x", "Semaine 27", None, 2],
        ["Semaine 28", "x"],
        ["06.07.26", "férié", None, 8],
    ]
    for row in rows:
        sheet.append(row or [None])
    workbook.create_sheet("Vierge")
    workbook.save(path)


def test_import_repairs_by_rule(tmp_path: Path) -> None:
    path = tmp_path / "Fiche Heures 2026.xlsx"
    legacy_workbook(path)
    (imported,) = import_workbook(path)
    sheet = imported.sheet
    assert sheet.sheet_name == "Romain"
    assert sheet.full_name == "Dupont Romain"
    assert sheet.hs_report == 12.5
    assert sheet.vacation_days == 22
    fixes = [fix.text for fix in imported.fixes]

    by_text = {entry.designation: entry for entry in sheet.entries}
    bureau = by_text["bureau"]
    assert bureau.day == date(2026, 6, 30)  # The week it is written in counts.
    assert bureau.hours == 5
    assert not bureau.issue
    assert any("corrigée en 30.06.2026" in text for text in fixes)

    shared = sorted((e.project, e.hours) for e in sheet.entries if e.designation == "pose portes")
    assert shared == [("4952", 0.5), ("5031", 0.5)]  # Hours shared equally.

    (night,) = [entry for entry in sheet.entries if entry.night is not None]
    assert night.day == date(2026, 6, 30)
    assert night.project == "4788"
    assert night.hours == 7
    assert night.night == NightSpan(19 * 60 + 30, 1440 + 210, 60)

    leave = next(entry for entry in sheet.entries if entry.code is EntryCode.CONGE)
    assert leave.day == date(2026, 7, 2)
    assert leave.designation == ""

    sick = next(entry for entry in sheet.entries if entry.code is EntryCode.MALADIE)
    assert sick.day == date(2026, 7, 2)  # Impossible date: the previous line's day.
    assert any("31.09.2026" in text for text in fixes)

    absent = next(entry for entry in sheet.entries if entry.code is EntryCode.ABSENT)
    assert absent.hours == 0
    typed = next(entry for entry in sheet.entries if "DECES" in entry.designation)
    assert (typed.code, typed.hours) == (EntryCode.ABSENT, 0)  # « ABS ... » in the hours.

    holiday = next(entry for entry in sheet.entries if entry.code is EntryCode.FERIE)
    assert holiday.day == date(2026, 7, 6)
    assert not any(entry.issue for entry in sheet.entries)
    assert sum(entry.hours for entry in sheet.entries) == 9 + 5 + 1 + 7 + 8 + 8 + 8


def test_split_hours_keeps_the_total() -> None:
    assert split_hours(3, 3) == [1, 1, 1]
    assert split_hours(3.5, 3) == [1.25, 1.25, 1.0]
    assert sum(split_hours(4, 3)) == 4


def test_cleaned_copy_keeps_the_layout_and_fixes_the_cells(tmp_path: Path) -> None:
    source = tmp_path / "Fiche Heures 2026.xlsx"
    legacy_workbook(source)
    before = source.read_bytes()
    target = tmp_path / "Fiche Heures 2026 (corrigée).xlsx"
    report = clean_workbook(source, target)
    assert source.read_bytes() == before  # The original is never written.
    assert not report.not_done
    sheet = load_workbook(target)["Romain"]

    def row_of(text: str) -> int:
        return next(c.row for c in sheet["C"] if c.value and text in str(c.value))

    bureau = row_of("bureau")
    assert sheet[f"A{bureau}"].value.date() == date(2026, 6, 30)
    assert sheet[f"B{bureau}"].value == 5181
    assert sheet[f"D{bureau}"].value == 5
    shared = sorted(
        (sheet[f"B{c.row}"].value, sheet[f"D{c.row}"].value)
        for c in sheet["C"]
        if c.value == "pose portes"
    )
    assert shared == [(4952, 0.5), (5031, 0.5)]
    night = row_of("de 20h.0")
    assert sheet[f"C{night}"].value.startswith("(nuit) ")
    assert sheet[f"A{night}"].value.date() == date(2026, 6, 30)
    assert sheet[f"B{row_of('VACANCES')}"].value == "CONGE"
    assert any(c.value == "Total" for c in sheet["C"])

    (again,) = import_workbook(target)
    (first,) = import_workbook(source)
    assert {(e.day, e.project, e.code, e.hours) for e in again.sheet.entries} == {
        (e.day, e.project, e.code, e.hours) for e in first.sheet.entries
    }
    write_report(report, tmp_path / "rapport.xlsx")
    assert load_workbook(tmp_path / "rapport.xlsx")["Modifications"].max_row > 1


def test_mistyped_dates_follow_the_order_of_the_lines() -> None:
    def week(number: int, lines: list[list[object]]) -> list[list[object]]:
        return [[f"Semaine {number}", "x"], *lines, [None, "x", "Total", 0]]

    rows: list[list[object]] = [
        [],
        [None, None, "DUPONT LEO"],
        [],
        [],
        [],
        ["DATE", "REF. CHANTIER", "DESCRIPTION", "HEURES"],
        *week(
            6,
            [
                [date(2026, 2, 2), 4846, "a", 8],
                [date(2026, 2, 4), 4846, "b", 8],
                [date(2026, 1, 5), 4846, "c", 8],  # Meant 05.02 (wrong month).
                [date(2026, 2, 6), 4846, "d", 8],
            ],
        ),
        *week(7, [[date(2026, 2, 2 + d), 5181, f"w{d}", 8] for d in range(5)]),  # A week off.
    ]
    sheet = import_sheet("Léo", rows).sheet
    days = {entry.designation: entry.day for entry in sheet.entries}
    assert days["c"] == date(2026, 2, 5)
    assert [days[f"w{d}"] for d in range(5)] == [date(2026, 2, 9 + d) for d in range(5)]
