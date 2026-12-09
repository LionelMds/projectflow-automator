from __future__ import annotations

from datetime import date

from projectflow.core.heures.checks import IssueKind, sheet_issues
from projectflow.core.heures.codes import EntryCode, parse_code
from projectflow.core.heures.models import (
    NightSpan,
    PersonSheet,
    TimeEntry,
    format_hours,
    format_signed,
    parse_hours,
)
from projectflow.core.heures.nights import (
    day_window,
    night_from_clock,
    night_problem,
    night_text,
    split_night,
)
from projectflow.core.heures.projects import (
    ProjectChoice,
    ProjectDirectory,
    is_number_typing,
    suggest,
)
from projectflow.core.heures.weeks import (
    overtime_balance,
    summarize,
    vacation_left,
    vacation_used,
)


def line(day: date, project: str, hours: float, **kw: object) -> TimeEntry:
    return TimeEntry(day=day, project=project, hours=hours, **kw)  # type: ignore[arg-type]


# Sébastien, week 17 of 2026 (20-24 April), as in his sheet.
WEEK_17 = (
    line(date(2026, 4, 20), "4947", 7),
    line(date(2026, 4, 20), "5022", 2.5),
    line(date(2026, 4, 21), "4926", 5.5),
    line(date(2026, 4, 21), "4971", 1),
    line(date(2026, 4, 21), "5022", 3, designation="Profils finition portes Gilgen"),
    line(date(2026, 4, 22), "4255", 9),
    line(date(2026, 4, 22), "4995", 1),
    TimeEntry(day=date(2026, 4, 22), code=EntryCode.ATELIER, hours=1),
    line(date(2026, 4, 23), "5008", 5.5),
    line(date(2026, 4, 23), "5051", 2.5),
    line(date(2026, 4, 23), "", 0.5, designation="RDV Ortiz"),
    line(date(2026, 4, 23), "4968", 0.5),
    line(date(2026, 4, 24), "5066", 4),
    TimeEntry(day=date(2026, 4, 24), code=EntryCode.ATELIER, hours=1.5),
)


def test_week_totals_and_balance() -> None:
    sheet = PersonSheet("Sébastien", hs_report=32.75).with_entries(WEEK_17)
    (week,) = summarize(sheet)
    assert week.number == 17
    assert [day.total for day in week.days] == [9.5, 9.5, 11, 9, 5.5]
    assert week.total == 44.5
    assert week.delta == 4.5
    assert week.balance == 37.25
    assert overtime_balance(sheet) == 37.25


def test_empty_weeks_do_not_count_in_the_balance() -> None:
    sheet = PersonSheet("S", hs_report=10).with_entries(WEEK_17)
    weeks = summarize(sheet, first=date(2026, 4, 6), last=date(2026, 5, 4))
    assert [w.number for w in weeks] == [15, 16, 17, 18, 19]
    assert [w.delta for w in weeks] == [0, 0, 4.5, 0, 0]
    assert weeks[-1].balance == 14.5


def test_weekend_days_show_only_with_lines() -> None:
    saturday = date(2026, 4, 25)
    sheet = PersonSheet("S").with_entries([*WEEK_17, line(saturday, "5066", 3)])
    (week,) = summarize(sheet)
    assert week.days[-1].day == saturday
    assert len(week.days) == 6


def test_codes_read_old_spellings() -> None:
    assert parse_code("congé") is EntryCode.CONGE
    assert parse_code(" CONGE ") is EntryCode.CONGE
    assert parse_code("férié") is EntryCode.FERIE
    assert parse_code("absent") is EntryCode.ABSENT
    assert parse_code("HS") is EntryCode.COMPENSATION_HS
    assert parse_code("5022") is None


def test_vacation_days() -> None:
    leave = [TimeEntry(day=date(2026, 7, d), code=EntryCode.CONGE, hours=8) for d in (20, 21, 22)]
    sheet = PersonSheet("L", vacation_days=22).with_entries(leave)
    assert vacation_used(sheet.entries) == 3
    assert vacation_left(sheet) == 19


def test_formats() -> None:
    assert format_hours(9.0) == "9"
    assert format_hours(9.25) == "9.25"
    assert format_signed(4.5) == "+4.5"
    assert format_signed(-32) == "\N{MINUS SIGN}32"


# Romain, week 27 of 2026: three nights at the airport.
TUESDAY = date(2026, 6, 30)
NIGHT_30 = NightSpan(start=19 * 60 + 30, end=1440 + 3 * 60 + 30, pause=60)
NIGHT_01 = NightSpan(start=19 * 60 + 30, end=1440 + 5 * 60 + 45, pause=60)
NIGHT_02 = NightSpan(start=19 * 60 + 30, end=1440 + 4 * 60, pause=60)


def romain(morning: float) -> PersonSheet:
    return PersonSheet("Romain").with_entries(
        [
            line(date(2026, 6, 29), "5181", 9),
            line(TUESDAY, "5181", morning),
            line(TUESDAY, "4788", NIGHT_30.hours, night=NIGHT_30),
            line(date(2026, 7, 1), "4788", NIGHT_01.hours, night=NIGHT_01),
            line(date(2026, 7, 2), "4788", NIGHT_02.hours, night=NIGHT_02),
        ]
    )


def test_night_hours_and_split() -> None:
    assert NIGHT_30.hours == 7
    assert NIGHT_01.hours == 9.25
    assert NIGHT_02.hours == 7.5
    split = split_night(NIGHT_30)
    assert (split.evening, split.night) == (0.5, 6.5)
    assert night_text(NIGHT_30) == f"19:30 {chr(0x2013)} 03:30 · pause 1:00"
    assert night_problem(TUESDAY, NIGHT_30) is None


def test_night_week_totals() -> None:
    (week,) = summarize(romain(5))
    assert week.total == 37.75
    assert week.evening_hours == 1.5
    assert week.night_hours == 22.25


def test_morning_until_1130_then_night_is_fine() -> None:
    window = day_window(TUESDAY, romain(5).entries)
    assert window.latest == 11 * 60 + 30
    assert window.hours == 5
    assert not [i for i in sheet_issues(romain(5)) if i.kind is IssueKind.REST]


def test_longer_morning_breaks_the_rest() -> None:
    rest = [i for i in sheet_issues(romain(5.5)) if i.kind is IssueKind.REST]
    assert len(rest) == 1
    assert rest[0].day == TUESDAY
    assert "5.5 h saisies, 5 h possibles avant 11:30" in rest[0].text


def test_day_between_two_nights_has_no_hours() -> None:
    window = day_window(date(2026, 7, 1), romain(5).entries)
    assert window.hours == 0
    friday = day_window(date(2026, 7, 3), romain(5).entries)
    assert friday.earliest == 12 * 60
    assert friday.hours == 0


def test_night_rules() -> None:
    friday = date(2026, 7, 3)
    assert night_problem(friday, NIGHT_30) is not None
    assert night_problem(TUESDAY, NightSpan(19 * 60, 1440 + 7 * 60)) is not None
    assert night_from_clock(19 * 60 + 30, 3 * 60 + 30, 60) == NIGHT_30
    assert night_from_clock(30, 4 * 60, 0) == NightSpan(1440 + 30, 1440 + 240, 0)


def test_missing_and_unknown_numbers() -> None:
    projects = ProjectDirectory(
        [ProjectChoice("2026-5022", "Gilgen", "Portes Gilgen"), ProjectChoice("2026-4947")]
    )
    sheet = PersonSheet("S").with_entries(WEEK_17)
    issues = sheet_issues(sheet, projects)
    # A line without number (« RDV Ortiz ») is normal: nothing to check.
    assert not any("RDV Ortiz" in i.text for i in issues)
    assert not any("4926" in i.text for i in issues)  # An unknown number is fine as typed.


def test_project_search_and_completion() -> None:
    projects = ProjectDirectory(
        [
            ProjectChoice("2026-5022", "Gilgen Door Systems", "Portes Gilgen"),
            ProjectChoice("2025-4812", "Gilgen Door Systems", "Habillage portes T1"),
            ProjectChoice("2026-5066", "Commune", "Dépannage Veyrier"),
        ]
    )
    assert is_number_typing("5022")
    assert not is_number_typing("gilg")
    assert [p.number for p in projects.search("gilg")] == ["2026-5022", "2025-4812"]
    assert [p.number for p in projects.search("veyrier depannage")] == ["2026-5066"]
    assert projects.resolve("5022") == "5022"  # As typed.
    assert projects.resolve("2026-5022") == "5022"
    assert projects.designation("5066") == "Dépannage Veyrier"
    assert projects.resolve("9999") == "9999"
    assert ProjectChoice("2026-5022").short == "5022"


def test_sub_project_numbers() -> None:
    assert ProjectChoice("2026-5293-2").short == "5293-2"
    assert ProjectChoice("5293-2").short == "5293-2"
    assert ProjectChoice("2026-5293").short == "5293"
    projects = ProjectDirectory(
        [
            ProjectChoice("2026-5293", "Aéroport", "Portes SSBD"),
            ProjectChoice("2026-5076-2", "", "IATA"),
        ]
    )
    assert projects.designation("5293-2") == "Portes SSBD"  # Base project's designation.
    assert projects.is_known("5293-2")
    assert projects.resolve("5293-2") == "5293-2"  # The typed sub-project is kept.
    assert projects.resolve("5076-2") == "5076-2"
    assert projects.designation("5076-2") == "IATA"
    assert projects.designation("9999-3") == ""  # No dossier: accepted, no designation.


def test_hours_as_people_type_them() -> None:
    assert parse_hours("8") == 8
    assert parse_hours("8,5") == 8.5
    assert parse_hours("8.25") == 8.25
    assert parse_hours("8h30") == 8.5
    assert parse_hours("8:45") == 8.75
    assert parse_hours("8 h") == 8
    assert parse_hours("8h3") == 8.5
    assert parse_hours("abc") is None
    assert parse_hours("8h75") is None


def test_suggestions_are_ranked() -> None:
    projects = ProjectDirectory(
        [
            ProjectChoice("2026-5329", "Régie du Rhône", "Dépannage portail"),
            ProjectChoice("2026-5327", "Commune de Dardagny", "Barrière école"),
            ProjectChoice("2026-5320", "AIG", "Démontage paroi T2"),
            ProjectChoice("2026-5293-2", "AIG", "Portes SSBD"),
        ]
    )
    recents = [("5320", "Démontage paroi T2")]
    assert [s.value for s in suggest("", projects, recents)] == ["5320"]
    by_letter = suggest("d", projects, recents)
    # No code for « d » (maladie only holds it); designations starting so come first.
    assert [s.value for s in by_letter] == ["5320", "5329", "5327", "5293-2"]
    assert by_letter[1].text == "5329 · Dépannage portail · Régie du Rhône"
    assert [s.value for s in suggest("co", projects)][:2] == ["CONGÉ", "COMP. HS"]
    assert [s.value for s in suggest("529", projects)] == ["5293-2"]
    assert [s.value for s in suggest("32", projects)] == ["5329", "5327", "5320"]
    assert [s.value for s in suggest("paroi aig", projects)] == ["5320"]
