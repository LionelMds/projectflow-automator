"""The « Heures par projet » window and its button in the « Heures » tab."""

from __future__ import annotations

from collections.abc import Coroutine
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QPushButton, QTreeWidget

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


# -- sorting and widths of the columns ------------------------------------------


def _titles(tree: QTreeWidget) -> list[str]:
    return [tree.headerItem().text(column) for column in range(tree.columnCount())]


def _sorted_by(dialog_columns: Any, tree: QTreeWidget) -> tuple[str, bool] | None:
    """Title carrying the arrow and whether it points down; None when no title has one."""
    marked = [
        tree.headerItem().text(column)
        for column in range(tree.columnCount())
        if not tree.headerItem().icon(column).isNull()
    ]
    assert len(marked) <= 1
    return (marked[0], dialog_columns.descending) if marked else None


def _click_title(qtbot: Any, tree: QTreeWidget, column: int) -> None:
    header = tree.header()
    spot = QPoint(header.sectionViewportPosition(column) + 12, header.height() // 2)
    qtbot.mouseClick(header.viewport(), Qt.MouseButton.LeftButton, pos=spot)


def _widths(tree: QTreeWidget) -> list[int]:
    return [tree.header().sectionSize(column) for column in range(tree.columnCount())]


def test_a_click_on_a_title_sorts_the_overview_and_the_total_stays_last(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)
    tree = dialog.overview_tree
    total = tree.columnCount() - 1

    # Hours open on the largest: that is what one looks for.
    _click_title(qtbot, tree, total)
    assert [row[0] for row in _overview_rows(dialog)] == [
        "5293",
        "5301 / 5293",
        "5301",
        "5293-2",
        "Total",
    ]
    assert _sorted_by(dialog.overview_columns, tree) == ("Total", True)
    assert dialog.overview_total_label.text() == "32 h"

    _click_title(qtbot, tree, total)
    assert [row[0] for row in _overview_rows(dialog)] == [
        "5293-2",
        "5301",
        "5301 / 5293",
        "5293",
        "Total",
    ]
    assert _sorted_by(dialog.overview_columns, tree) == ("Total", False)

    # A third click gives the order of the start back.
    _click_title(qtbot, tree, total)
    assert [row[0] for row in _overview_rows(dialog)][:2] == ["5301", "5293"]
    assert _sorted_by(dialog.overview_columns, tree) is None

    # A text column opens from A to Z, the rows without one last.
    _click_title(qtbot, tree, 2)
    assert [row[0] for row in _overview_rows(dialog)] == [
        "5293",
        "5293-2",
        "5301",
        "5301 / 5293",
        "Total",
    ]
    assert _sorted_by(dialog.overview_columns, tree) == ("Client", False)


def test_the_sort_follows_someone_through_the_filter_and_into_the_ways_out(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)
    tree = dialog.overview_tree

    dialog.overview_columns.toggle(4)
    assert _sorted_by(dialog.overview_columns, tree) == ("Romain", True)
    assert [row[0] for row in _overview_rows(dialog)] == [
        "5301 / 5293",
        "5293",
        "5301",
        "5293-2",
        "Total",
    ]
    dialog.copy()
    copied = [line.split("\t")[0] for line in QGuiApplication.clipboard().text().splitlines()]
    assert copied == ["N° projet", "5301 / 5293", "5293", "5301", "5293-2", "Total"]

    # Romain has nothing at this client: his column goes, and comes back sorted.
    dialog.client_filter.setText("régie")
    assert _titles(tree) == ["N° projet", "Désignation", "Client", "Karim Benali", "Total"]
    assert _sorted_by(dialog.overview_columns, tree) is None
    dialog.client_filter.clear()
    assert _sorted_by(dialog.overview_columns, tree) == ("Romain", True)
    assert _overview_rows(dialog)[0][0] == "5301 / 5293"


def test_the_detail_sorts_every_level_and_keeps_the_total_below(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.number_edit.setText("5293")
    dialog.add_typed()

    dialog.detail_columns.toggle(COL_HOURS)
    assert _sorted_by(dialog.detail_columns, dialog.tree) == ("Heures", True)
    assert [name for name, _hours in _top_rows(dialog)][:2] == ["Karim Benali", "Romain"]

    dialog.detail_columns.toggle(COL_HOURS)
    assert _top_rows(dialog) == [
        ("Romain", "7.5"),
        ("Karim Benali", "11.5"),
        ("Total", "19"),
        ("À répartir (non compté)", "9"),
    ]
    karim = dialog.tree.topLevelItem(1)
    assert [karim.child(row).text(COL_NAME) for row in range(karim.childCount())] == [
        "5293-2",
        "5293",
    ]
    assert dialog.report().people[0].sheet == "Romain"


def test_columns_keep_the_width_they_were_given(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)
    tree = dialog.overview_tree
    header = tree.header()
    qtbot.waitUntil(lambda: tree.viewport().width() > 600)

    # The designation takes the room the others leave: the list is as wide as its frame.
    qtbot.waitUntil(lambda: sum(_widths(tree)) == tree.viewport().width())

    header.resizeSection(0, 200)
    assert sum(_widths(tree)) == tree.viewport().width()
    dialog.designation_filter.setText("garde")
    dialog.designation_filter.clear()
    assert _widths(tree)[0] == 200

    # Once dragged itself, the designation stays as set, whatever the window does.
    header.resizeSection(1, 420)
    dialog.overview_columns.toggle(0)
    dialog.resize(dialog.width() + 120, dialog.height())
    qtbot.wait(50)
    assert _widths(tree)[:2] == [200, 420]


def test_every_column_of_the_detail_can_be_dragged(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.number_edit.setText("5293")
    dialog.add_typed()
    header = dialog.tree.header()
    qtbot.waitUntil(lambda: sum(_widths(dialog.tree)) == dialog.tree.viewport().width())

    header.resizeSection(COL_HOURS, 150)
    header.resizeSection(1, 260)
    dialog.subprojects_box.setChecked(False)

    assert _widths(dialog.tree)[1:] == [260, 150]


# -- rows unchecked to adjust the total ------------------------------------------


def _checks(dialog: ProjectReportDialog) -> dict[str, bool]:
    tree = dialog.overview_tree
    states = {}
    for index in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(index)
        if item.text(0) != "Total":
            states[item.text(0)] = item.checkState(0) == Qt.CheckState.Checked
    return states


def _click_row(qtbot: Any, tree: QTreeWidget, number: str, column: int = 1) -> None:
    item = next(
        tree.topLevelItem(index)
        for index in range(tree.topLevelItemCount())
        if tree.topLevelItem(index).text(0) == number
    )
    spot = tree.visualItemRect(item).center()
    spot.setX(tree.header().sectionViewportPosition(column) + 20)
    qtbot.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=spot)


def test_a_click_on_a_row_takes_it_out_of_the_totals(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)
    tree = dialog.overview_tree
    assert all(_checks(dialog).values())
    assert not dialog.check_all_button.isEnabled()

    # Anywhere on the row, not only on its box.
    _click_row(qtbot, tree, "5301 / 5293", column=4)

    assert _checks(dialog) == {"5301": True, "5293": True, "5293-2": True, "5301 / 5293": False}
    # The row stays in the list with its hours; the totals no longer hold them.
    assert _overview_rows(dialog) == [
        ["5301", "Portail parking", "Régie", "4", "", "4"],
        ["5293", "Garde-corps école", "Commune", "8", "7.5", "15.5"],
        ["5293-2", "Garde-corps école", "Commune", "3.5", "", "3.5"],
        ["5301 / 5293", "Plusieurs n° dans la même case", "", "", "9", "9"],
        ["Total", "", "", "15.5", "7.5", "23"],
    ]
    assert dialog.overview_total_label.text() == "23 h"
    assert dialog.overview_summary_label.text() == (
        "4 n° · 1 ligne décochée, non comptée · 2 personnes"
    )
    assert dialog.unchecked_rows() == {"5301 / 5293"}
    assert dialog.overview().total == 23

    # A second click counts it again; the total row itself answers no click.
    _click_row(qtbot, tree, "5301 / 5293")
    _click_row(qtbot, tree, "Total")
    assert all(_checks(dialog).values())
    assert dialog.overview_total_label.text() == "32 h"
    assert dialog.overview_summary_label.text() == "4 n° · 2 personnes"


def test_unchecked_rows_stay_out_through_the_sort_the_filter_and_the_ways_out(
    qtbot: Any, tmp_path: Path
) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)
    dialog.set_row_checked("5293", checked=False)
    dialog.set_row_checked("5301 / 5293", checked=False)

    # Romain has nothing left that counts: his column stays on screen, at zero.
    assert _overview_rows(dialog)[-1] == ["Total", "", "", "7.5", "0", "7.5"]
    dialog.overview_columns.toggle(5)
    assert _checks(dialog) == {"5293": False, "5301 / 5293": False, "5301": True, "5293-2": True}
    assert dialog.overview_total_label.text() == "7.5 h"

    dialog.copy()
    # The decimal sign of the copy is the one of the poste: a comma here, a point elsewhere.
    copied = [
        line.replace(",", ".").split(chr(9))
        for line in QGuiApplication.clipboard().text().splitlines()
    ]
    assert copied == [
        ["N° projet", "Désignation", "Client", "Karim Benali", "Total"],
        ["5301", "Portail parking", "Régie", "4", "4"],
        ["5293-2", "Garde-corps école", "Commune", "3.5", "3.5"],
        ["Total", "", "", "7.5", "7.5"],
    ]
    assert dialog.export_xlsx(tmp_path / "globale.xlsx")
    sheet = load_workbook(tmp_path / "globale.xlsx")["Vue globale"]
    assert sheet["A3"].value == "2 lignes décochées, non comptées"
    assert dialog.export_pdf(tmp_path / "globale.pdf")

    # Under a filter only the rows shown are told as left out.
    dialog.client_filter.setText("commune")
    assert _checks(dialog) == {"5293": False, "5293-2": True}
    assert dialog.overview_summary_label.text() == (
        "2 n° sur 4 · 1 ligne décochée, non comptée · 1 personne"
    )
    assert dialog.overview_total_label.text() == "3.5 h"

    # The detail takes the checked numbers only.
    dialog.detail_shown_numbers()
    assert dialog.numbers() == ("5293-2",)


def test_every_row_shown_is_unchecked_or_checked_at_once(qtbot: Any) -> None:
    dialog = _dialog(qtbot)
    dialog.show_view(VIEW_OVERVIEW)

    dialog.uncheck_all_button.click()
    assert not any(_checks(dialog).values())
    assert dialog.overview_total_label.text() == "0 h"
    assert _overview_rows(dialog)[-1] == ["Total", "", "", "0", "0", "0"]
    # Nothing counted: nothing to send out, nothing to detail.
    assert not any(control.isEnabled() for control in dialog.export_buttons.values())
    assert not dialog.detail_button.isEnabled()
    assert not dialog.uncheck_all_button.isEnabled()

    dialog.set_row_checked("5301", checked=True)
    assert dialog.overview_total_label.text() == "4 h"
    assert all(control.isEnabled() for control in dialog.export_buttons.values())

    # Only the rows shown are checked again: the others keep what the reader chose.
    dialog.client_filter.setText("commune")
    dialog.check_all_button.click()
    dialog.client_filter.clear()
    assert _checks(dialog) == {"5301": True, "5293": True, "5293-2": True, "5301 / 5293": False}
