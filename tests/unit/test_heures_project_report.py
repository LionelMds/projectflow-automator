"""« Heures par projet »: the report, its saved groups and its ways out."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

from projectflow.core.heures.codes import EntryCode
from projectflow.core.heures.models import NightSpan, PersonSheet, TimeEntry
from projectflow.core.heures.project_groups import ProjectGroup, ProjectGroups
from projectflow.core.heures.project_report import (
    SEVERAL_NUMBERS,
    OverviewFilter,
    ProjectSelection,
    build_overview,
    build_report,
    parse_numbers,
    written_numbers,
)
from projectflow.core.heures.project_report_export import (
    filter_text,
    overview_csv,
    overview_html,
    overview_period_text,
    overview_table,
    period_text,
    records,
    summary_table,
    table_tsv,
    to_csv,
    to_html,
    to_tsv,
    write_csv,
    write_overview_csv,
    write_overview_xlsx,
    write_xlsx,
)
from projectflow.core.heures.projects import ProjectChoice, ProjectDirectory

JAN_12 = date(2026, 1, 12)
JAN_13 = date(2026, 1, 13)
FEB_2 = date(2026, 2, 2)

PROJECTS = ProjectDirectory(
    [
        ProjectChoice("2026-5293", "Commune", "Garde-corps école"),
        ProjectChoice("2026-5301", "Régie", "Portail parking"),
    ]
)


def sheets() -> list[PersonSheet]:
    night = NightSpan(start=20 * 60, end=28 * 60, pause=30)
    return [
        PersonSheet("Karim", full_name="Karim Benali").with_entries(
            [
                TimeEntry(day=JAN_12, project="5293", hours=8),
                TimeEntry(day=JAN_13, project="2026-5293", designation="Pose", hours=4.5),
                TimeEntry(day=JAN_13, project="5293-2", hours=3.5),
                TimeEntry(day=FEB_2, project="5301", hours=6),
                TimeEntry(day=FEB_2, code=EntryCode.CONGE, hours=8),
                TimeEntry(day=FEB_2, project="5293", hours=0),
            ]
        ),
        PersonSheet("Romain").with_entries(
            [
                TimeEntry(day=JAN_12, project="5293", night=night, hours=night.hours),
                TimeEntry(day=JAN_13, project="5301 / 5293", hours=9),
                TimeEntry(day=JAN_13, project="4947", hours=2),
            ]
        ),
        PersonSheet("Loic").with_entries([TimeEntry(day=JAN_12, project="4947", hours=8)]),
    ]


def test_numbers_typed_in_one_box_are_split_and_kept_once() -> None:
    assert parse_numbers("5031 / 4952, 2026-5034;5031") == ("5031", "4952", "5034")
    assert parse_numbers("   ") == ()


def test_numbers_written_in_a_cell() -> None:
    assert written_numbers("5031 / 4952 /5034") == ("5031", "4952", "5034")
    assert written_numbers("2026-5293") == ("5293",)
    assert written_numbers("5293 bis") == ("5293",)
    assert written_numbers("Atelier divers") == ("Atelier divers",)
    assert written_numbers("") == ()


def test_one_number_gives_everyone_s_hours_with_its_sub_projects() -> None:
    report = build_report(sheets(), ProjectSelection(("5293",)), PROJECTS)

    assert [person.sheet for person in report.people] == ["Karim", "Romain"]
    karim, romain = report.people
    assert karim.person == "Karim Benali"
    assert karim.hours == 16
    assert [(number.number, number.hours) for number in karim.numbers] == [
        ("5293", 12.5),
        ("5293-2", 3.5),
    ]
    assert romain.hours == 7.5
    assert romain.lines[0].night
    assert report.total == 23.5
    assert report.numbers == ("5293", "5293-2")
    assert report.hours_on("5293") == 20
    # The typed designation wins, else the project's own.
    assert [line.designation for line in karim.numbers[0].lines] == ["Garde-corps école", "Pose"]
    # The sub-project missing from the list takes its project's designation.
    assert karim.numbers[1].designation == "Garde-corps école"
    assert (report.first_day, report.last_day) == (JAN_12, JAN_13)


def test_the_exact_number_leaves_the_sub_projects_out() -> None:
    report = build_report(sheets(), ProjectSelection(("5293",), with_subprojects=False))

    assert report.numbers == ("5293",)
    assert report.total == 20


def test_several_numbers_are_grouped() -> None:
    report = build_report(sheets(), ProjectSelection(("5301", "5293")), PROJECTS)

    assert report.total == 29.5
    # The numbers of the selection first, in its order, each followed by its sub-projects.
    assert report.numbers == ("5301", "5293", "5293-2")
    assert report.people[0].hours_on("5301") == 6


def test_a_period_limits_the_lines() -> None:
    report = build_report(
        sheets(), ProjectSelection(("5293", "5301"), start=JAN_13, end=FEB_2), PROJECTS
    )

    assert report.total == 14
    assert [person.sheet for person in report.people] == ["Karim"]
    assert period_text(report) == "du 13.01.2026 au 02.02.2026"


def test_a_cell_with_several_numbers_is_listed_apart_and_not_counted() -> None:
    report = build_report(sheets(), ProjectSelection(("5301",)), PROJECTS)

    assert report.total == 6
    assert [(line.sheet, line.number, line.hours) for line in report.unsplit] == [
        ("Romain", "5301 / 5293", 9)
    ]


def test_nothing_asked_or_nothing_found_is_an_empty_report() -> None:
    assert build_report(sheets(), ProjectSelection()).is_empty
    report = build_report(sheets(), ProjectSelection(("9999",)))
    assert report.is_empty
    assert report.total == 0
    assert period_text(report) == ""


def test_summary_table_crosses_people_and_numbers() -> None:
    report = build_report(sheets(), ProjectSelection(("5293", "5301")), PROJECTS)

    assert summary_table(report) == [
        ["Personne", "5293", "5293-2", "5301", "Total"],
        ["Karim Benali", 12.5, 3.5, 6, 22],
        ["Romain", 7.5, 0, 0, 7.5],
        ["Total", 20, 3.5, 6, 29.5],
    ]


def test_records_are_one_row_per_line_free_of_layout() -> None:
    report = build_report(sheets(), ProjectSelection(("5293",)), PROJECTS)

    first, *_rest, last = records(report)
    assert (first.employee, first.day, first.project, first.description, first.hours) == (
        "Karim Benali",
        JAN_12,
        "5293",
        "Garde-corps école",
        8,
    )
    assert last.description == "Garde-corps école (nuit)"
    assert sum(record.hours for record in records(report)) == report.total


def test_clipboard_text_and_csv_follow_the_decimal_sign() -> None:
    report = build_report(sheets(), ProjectSelection(("5293",)), PROJECTS)

    tsv = to_tsv(report, ",")
    summary, detail = tsv.split("\n\n")
    assert summary.splitlines()[1] == "Karim Benali\t12,5\t3,5\t16"
    assert detail.splitlines()[0] == "Personne\tDate\tN° projet\tDésignation\tHeures"
    assert detail.splitlines()[2] == "Karim Benali\t13.01.2026\t5293\tPose\t4,5"
    assert to_csv(report).splitlines()[2] == "Karim Benali;13.01.2026;5293;Pose;4.5"


def test_csv_file_opens_in_excel_with_its_accents(tmp_path: Path) -> None:
    report = build_report(sheets(), ProjectSelection(("5293",)), PROJECTS)
    path = tmp_path / "heures.csv"

    write_csv(report, path, ",")

    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    assert "Désignation" in raw.decode("utf-8-sig")
    assert raw.count(b"\r\n") == len(report.lines) + 1


def test_excel_file_has_a_summary_and_the_lines_as_numbers_and_dates(tmp_path: Path) -> None:
    report = build_report(sheets(), ProjectSelection(("5293", "5301")), PROJECTS)
    path = tmp_path / "heures.xlsx"

    write_xlsx(report, path, printed="Édité le 09.12.2026")

    workbook = load_workbook(path)
    assert workbook.sheetnames == ["Résumé", "Détail", "À répartir"]
    summary = [[cell.value for cell in row] for row in workbook["Résumé"].iter_rows()]
    assert summary[0][0] == "Heures par projet"
    assert summary[1][0] == "N° : 5293 + 5301, avec les sous-projets"
    assert summary[3][0] == "Édité le 09.12.2026"
    assert summary[-1] == ["Total", 20, 3.5, 6, 29.5]
    detail = [[cell.value for cell in row] for row in workbook["Détail"].iter_rows()]
    assert detail[0] == ["Personne", "Date", "N° projet", "Désignation", "Heures"]
    assert detail[1][1].date() == JAN_12
    assert detail[1][4] == 8
    assert len(detail) == len(report.lines) + 1
    apart = [[cell.value for cell in row] for row in workbook["À répartir"].iter_rows()]
    assert apart[1][2] == "5301 / 5293"


def test_printed_page_holds_the_totals_and_escapes_what_was_typed() -> None:
    odd = [PersonSheet("A<b>").with_entries([TimeEntry(day=JAN_12, project="5293", hours=1.5)])]
    page = to_html(build_report(odd, ProjectSelection(("5293",))), printed="Édité", decimal=",")

    assert "A&lt;b&gt;" in page
    assert "A<b>" not in page
    assert "1,5" in page
    assert "lun. 12.01.2026" in page


def test_groups_are_saved_and_read_again(tmp_path: Path) -> None:
    path = tmp_path / "config" / "heures-groupes.json"
    groups = ProjectGroups.load(path)
    assert groups.groups == []

    groups.upsert(ProjectGroup(name="  Chantier   école ", numbers=["2026-5293", "5301", "5293"]))
    groups.upsert(ProjectGroup(name="Aéroport", numbers=["4947"], with_subprojects=False))
    groups.save(path)
    read = ProjectGroups.load(path)

    assert [group.name for group in read.groups] == ["Aéroport", "Chantier école"]
    school = read.find("chantier école")
    assert school is not None
    assert school.numbers == ["5293", "5301"]
    assert school.same_numbers(("5301", "2026-5293"))
    assert not read.groups[0].with_subprojects

    read.upsert(ProjectGroup(name="CHANTIER ÉCOLE", numbers=["5293"]))
    assert len(read.groups) == 2
    assert read.remove("aéroport")
    assert not read.remove("aéroport")


def test_a_group_needs_a_name() -> None:
    with pytest.raises(ValueError, match="nom"):
        ProjectGroup(name="   ", numbers=["5293"])


def test_an_unreadable_groups_file_is_set_aside_not_lost(tmp_path: Path) -> None:
    path = tmp_path / "heures-groupes.json"
    path.write_text("{ not json", encoding="utf-8")

    assert ProjectGroups.load(path).groups == []
    assert not path.exists()
    assert (tmp_path / "heures-groupes.json.bak").read_text(encoding="utf-8") == "{ not json"


# -- overview ----------------------------------------------------------------


def overview_sheets() -> list[PersonSheet]:
    return [
        *sheets(),
        PersonSheet("Sam").with_entries(
            [
                TimeEntry(day=JAN_12, code=EntryCode.ATELIER, hours=3),
                TimeEntry(day=JAN_12, designation="RDV Ortiz", hours=0.5),
                TimeEntry(day=JAN_13, project="6001", designation="Dépannage T2", hours=2),
            ]
        ),
    ]


def test_overview_crosses_every_number_with_everyone() -> None:
    overview = build_overview(overview_sheets(), PROJECTS)

    assert [row.number for row in overview.rows] == [
        "6001",
        "5301",
        "5293",
        "5293-2",
        "4947",
        "(sans n°)",
        "5301 / 5293",
        "ATELIER",
    ]
    assert [name for _sheet, name in overview.people] == ["Karim Benali", "Romain", "Loic", "Sam"]
    by_number = {row.number: row for row in overview.rows}
    assert by_number["5293"].hours == 20
    assert by_number["5293"].hours_of("Karim") == 12.5
    assert (by_number["5293"].designation, by_number["5293"].client) == (
        "Garde-corps école",
        "Commune",
    )
    # A sub-project missing from the list takes its project's designation and client.
    assert by_number["5293-2"].client == "Commune"
    # A number the list does not know is described by what was typed on its line.
    assert by_number["6001"].designation == "Dépannage T2"
    assert by_number["(sans n°)"].designation == "RDV Ortiz"
    assert by_number["5301 / 5293"].designation == SEVERAL_NUMBERS
    assert not by_number["ATELIER"].is_project
    # Every hour worked is there once; the leave is not work.
    assert overview.total == 54
    assert overview.hours_of("Karim") == 22
    assert overview.numbers == ("6001", "5301", "5293", "5293-2", "4947")


def test_overview_filters_by_words_of_the_designation_and_of_the_client() -> None:
    overview = build_overview(overview_sheets(), PROJECTS)

    school = overview.filtered(OverviewFilter(designation="ECOLE garde"))
    assert [row.number for row in school.rows] == ["5293", "5293-2"]
    assert [sheet for sheet, _name in school.people] == ["Karim", "Romain"]
    assert school.total == 23.5

    client = overview.filtered(OverviewFilter(client="régie"))
    assert [row.number for row in client.rows] == ["5301"]

    both = overview.filtered(OverviewFilter(designation="portail", client="commune"))
    assert both.rows == ()
    assert both.total == 0
    assert overview.filtered(OverviewFilter(designation="  ")) is overview


def test_overview_keeps_to_a_period() -> None:
    overview = build_overview(overview_sheets(), PROJECTS, start=FEB_2, end=FEB_2)

    assert [row.number for row in overview.rows] == ["5301"]
    assert overview.total == 6
    assert overview_period_text(overview) == "du 02.02.2026 au 02.02.2026"


def test_overview_table_and_its_ways_out(tmp_path: Path) -> None:
    wanted = OverviewFilter(designation="garde", client="commune")
    overview = build_overview(overview_sheets(), PROJECTS).filtered(wanted)

    assert overview_table(overview) == [
        ["N° projet", "Désignation", "Client", "Karim Benali", "Romain", "Total"],
        ["5293", "Garde-corps école", "Commune", 12.5, 7.5, 20],
        ["5293-2", "Garde-corps école", "Commune", 3.5, 0, 3.5],
        ["Total", "", "", 16, 7.5, 23.5],
    ]
    assert filter_text(wanted) == "désignation « garde » · client « commune »"
    assert table_tsv(overview_table(overview), ",").splitlines()[2] == (
        "5293-2\tGarde-corps école\tCommune\t3,5\t0\t3,5"
    )
    assert overview_csv(overview).splitlines()[1] == "5293;Garde-corps école;Commune;12.5;7.5;20"

    write_overview_csv(overview, tmp_path / "globale.csv", ",")
    assert (tmp_path / "globale.csv").read_bytes().startswith(b"\xef\xbb\xbf")

    write_overview_xlsx(overview, tmp_path / "globale.xlsx", wanted=wanted, printed="Édité")
    sheet = load_workbook(tmp_path / "globale.xlsx")["Vue globale"]
    rows = [[cell.value for cell in row] for row in sheet.iter_rows()]
    assert rows[0][0] == "Heures par projet · vue globale"
    assert rows[1][0] == "Période : toute la fiche"
    assert rows[2][0] == "Filtre : désignation « garde » · client « commune »"
    assert rows[-1] == ["Total", None, None, 16, 7.5, 23.5]

    page = overview_html(overview, wanted=wanted, printed="Édité", decimal=",")
    assert "Filtre : désignation « garde »" in page
    assert "23,5" in page
