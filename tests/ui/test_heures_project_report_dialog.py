"""The « Heures par projet » window and its button in the « Heures » tab."""

from __future__ import annotations

from collections.abc import Coroutine
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QPushButton

from projectflow.core.heures.models import PersonSheet, TimeEntry
from projectflow.core.heures.project_groups import ProjectGroup, ProjectGroups
from projectflow.core.heures.projects import ProjectChoice, ProjectDirectory
from projectflow.exceptions import ConfigError
from projectflow.ui.heures.controller import HeuresController, HeuresHooks
from projectflow.ui.heures.heures_tab import HeuresTab
from projectflow.ui.heures.project_report_dialog import (
    COL_HOURS,
    COL_NAME,
    FREE_SELECTION,
    VIEW_DETAIL,
    VIEW_OVERVIEW,
    ProjectReportDialog,
)

TODAY = date(2026, 12, 9)
JAN_12 = date(2026, 1, 12)
JAN_13 = date(2026, 1, 13)

PROJECTS = ProjectDirectory(
    [
        ProjectChoice("2026-5293", "Commune", "Garde-corps école"),
        ProjectChoice("2026-5301", "Régie", "Portail parking"),
    ]
)


def sheets() -> list[PersonSheet]:
    return [
        PersonSheet("Karim", full_name="Karim Benali").with_entries(
            [
                TimeEntry(day=JAN_12, project="5293", hours=8),
                TimeEntry(day=JAN_13, project="5293-2", hours=3.5),
                TimeEntry(day=JAN_13, project="5301", hours=4),
            ]
        ),
        PersonSheet("Romain").with_entries(
            [
                TimeEntry(day=JAN_12, project="5293", hours=7.5),
                TimeEntry(day=JAN_13, project="5301 / 5293", hours=9),
            ]
        ),
    ]


def _dialog(qtbot: Any, groups: ProjectGroups | None = None) -> ProjectReportDialog:
    saved: list[ProjectGroups] = []
    dialog = ProjectReportDialog(
        sheets(), PROJECTS, groups=groups, save_groups=saved.append, today=TODAY
    )
    dialog.saved = saved  # type: ignore[attr-defined]
    qtbot.addWidget(dialog)
    dialog.show()
    return dialog


def _top_rows(dialog: ProjectReportDialog) -> list[tuple[str, str]]:
    tree = dialog.tree
    return [
        (tree.topLevelItem(row).text(COL_NAME), tree.topLevelItem(row).text(COL_HOURS))
        for row in range(tree.topLevelItemCount())
    ]


def test_nothing_asked_shows_the_hint_and_no_way_out(qtbot: Any) -> None:
    dialog = _dialog(qtbot)

    assert not dialog.hint_label.isHidden()
    assert dialog.tree.isHidden()
    assert dialog.total_label.text() == ""
    assert not any(control.isEnabled() for control in dialog.export_buttons.values())
    assert not dialog.save_group_button.isEnabled()
    # Entrée belongs to the number box: no button of the window takes it.
    assert not any(control.autoDefault() for control in dialog.findChildren(QPushButton))


def test_a_typed_number_shows_everyone_s_hours(qtbot: Any) -> None:
    dialog = _dialog(qtbot)

    dialog.number_edit.setText("5293")
    dialog.add_typed()

    assert dialog.numbers() == ("5293",)
    assert dialog.number_edit.text() == ""
    assert dialog.total_label.text() == "19 h"
    assert _top_rows(dialog) == [
        ("Karim Benali", "11.5"),
        ("Romain", "7.5"),
        ("Total", "19"),
        ("À répartir (non compté)", "9"),
    ]
    karim = dialog.tree.topLevelItem(0)
    assert [karim.child(i).text(COL_NAME) for i in range(karim.childCount())] == ["5293", "5293-2"]
    assert karim.child(0).child(0).text(COL_NAME) == "lun. 12.01.2026"
    assert "5293 : 15.5 h" in dialog.summary_label.text()
    assert not dialog.warning_label.isHidden()
    assert all(control.isEnabled() for control in dialog.export_buttons.values())


def test_several_numbers_group_and_a_chip_removes_one(qtbot: Any) -> None:
    dialog = _dialog(qtbot)

    dialog.number_edit.setText("5293, 5301 5293")
    dialog.add_typed()

    assert dialog.numbers() == ("5293", "5301")
    assert dialog.total_label.text() == "23 h"

    def chips() -> list[QPushButton]:
        return [c for c in dialog.chips.findChildren(QPushButton) if not c.isHidden()]

    # A chip added to a window already shown appears at the next turn of the event loop.
    qtbot.waitUntil(lambda: len(chips()) == len(dialog.numbers()))
    assert [chip.accessibleName() for chip in chips()] == ["Retirer 5293", "Retirer 5301"]
    chips()[0].click()

    assert dialog.numbers() == ("5301",)
    assert dialog.total_label.text() == "4 h"


def test_a_site_is_found_by_its_name(qtbot: Any) -> None:
    dialog = _dialog(qtbot)

    dialog.number_edit.setText("portail")
    dialog.add_typed()

    assert dialog.numbers() == ("5301",)

    dialog.number_edit.setText("zzz introuvable")
    dialog.add_typed()

    assert dialog.numbers() == ("5301",)
    assert "Aucun chantier trouvé" in dialog.status_label.text()


def test_sub_projects_and_period_change_the_total(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.set_numbers(["5293"])

    dialog.subprojects_box.setChecked(False)
    assert dialog.total_label.text() == "15.5 h"

    dialog.subprojects_box.setChecked(True)
    assert not dialog.start_edit.isEnabled()
    dialog.period_box.setChecked(True)
    dialog.start_edit.setDate(JAN_13)
    dialog.end_edit.setDate(JAN_13)

    assert dialog.total_label.text() == "3.5 h"
    assert dialog.selection().start == JAN_13

    dialog.start_edit.setDate(date(2026, 6, 1))
    dialog.end_edit.setDate(date(2026, 6, 30))
    assert dialog.total_label.text() == "0 h"
    assert "Aucune heure saisie" in dialog.summary_label.text()
    assert not dialog.export_buttons["xlsx"].isEnabled()


def test_a_selection_is_saved_as_a_group_and_found_again(qtbot: Any) -> None:
    groups = ProjectGroups()
    dialog = _dialog(qtbot, groups)
    dialog.set_numbers(["5293", "5301"])
    dialog.subprojects_box.setChecked(False)

    assert not dialog.save_group("   ")
    assert dialog.save_group("Chantier école")

    assert dialog.saved == [groups]  # type: ignore[attr-defined]
    assert dialog.group_combo.currentText() == "Chantier école"
    assert dialog.delete_group_button.isEnabled()
    assert dialog.default_file_name() == "Heures Chantier école 2026-12-09"

    # Changing the numbers leaves the group: it is a free selection again.
    dialog.add_numbers("4947")
    assert dialog.group_combo.currentText() == FREE_SELECTION
    assert dialog.default_file_name() == "Heures 5293+5301+4947 2026-12-09"

    dialog.subprojects_box.setChecked(True)
    dialog.choose_group("Chantier école")
    assert dialog.numbers() == ("5293", "5301")
    assert not dialog.subprojects_box.isChecked()

    dialog.delete_group()
    assert groups.groups == []
    assert dialog.group_combo.count() == 1


def test_groups_that_cannot_be_saved_say_so(qtbot: Any) -> None:
    def refuse(_groups: ProjectGroups) -> None:
        raise ConfigError("Impossible d'enregistrer les groupes de projets: X")

    dialog = ProjectReportDialog(sheets(), PROJECTS, save_groups=refuse, today=TODAY)
    qtbot.addWidget(dialog)
    dialog.set_numbers(["5293"])

    assert not dialog.save_group("Essai")
    assert "Impossible d'enregistrer" in dialog.status_label.text()


def test_copy_puts_both_tables_in_the_clipboard(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.set_numbers(["5293"])

    dialog.copy()

    text = QGuiApplication.clipboard().text()
    assert text.splitlines()[0] == "Personne\t5293\t5293-2\tTotal"
    assert "Personne\tDate\tN° projet\tDésignation\tHeures" in text
    assert "Copié" in dialog.status_label.text()


def test_excel_csv_and_pdf_files_are_written(qtbot: Any, tmp_path: Path) -> None:
    dialog = _dialog(qtbot, ProjectGroups(groups=[ProjectGroup(name="École", numbers=["5293"])]))
    dialog.choose_group("École")

    assert dialog.export_xlsx(tmp_path / "heures.xlsx")
    assert dialog.export_csv(tmp_path / "heures.csv")
    assert dialog.export_pdf(tmp_path / "heures.pdf")

    workbook = load_workbook(tmp_path / "heures.xlsx")
    assert workbook["Résumé"]["A4"].value == "Édité le 09.12.2026"
    assert "Karim Benali" in (tmp_path / "heures.csv").read_text(encoding="utf-8-sig")
    assert (tmp_path / "heures.pdf").read_bytes().startswith(b"%PDF")
    assert str(tmp_path / "heures.pdf") in dialog.status_label.text()


def test_a_file_that_cannot_be_written_says_so(qtbot: Any, tmp_path: Path) -> None:
    dialog = _dialog(qtbot)
    dialog.set_numbers(["5293"])

    assert not dialog.export_xlsx(tmp_path / "absent" / "heures.xlsx")
    assert not dialog.export_pdf(tmp_path / "absent" / "heures.pdf")
    assert "non enregistré" in dialog.status_label.text()


def _controller(tab: HeuresTab, tmp_path: Path) -> HeuresController:
    def schedule(coroutine: Coroutine[Any, Any, None]) -> None:
        coroutine.close()

    def no_workbook() -> Any:
        raise ConfigError("Aucune fiche d'heures")

    async def no_repertoire(_year: int) -> Any:
        raise ConfigError("Aucun répertoire")

    hooks = HeuresHooks(
        open_workbook=no_workbook,
        read_repertoire=no_repertoire,
        schedule=schedule,
        open_workbook_file=lambda: None,
    )
    return HeuresController(
        tab, hooks=hooks, today=lambda: TODAY, groups_path=tmp_path / "heures-groupes.json"
    )


def test_the_tab_button_opens_the_window_on_its_timesheets(qtbot: Any, tmp_path: Path) -> None:
    tab = HeuresTab(today=TODAY)
    qtbot.addWidget(tab)
    tab.show()
    controller = _controller(tab, tmp_path)

    assert not tab.report_button.isEnabled()

    tab.set_projects(PROJECTS)
    tab.set_sheets(sheets())
    tab.report_button.click()
    dialog = controller.report_dialog

    assert dialog is not None
    assert dialog.isVisible()
    dialog.set_numbers(["5293"])
    assert dialog.total_label.text() == "19 h"
    assert dialog.save_group("École")
    assert ProjectGroups.load(tmp_path / "heures-groupes.json").find("école") is not None

    # Asked again: a new window, with the group saved by the first.
    tab.report_button.click()
    assert controller.report_dialog is not dialog
    assert controller.report_dialog is not None
    assert controller.report_dialog.group_combo.findData("École") == 1
    controller.report_dialog.close()


def test_the_button_stays_with_the_office(qtbot: Any) -> None:
    tab = HeuresTab(today=TODAY)
    qtbot.addWidget(tab)
    tab.show()
    tab.set_sheets(sheets())

    assert not tab.report_button.isHidden()

    # The Excel timesheet hides people and imports, not the hours per project.
    tab.set_excel_mode(excel=True)
    assert not tab.report_button.isHidden()

    tab.set_office_poste(office=False)
    assert tab.report_button.isHidden()


@pytest.mark.parametrize("typed", ["", "   "])
def test_an_empty_box_adds_nothing(qtbot: Any, typed: str) -> None:
    dialog = _dialog(qtbot)

    dialog.number_edit.setText(typed)
    dialog.add_typed()

    assert dialog.numbers() == ()


# -- overview ----------------------------------------------------------------


def _overview_rows(dialog: ProjectReportDialog) -> list[list[str]]:
    tree = dialog.overview_tree
    return [
        [tree.topLevelItem(row).text(column) for column in range(tree.columnCount())]
        for row in range(tree.topLevelItemCount())
    ]


def test_the_overview_crosses_every_number_with_everyone(qtbot: Any) -> None:
    dialog = _dialog(qtbot)

    assert dialog.view() == VIEW_DETAIL
    dialog.overview_button.click()

    assert dialog.view() == VIEW_OVERVIEW
    assert dialog.pages.currentIndex() == 1
    headers = [
        dialog.overview_tree.headerItem().text(column)
        for column in range(dialog.overview_tree.columnCount())
    ]
    assert headers == ["N° projet", "Désignation", "Client", "Karim Benali", "Romain", "Total"]
    assert _overview_rows(dialog) == [
        ["5301", "Portail parking", "Régie", "4", "", "4"],
        ["5293", "Garde-corps école", "Commune", "8", "7.5", "15.5"],
        ["5293-2", "Garde-corps école", "Commune", "3.5", "", "3.5"],
        ["5301 / 5293", "Plusieurs n° dans la même case", "", "", "9", "9"],
        ["Total", "", "", "15.5", "16.5", "32"],
    ]
    assert dialog.overview_total_label.text() == "32 h"
    assert dialog.overview_summary_label.text() == "4 n° · 2 personnes"
    # Nothing is asked in the first view, yet the overview has something to export.
    assert all(control.isEnabled() for control in dialog.export_buttons.values())

    dialog.detail_view_button.click()
    assert dialog.view() == VIEW_DETAIL
    assert not any(control.isEnabled() for control in dialog.export_buttons.values())


def test_the_overview_is_filtered_by_designation_and_by_client(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)

    dialog.designation_filter.setText("garde ECOLE")

    assert [row[0] for row in _overview_rows(dialog)] == ["5293", "5293-2", "Total"]
    assert dialog.overview_total_label.text() == "19 h"
    assert dialog.overview_summary_label.text() == "2 n° sur 4 · 2 personnes"
    assert dialog.default_file_name() == "Heures vue globale garde ECOLE 2026-12-09"

    dialog.designation_filter.clear()
    dialog.client_filter.setText("régie")

    assert _overview_rows(dialog) == [
        ["5301", "Portail parking", "Régie", "4", "4"],
        ["Total", "", "", "4", "4"],
    ]

    dialog.client_filter.setText("introuvable")

    assert _overview_rows(dialog) == []
    assert dialog.overview_summary_label.text() == "Aucun n° ne correspond à ce filtre."
    assert not dialog.detail_button.isEnabled()
    assert not dialog.export_buttons["xlsx"].isEnabled()


def test_the_period_limits_both_views(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)

    dialog.period_box.setChecked(True)
    dialog.start_edit.setDate(JAN_12)
    dialog.end_edit.setDate(JAN_12)

    assert [row[0] for row in _overview_rows(dialog)] == ["5293", "Total"]
    assert dialog.overview_total_label.text() == "15.5 h"


def test_the_numbers_shown_go_to_the_first_view_for_their_detail(qtbot: Any) -> None:
    dialog = _dialog(qtbot, ProjectGroups(groups=[ProjectGroup(name="École", numbers=["5301"])]))
    dialog.choose_group("École")
    dialog.show_view(VIEW_OVERVIEW)
    dialog.designation_filter.setText("garde")

    dialog.detail_button.click()

    assert dialog.view() == VIEW_DETAIL
    # Each number as written: the sub-project is in the list on its own.
    assert dialog.numbers() == ("5293", "5293-2")
    assert not dialog.subprojects_box.isChecked()
    assert dialog.group_combo.currentText() == FREE_SELECTION
    assert dialog.total_label.text() == "19 h"
    assert dialog.save_group_button.isEnabled()


def test_the_overview_goes_out_as_it_is_shown(qtbot: Any, tmp_path: Path) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)
    dialog.client_filter.setText("commune")

    dialog.copy()
    assert dialog.export_xlsx(tmp_path / "globale.xlsx")
    assert dialog.export_csv(tmp_path / "globale.csv")
    assert dialog.export_pdf(tmp_path / "globale.pdf")

    copied = QGuiApplication.clipboard().text().splitlines()
    assert copied[0].split("\t") == [
        "N° projet",
        "Désignation",
        "Client",
        "Karim Benali",
        "Romain",
        "Total",
    ]
    assert len(copied) == 4
    sheet = load_workbook(tmp_path / "globale.xlsx")["Vue globale"]
    assert sheet["A3"].value == "Filtre : client « commune »"
    assert "5293-2" in (tmp_path / "globale.csv").read_text(encoding="utf-8-sig")
    assert (tmp_path / "globale.pdf").read_bytes().startswith(b"%PDF")


def test_many_numbers_wrap_instead_of_widening_the_window(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    width = dialog.width()

    dialog.set_numbers([str(number) for number in range(5200, 5240)])
    qtbot.waitUntil(lambda: dialog.chips.height() > 60)

    assert dialog.width() == width
    assert dialog.chips.width() <= width
