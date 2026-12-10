"""« Heures par projet »: everyone's hours on one project number or several.

The window reads the timesheets as the tab holds them and never writes into them. The
numbers are typed (or found by the site's name), kept as a row of chips, and can be
saved as a named group. The result unfolds from the person to the number to the lines
typed. A second view, « Vue globale », crosses every number with everyone and is
filtered by words of the designation and of the client; its numbers can be sent to the
first view for their detail. Every way out (clipboard, Excel, CSV, PDF, printer) is one
entry of ``_exports`` reading what the view shows: a later transfer to another system
is one more entry.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Final

from PySide6.QtCore import (
    QDate,
    QLocale,
    QMarginsF,
    QSignalBlocker,
    QStringListModel,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QBrush,
    QFont,
    QGuiApplication,
    QPageLayout,
    QPageSize,
    QPdfWriter,
    QTextDocument,
)
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from projectflow.core.heures.models import PersonSheet, format_hours
from projectflow.core.heures.project_groups import ProjectGroup, ProjectGroups
from projectflow.core.heures.project_report import (
    REPORT_DESIGNATION,
    REPORT_HOURS,
    REPORT_NAME,
    OverviewColumn,
    OverviewFilter,
    ProjectOverview,
    ProjectReport,
    ProjectSelection,
    build_overview,
    build_report,
    number_key,
    parse_numbers,
)
from projectflow.core.heures.project_report_export import (
    day_text,
    left_out_text,
    line_designation,
    overview_html,
    overview_table,
    period_text,
    table_tsv,
    to_html,
    to_tsv,
    weekday_text,
    write_csv,
    write_overview_csv,
    write_overview_xlsx,
    write_xlsx,
)
from projectflow.core.heures.projects import ProjectDirectory, looks_like_number, suggest
from projectflow.exceptions import ConfigError
from projectflow.platform.paths import documents_dir
from projectflow.ui.dialogs.planning_absence import date_edit_style_sheet
from projectflow.ui.theme import body_font, current_theme
from projectflow.ui.widgets.flow_layout import FlowLayout
from projectflow.ui.widgets.industry import button, field, hbox, label, rule
from projectflow.ui.widgets.list_columns import ListColumn, ListColumns

TITLE: Final = "Heures par projet"
FREE_SELECTION: Final = "Sélection libre"
NUMBER_HINT: Final = "n° ou nom du chantier, puis Entrée"
START_HINT: Final = (
    "Tapez un n° de projet, ou plusieurs pour les regrouper : le total de chacun s'affiche ici."
)
COL_NAME: Final = 0
COL_DESIGNATION: Final = 1
COL_HOURS: Final = 2
DETAIL_COLUMNS: Final = (
    ListColumn(REPORT_NAME, "Personne · n° · jour", 300),
    ListColumn(REPORT_DESIGNATION, "Désignation"),
    ListColumn(REPORT_HOURS, "Heures", 110, largest_first=True, right=True),
)
SUGGESTIONS_WIDTH: Final = 520
PRINT_POINT_SIZE: Final = 10.0
OVERVIEW_PRINT_POINT_SIZE: Final = 8.0
REMOVE_MARK: Final = chr(0xD7)
"""The multiplication sign, the cross of a chip."""
VIEW_DETAIL: Final = "detail"
VIEW_OVERVIEW: Final = "overview"
OVERVIEW_LEAD: Final = 3
"""Columns of the overview before the people: number, designation, client."""
OVERVIEW_NUMBER_WIDTH: Final = 120
OVERVIEW_CLIENT_WIDTH: Final = 170
OVERVIEW_HOURS_WIDTH: Final = 84
OVERVIEW_HINT: Final = (
    "Toutes les heures saisies, un n° par ligne et une personne par colonne. Filtrez par un "
    "mot de la désignation ou du client, puis « Détailler ces n° » pour voir les lignes. Un "
    "clic sur une ligne la décoche : elle reste affichée mais ne compte plus dans le total."
)
DETAIL_TOOLTIP: Final = (
    "Reprendre les n° cochés dans « Par n° de projet » : les lignes de chacun, "
    "et un groupe à enregistrer"
)
UNCHECKED_TONE: Final = "neutral-500"
MAX_DETAILED_NUMBERS: Final = 60
"""Beyond this the first view would be a wall of chips: the filter must narrow first."""
_FILE_UNSAFE: Final = re.compile(r'[\\/:*?"<>|]+')


def _qdate(day: date) -> QDate:
    return QDate(day.year, day.month, day.day)


def _pydate(day: QDate) -> date:
    return date(day.year(), day.month(), day.day())


def _cell_text(cell: object, *, blank_zero: bool) -> str:
    """Text of an overview cell: hours without their zeros, anything else as it is."""
    if isinstance(cell, int | float):
        return "" if blank_zero and not cell else format_hours(cell)
    return str(cell)


@dataclass(frozen=True, slots=True)
class ExportAction:
    """One way out of the report: its button and what it does with the report."""

    key: str
    caption: str
    run: Callable[[], None]
    tooltip: str = ""


class ProjectReportDialog(QDialog):
    """Ask for project numbers and show, then export, the hours typed on them."""

    def __init__(
        self,
        sheets: Sequence[PersonSheet],
        projects: ProjectDirectory,
        *,
        groups: ProjectGroups | None = None,
        save_groups: Callable[[ProjectGroups], None] | None = None,
        today: date | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self.resize(1180, 760)
        self._sheets = tuple(sheets)
        self._projects = projects
        self._groups = groups if groups is not None else ProjectGroups()
        self._save_groups = save_groups
        self._today = today or date.today()
        self._numbers: list[str] = []
        self._choices: dict[str, str] = {}
        self._report = ProjectReport(ProjectSelection())
        self._view = VIEW_DETAIL
        self._all_projects = ProjectOverview()
        self._overview_shown = ProjectOverview()
        self._overview = ProjectOverview()
        self._unchecked: set[str] = set()
        self._overview_total_item: QTreeWidgetItem | None = None

        self.group_combo = QComboBox()
        self.group_combo.setMinimumWidth(240)
        self.group_combo.activated.connect(self._on_group_chosen)
        self.save_group_button = button("Enregistrer le groupe…", "ghost")
        self.save_group_button.setToolTip(
            "Garder ces numéros sous un nom, pour les retrouver plus tard sur ce poste"
        )
        self.save_group_button.clicked.connect(self._ask_group_name)
        self.delete_group_button = button("Supprimer le groupe", "ghost")
        self.delete_group_button.clicked.connect(self.delete_group)

        self.number_edit = QLineEdit()
        self.number_edit.setPlaceholderText(NUMBER_HINT)
        self.number_edit.setMinimumWidth(280)
        self._completer = QCompleter(QStringListModel(self.number_edit), self.number_edit)
        # The list is ours (``suggest`` ranks it): the completer only shows it.
        self._completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self._completer.setMaxVisibleItems(10)
        self._completer.setWidget(self.number_edit)
        self._completer.activated.connect(self._take_choice)
        popup = self._completer.popup()
        if popup is not None:
            popup.setFont(body_font(14))
            popup.setMinimumWidth(SUGGESTIONS_WIDTH)
        self.number_edit.textEdited.connect(self._offer)
        self.number_edit.returnPressed.connect(self._on_return)
        self.add_button = button("Ajouter")
        self.add_button.clicked.connect(self.add_typed)
        self.chips = QWidget()
        # Wraps: a site can carry twenty numbers, they must not run out of the window.
        self._chips_row = FlowLayout(self.chips)

        self.subprojects_box = QCheckBox("Avec les sous-projets")
        self.subprojects_box.setToolTip("5293 compte aussi 5293-2, 5293-3…")
        self.subprojects_box.setChecked(True)
        self.subprojects_box.toggled.connect(self._refresh)
        self.period_box = QCheckBox("Limiter à une période")
        self.period_box.toggled.connect(self._on_period_toggled)
        self.start_edit = self._date_edit(date(self._today.year, 1, 1))
        self.end_edit = self._date_edit(self._today)
        self.start_edit.dateChanged.connect(self._refresh)
        self.end_edit.dateChanged.connect(self._refresh)

        self.total_label = label("", "num-lg")
        self.summary_label = label("", "small", wrap=True)
        self.hint_label = label(START_HINT, "small", wrap=True)
        self.warning_label = label("", tone="error", wrap=True)
        self.warning_label.setVisible(False)
        self.tree = QTreeWidget()
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self.tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.detail_columns = ListColumns(self.tree)
        self.detail_columns.lay_out(DETAIL_COLUMNS)
        self.detail_columns.sort_changed.connect(self._refresh)
        self.expand_button = button("Tout déplier", "ghost")
        self.expand_button.clicked.connect(self.tree.expandAll)
        self.collapse_button = button("Replier", "ghost")
        self.collapse_button.clicked.connect(lambda: self.tree.expandToDepth(0))

        self.status_label = label("", "accent-text", wrap=True)
        self.export_buttons: dict[str, QPushButton] = {}
        exports = QHBoxLayout()
        exports.setSpacing(8)
        for action in self._exports():
            control = button(action.caption)
            control.setToolTip(action.tooltip)
            control.clicked.connect(action.run)
            self.export_buttons[action.key] = control
            exports.addWidget(control)
        exports.addStretch(1)
        self.close_button = button("Fermer", "ghost")
        self.close_button.clicked.connect(self.accept)
        exports.addWidget(self.close_button)

        self.detail_view_button = button("Par n° de projet", "chip")
        self.overview_button = button("Vue globale", "chip")
        self.overview_button.setToolTip("Tous les n° et tout le monde, avec des filtres par texte")
        self.view_group = QButtonGroup(self)
        self.view_group.setExclusive(True)
        for index, control in enumerate((self.detail_view_button, self.overview_button)):
            control.setCheckable(True)
            self.view_group.addButton(control, index)
        self.detail_view_button.setChecked(True)
        self.view_group.idClicked.connect(
            lambda index: self.show_view(VIEW_OVERVIEW if index else VIEW_DETAIL)
        )

        self.designation_filter = QLineEdit()
        self.designation_filter.setPlaceholderText("mot de la désignation : T2, portail…")
        self.designation_filter.setClearButtonEnabled(True)
        self.designation_filter.textChanged.connect(self._refresh_overview)
        self.client_filter = QLineEdit()
        self.client_filter.setPlaceholderText("nom du client")
        self.client_filter.setClearButtonEnabled(True)
        self.client_filter.textChanged.connect(self._refresh_overview)
        self.overview_total_label = label("", "num-lg")
        self.overview_summary_label = label("", "small", wrap=True)
        self.detail_button = button("Détailler ces n°")
        self.detail_button.setToolTip(DETAIL_TOOLTIP)
        self.detail_button.clicked.connect(self.detail_shown_numbers)
        self.check_all_button = button("Tout cocher", "ghost")
        self.check_all_button.setToolTip("Compter toutes les lignes affichées")
        self.check_all_button.clicked.connect(self.check_all)
        self.uncheck_all_button = button("Tout décocher", "ghost")
        self.uncheck_all_button.setToolTip(
            "Ne compter aucune des lignes affichées, pour cocher ensuite celles qu'on veut"
        )
        self.uncheck_all_button.clicked.connect(self.uncheck_all)
        self.overview_tree = QTreeWidget()
        self.overview_tree.setRootIsDecorated(False)
        self.overview_tree.setUniformRowHeights(True)
        self.overview_tree.setSelectionMode(QTreeWidget.SelectionMode.NoSelection)
        self.overview_tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.overview_tree.itemClicked.connect(self._on_overview_row_clicked)
        self.overview_columns = ListColumns(self.overview_tree)
        self.overview_columns.sort_changed.connect(self._refresh_overview)

        groups_row = hbox(self.group_combo, self.save_group_button, self.delete_group_button, 1)
        numbers_row = hbox(self.number_edit, self.add_button, self.subprojects_box, 1, spacing=8)
        result_row = hbox(self.total_label, self.summary_label, spacing=16)
        result_row.setStretchFactor(self.summary_label, 1)
        result_row.addWidget(self.expand_button)
        result_row.addWidget(self.collapse_button)
        detail_page = QWidget()
        detail = QVBoxLayout(detail_page)
        detail.setContentsMargins(0, 0, 0, 0)
        detail.setSpacing(12)
        detail.addWidget(field("Groupe", groups_row))
        detail.addWidget(field("N° de projet", numbers_row))
        detail.addWidget(self.chips)
        detail.addWidget(rule())
        detail.addLayout(result_row)
        # Takes the room of the list while nothing is asked: the boxes above stay put.
        detail.addWidget(self.hint_label, 1, Qt.AlignmentFlag.AlignTop)
        detail.addWidget(self.warning_label)
        detail.addWidget(self.tree, 1)

        filters_row = QHBoxLayout()
        filters_row.setSpacing(14)
        filters_row.addWidget(field("Désignation", self.designation_filter), 2)
        filters_row.addWidget(field("Client", self.client_filter), 1)
        overview_row = hbox(self.overview_total_label, self.overview_summary_label, spacing=16)
        overview_row.setStretchFactor(self.overview_summary_label, 1)
        overview_row.addWidget(self.check_all_button)
        overview_row.addWidget(self.uncheck_all_button)
        overview_row.addWidget(self.detail_button)
        overview_page = QWidget()
        overview = QVBoxLayout(overview_page)
        overview.setContentsMargins(0, 0, 0, 0)
        overview.setSpacing(12)
        overview.addLayout(filters_row)
        overview.addWidget(label(OVERVIEW_HINT, "small", wrap=True))
        overview.addWidget(rule())
        overview.addLayout(overview_row)
        overview.addWidget(self.overview_tree, 1)

        self.pages = QStackedWidget()
        self.pages.addWidget(detail_page)
        self.pages.addWidget(overview_page)
        views_row = hbox(self.detail_view_button, self.overview_button, 1, spacing=6)
        views_row.addWidget(self.period_box)
        views_row.addWidget(self.start_edit)
        views_row.addWidget(self.end_edit)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)
        layout.addLayout(views_row)
        layout.addWidget(rule())
        layout.addWidget(self.pages, 1)
        layout.addWidget(self.status_label)
        layout.addLayout(exports)
        for control in self.findChildren(QPushButton):
            # Entrée belongs to the number box: no button takes it.
            control.setAutoDefault(False)
            control.setDefault(False)
        self._fill_groups()
        self._on_period_toggled(self.period_box.isChecked())
        self.number_edit.setFocus()

    def _exports(self) -> list[ExportAction]:
        """Ways out, in the order of their buttons. A transfer to another system goes here."""
        return [
            ExportAction("copy", "Copier", self.copy, "Copier le tableau, à coller dans Excel"),
            ExportAction("xlsx", "Excel…", self._ask_xlsx, "Enregistrer un classeur Excel"),
            ExportAction(
                "csv", "CSV…", self._ask_csv, "Enregistrer un fichier CSV, pour un import"
            ),
            ExportAction("pdf", "PDF…", self._ask_pdf, "Enregistrer la page en PDF"),
            ExportAction("print", "Imprimer…", self.print_report, "Imprimer la page"),
        ]

    def _date_edit(self, day: date) -> QDateEdit:
        edit = QDateEdit(_qdate(day))
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("dd.MM.yyyy")
        edit.setStyleSheet(date_edit_style_sheet())
        return edit

    # -- numbers --------------------------------------------------------------

    def numbers(self) -> tuple[str, ...]:
        return tuple(self._numbers)

    def set_numbers(self, numbers: Sequence[str]) -> None:
        self._numbers = list(parse_numbers(" ".join(numbers)))
        self._rebuild_chips()
        self._refresh()

    def add_numbers(self, text: str) -> None:
        """Add the numbers written in ``text`` to those already asked for."""
        known = {number_key(number) for number in self._numbers}
        for number in parse_numbers(text):
            if number_key(number) not in known:
                known.add(number_key(number))
                self._numbers.append(number)
        self._group_edited()
        self._rebuild_chips()
        self._refresh()

    def remove_number(self, number: str) -> None:
        key = number_key(number)
        self._numbers = [item for item in self._numbers if number_key(item) != key]
        self._group_edited()
        self._rebuild_chips()
        self._refresh()

    def _rebuild_chips(self) -> None:
        self._chips_row.clear()
        for number in self._numbers:
            chip = button(f"{number}  {REMOVE_MARK}", "chip")
            chip.setAutoDefault(False)
            designation = self._projects.designation(number)
            chip.setToolTip(f"{designation} · cliquer pour retirer" if designation else "Retirer")
            chip.setAccessibleName(f"Retirer {number}")
            chip.clicked.connect(lambda _checked=False, wanted=number: self.remove_number(wanted))
            self._chips_row.addWidget(chip)
        self.chips.setVisible(bool(self._numbers))

    def _offer(self, typed: str) -> None:
        """Fill the list under the number box: projects only, no absence code."""
        rows = [row for row in suggest(typed, self._projects) if looks_like_number(row.value)]
        self._choices = {row.text: row.value for row in rows}
        model = self._completer.model()
        popup = self._completer.popup()
        if not isinstance(model, QStringListModel) or popup is None:
            return
        model.setStringList([row.text for row in rows])
        if not rows or not typed.strip():
            popup.hide()
            return
        self._completer.complete()

    def _take_choice(self, chosen: str) -> None:
        number = self._choices.get(chosen)
        if number:
            self.add_numbers(number)
        # The completer writes its line into the box after this: clear it once it has.
        QTimer.singleShot(0, self.number_edit, self.number_edit.clear)

    def _on_return(self) -> None:
        popup = self._completer.popup()
        if popup is not None and popup.isVisible() and popup.currentIndex().isValid():
            return  # The line picked in the list follows (``_take_choice``).
        self.add_typed()

    def add_typed(self) -> None:
        """Take what is in the number box: numbers as typed, else the best site found."""
        typed = self.number_edit.text().strip()
        if not typed:
            return
        numbers = parse_numbers(typed)
        if numbers and all(looks_like_number(number) for number in numbers):
            self.add_numbers(typed)
        else:
            found = [row for row in suggest(typed, self._projects) if looks_like_number(row.value)]
            if not found:
                self.status_label.setText(f"Aucun chantier trouvé pour « {typed} ».")
                return
            self.add_numbers(found[0].value)
        self.number_edit.clear()
        popup = self._completer.popup()
        if popup is not None:
            popup.hide()

    # -- groups ---------------------------------------------------------------

    def _fill_groups(self, current: str = "") -> None:
        with QSignalBlocker(self.group_combo):
            self.group_combo.clear()
            self.group_combo.addItem(FREE_SELECTION, None)
            for group in self._groups.groups:
                self.group_combo.addItem(group.name, group.name)
            index = self.group_combo.findData(current) if current else 0
            self.group_combo.setCurrentIndex(max(index, 0))
        self._refresh_group_buttons()

    def current_group(self) -> ProjectGroup | None:
        name = self.group_combo.currentData()
        return self._groups.find(name) if isinstance(name, str) else None

    def choose_group(self, name: str) -> None:
        """Show the numbers of the saved group ``name``."""
        index = self.group_combo.findData(name)
        if index >= 0:
            self.group_combo.setCurrentIndex(index)
            self._on_group_chosen(index)

    def _on_group_chosen(self, index: int) -> None:
        del index
        group = self.current_group()
        if group is not None:
            with QSignalBlocker(self.subprojects_box):
                self.subprojects_box.setChecked(group.with_subprojects)
            self._numbers = list(group.numbers)
            self._rebuild_chips()
            self._refresh()
        self._refresh_group_buttons()

    def _group_edited(self) -> None:
        """Back to a free selection once the numbers no longer are the group's."""
        group = self.current_group()
        if group is not None and not group.same_numbers(tuple(self._numbers)):
            self.group_combo.setCurrentIndex(0)

    def _refresh_group_buttons(self) -> None:
        self.save_group_button.setEnabled(bool(self._numbers))
        self.delete_group_button.setEnabled(self.current_group() is not None)

    def _ask_group_name(self) -> None:
        group = self.current_group()
        name, accepted = QInputDialog.getText(
            self,
            "Enregistrer le groupe",
            "Nom du groupe (un nom déjà pris est remplacé) :",
            QLineEdit.EchoMode.Normal,
            group.name if group is not None else "",
        )
        if accepted:
            self.save_group(name)

    def save_group(self, name: str) -> bool:
        """Keep the numbers shown under ``name``; a group of that name is replaced."""
        if not self._numbers:
            return False
        try:
            group = ProjectGroup(
                name=name,
                numbers=list(self._numbers),
                with_subprojects=self.subprojects_box.isChecked(),
            )
        except ValueError:
            self.status_label.setText("Donnez un nom au groupe pour l'enregistrer.")
            return False
        self._groups.upsert(group)
        if not self._store_groups():
            return False
        self._fill_groups(group.name)
        self.status_label.setText(f"Groupe « {group.name} » enregistré sur ce poste.")
        return True

    def delete_group(self) -> None:
        group = self.current_group()
        if group is None or not self._groups.remove(group.name):
            return
        if self._store_groups():
            self.status_label.setText(f"Groupe « {group.name} » supprimé.")
        self._fill_groups()

    def _store_groups(self) -> bool:
        try:
            if self._save_groups is not None:
                self._save_groups(self._groups)
            else:
                self._groups.save()
        except ConfigError as error:
            self.status_label.setText(str(error))
            return False
        return True

    # -- result ---------------------------------------------------------------

    def _on_period_toggled(self, limited: bool) -> None:  # noqa: FBT001 - Qt slot
        self.start_edit.setEnabled(limited)
        self.end_edit.setEnabled(limited)
        self._refresh()

    def period(self) -> tuple[date | None, date | None]:
        """First and last day counted; ``(None, None)`` for the whole timesheet."""
        if not self.period_box.isChecked():
            return None, None
        return _pydate(self.start_edit.date()), _pydate(self.end_edit.date())

    def selection(self) -> ProjectSelection:
        start, end = self.period()
        return ProjectSelection(
            numbers=tuple(self._numbers),
            with_subprojects=self.subprojects_box.isChecked(),
            start=start,
            end=end,
        )

    def report(self) -> ProjectReport:
        return self._report

    def _refresh(self) -> None:
        asked_column = self.detail_columns.sort_key
        self._report = build_report(self._sheets, self.selection(), self._projects).ordered(
            asked_column if isinstance(asked_column, str) else None,
            descending=self.detail_columns.descending,
        )
        report = self._report
        self._fill_tree(report)
        asked = not report.selection.is_empty
        has_lines = bool(report.people)
        self.total_label.setText(f"{format_hours(report.total)} h" if asked else "")
        self.summary_label.setText(self._summary(report) if asked else "")
        self.hint_label.setVisible(not asked)
        self.tree.setVisible(asked)
        self.expand_button.setVisible(has_lines)
        self.collapse_button.setVisible(has_lines)
        count = len(report.unsplit)
        self.warning_label.setVisible(count > 0)
        if count:
            lines = "1 ligne porte" if count == 1 else f"{count} lignes portent"
            self.warning_label.setText(
                f"{lines} plusieurs numéros dans la même case : ses heures ne peuvent pas être "
                "réparties et ne sont pas comptées. Voir « À répartir » en bas de la liste."
            )
        self.status_label.setText("")
        self._refresh_group_buttons()
        start, end = self.period()
        self._all_projects = build_overview(self._sheets, self._projects, start=start, end=end)
        self._refresh_overview()

    # -- views ----------------------------------------------------------------

    def view(self) -> str:
        return self._view

    def show_view(self, view: str) -> None:
        """Show « Par n° de projet » (``VIEW_DETAIL``) or « Vue globale » (``VIEW_OVERVIEW``)."""
        self._view = VIEW_OVERVIEW if view == VIEW_OVERVIEW else VIEW_DETAIL
        overview = self._view == VIEW_OVERVIEW
        self.pages.setCurrentIndex(1 if overview else 0)
        (self.overview_button if overview else self.detail_view_button).setChecked(True)
        self.status_label.setText("")
        self._refresh_exports()
        (self.designation_filter if overview else self.number_edit).setFocus()

    def _refresh_exports(self) -> None:
        shown = self._overview.rows if self._view == VIEW_OVERVIEW else self._report.people
        for control in self.export_buttons.values():
            control.setEnabled(bool(shown))

    # -- overview -------------------------------------------------------------

    def overview_filter(self) -> OverviewFilter:
        return OverviewFilter(
            designation=self.designation_filter.text(), client=self.client_filter.text()
        )

    def overview(self) -> ProjectOverview:
        """Return the overview as counted: filters applied, unchecked rows left out."""
        return self._overview

    def _refresh_overview(self) -> None:
        asked_column = self.overview_columns.sort_key
        self._overview_shown = self._all_projects.filtered(self.overview_filter()).ordered(
            asked_column if isinstance(asked_column, OverviewColumn) else None,
            descending=self.overview_columns.descending,
        )
        self._fill_overview(self._overview_shown)
        self._count_overview()

    def _left_out(self) -> set[str]:
        """Rows shown and unchecked: a row a filter hides is not counted anyway."""
        return {row.number for row in self._overview_shown.rows} & self._unchecked

    def _count_overview(self) -> None:
        """Count the checked rows again: total row, figures above the list, ways out."""
        shown = self._overview_shown
        left_out = self._left_out()
        self._overview = shown.without(left_out)
        overview = self._overview
        if self._overview_total_item is not None:
            totals = [*(overview.hours_of(sheet) for sheet, _name in shown.people), overview.total]
            for column, value in enumerate(totals, start=OVERVIEW_LEAD):
                self._overview_total_item.setText(column, format_hours(value))
        self.overview_total_label.setText(f"{format_hours(overview.total)} h")
        count = len(shown.rows)
        if not self._all_projects.rows:
            summary = "Aucune heure saisie sur cette période."
        elif not count:
            summary = "Aucun n° ne correspond à ce filtre."
        else:
            people = len(overview.people)
            parts = [
                f"{count} n°"
                if self.overview_filter().is_empty
                else f"{count} n° sur {len(self._all_projects.rows)}"
            ]
            if left_out:
                parts.append(left_out_text(len(left_out)))
            parts.append(f"{people} personne" + ("s" if people > 1 else ""))
            summary = " · ".join(parts)
        self.overview_summary_label.setText(summary)
        self.check_all_button.setEnabled(bool(left_out))
        self.uncheck_all_button.setEnabled(len(left_out) < count)
        numbers = len(overview.numbers)
        self.detail_button.setEnabled(0 < numbers <= MAX_DETAILED_NUMBERS)
        self.detail_button.setToolTip(
            DETAIL_TOOLTIP
            if numbers <= MAX_DETAILED_NUMBERS
            else f"Filtrez d'abord : {numbers} n° cochés, {MAX_DETAILED_NUMBERS} au plus."
        )
        self._refresh_exports()

    def _fill_overview(self, overview: ProjectOverview) -> None:
        tree = self.overview_tree
        tree.clear()
        self._overview_total_item = None
        table = overview_table(overview)
        headers = [str(cell) for cell in table[0]]
        widths = (OVERVIEW_NUMBER_WIDTH, 0, OVERVIEW_CLIENT_WIDTH)
        self.overview_columns.lay_out(
            [
                ListColumn(
                    column,
                    title,
                    OVERVIEW_HOURS_WIDTH if column.is_hours else widths[index],
                    largest_first=column.is_hours,
                    right=column.is_hours,
                )
                for index, (column, title) in enumerate(zip(overview.columns, headers, strict=True))
            ]
        )
        if not overview.rows:
            return
        last = len(headers) - 1
        right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        bold = QFont(tree.font())
        bold.setBold(True)
        for row, cells in zip(overview.rows, table[1:-1], strict=True):
            texts = [_cell_text(cell, blank_zero=True) for cell in cells]
            item = QTreeWidgetItem(tree, texts)
            # The whole row answers a click, not only its box: see ``_on_overview_row_clicked``.
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            item.setData(0, Qt.ItemDataRole.UserRole, row.number)
            for column in range(OVERVIEW_LEAD, len(headers)):
                item.setTextAlignment(column, right)
            item.setToolTip(1, texts[1])
            for column in (0, last):
                item.setFont(column, bold)
            self._show_checked(item, checked=row.number not in self._unchecked)
        total = QTreeWidgetItem(tree, [_cell_text(cell, blank_zero=False) for cell in table[-1]])
        for column in range(len(headers)):
            total.setFont(column, bold)
            if column >= OVERVIEW_LEAD:
                total.setTextAlignment(column, right)
        self._overview_total_item = total

    def _show_checked(self, item: QTreeWidgetItem, *, checked: bool) -> None:
        item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        tone = None if checked else QBrush(current_theme().color(UNCHECKED_TONE))
        for column in range(item.columnCount()):
            item.setData(column, Qt.ItemDataRole.ForegroundRole, tone)

    def _row_items(self) -> list[tuple[str, QTreeWidgetItem]]:
        """Rows of the list with the number each stands for; the total row has none."""
        tree = self.overview_tree
        found: list[tuple[str, QTreeWidgetItem]] = []
        for index in range(tree.topLevelItemCount()):
            item = tree.topLevelItem(index)
            number = item.data(0, Qt.ItemDataRole.UserRole) if item is not None else None
            if item is not None and isinstance(number, str):
                found.append((number, item))
        return found

    def _on_overview_row_clicked(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        number = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(number, str):
            self.set_row_checked(number, checked=number in self._unchecked)

    def unchecked_rows(self) -> frozenset[str]:
        """Rows of the overview the reader left out of the total."""
        return frozenset(self._unchecked)

    def set_row_checked(self, number: str, *, checked: bool) -> None:
        """Count the row of ``number`` in the totals of the overview, or leave it out."""
        if checked:
            self._unchecked.discard(number)
        else:
            self._unchecked.add(number)
        # In place: filling the list again would send a long list back to its top.
        for shown, item in self._row_items():
            if shown == number:
                self._show_checked(item, checked=checked)
        self._count_overview()

    def check_all(self) -> None:
        """Count every row shown again."""
        self._unchecked -= {row.number for row in self._overview_shown.rows}
        for _number, item in self._row_items():
            self._show_checked(item, checked=True)
        self._count_overview()

    def uncheck_all(self) -> None:
        """Leave every row shown out, to pick afterwards the few that count."""
        self._unchecked |= {row.number for row in self._overview_shown.rows}
        for _number, item in self._row_items():
            self._show_checked(item, checked=False)
        self._count_overview()

    def detail_shown_numbers(self) -> None:
        """Take the checked numbers of the overview as the selection of the first view."""
        numbers = self._overview.numbers
        if not numbers or len(numbers) > MAX_DETAILED_NUMBERS:
            return
        with QSignalBlocker(self.subprojects_box):
            # Each number shown is taken as written: its sub-projects have their own line.
            self.subprojects_box.setChecked(False)
        self.group_combo.setCurrentIndex(0)
        self.set_numbers(numbers)
        self.show_view(VIEW_DETAIL)

    def _summary(self, report: ProjectReport) -> str:
        if not report.people:
            period = period_text(report)
            return "Aucune heure saisie sur " + (
                f"ces numéros {period}." if period else "ces numéros."
            )
        people = len(report.people)
        parts = [f"{people} personne" + ("s" if people > 1 else "")]
        parts.extend(
            f"{number} : {format_hours(report.hours_on(number))} h" for number in report.numbers
        )
        period = period_text(report)
        if period:
            parts.append(period)
        return " · ".join(parts)

    def _row(
        self,
        parent: QTreeWidget | QTreeWidgetItem,
        name: str,
        text: str,
        hours: float,
        *,
        bold: bool,
    ) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [name, text, format_hours(hours)])
        item.setTextAlignment(
            COL_HOURS, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        if bold:
            font = QFont(self.tree.font())
            font.setBold(True)
            for column in (COL_NAME, COL_HOURS):
                item.setFont(column, font)
        return item

    def _fill_tree(self, report: ProjectReport) -> None:
        self.tree.clear()
        for person in report.people:
            top = self._row(self.tree, person.person, "", person.hours, bold=True)
            for number in person.numbers:
                node = self._row(top, number.number, number.designation, number.hours, bold=False)
                for line in number.lines:
                    self._row(
                        node, weekday_text(line.day), line_designation(line), line.hours, bold=False
                    )
        if report.people:
            self._row(self.tree, "Total", "", report.total, bold=True)
        if report.unsplit:
            apart = self._row(
                self.tree,
                "À répartir (non compté)",
                "",
                sum(line.hours for line in report.unsplit),
                bold=True,
            )
            for line in report.unsplit:
                self._row(
                    apart,
                    f"{line.person} · {day_text(line.day)}",
                    f"{line.number} · {line_designation(line)}".rstrip(" ·"),
                    line.hours,
                    bold=False,
                )
        self.tree.expandToDepth(0)

    # -- ways out -------------------------------------------------------------

    def _decimal(self) -> str:
        return QLocale.system().decimalPoint() or "."

    def _printed(self) -> str:
        return f"Édité le {day_text(self._today)}"

    def default_file_name(self) -> str:
        """``Heures Chantier Dupont 2026-12-09`` or ``Heures 5293+5301 2026-12-09``."""
        if self._view == VIEW_OVERVIEW:
            wanted = self.overview_filter()
            words = " ".join(part.strip() for part in (wanted.designation, wanted.client))
            subject = f"vue globale {words}".strip()
        else:
            group = self.current_group()
            subject = group.name if group is not None else "+".join(self._numbers)
        subject = " ".join(_FILE_UNSAFE.sub(" ", subject).split()) or "projet"
        return f"Heures {subject} {self._today:%Y-%m-%d}"

    def _ask_path(self, suffix: str, kinds: str) -> Path | None:
        start = documents_dir() / f"{self.default_file_name()}.{suffix}"
        chosen, _kind = QFileDialog.getSaveFileName(self, TITLE, str(start), kinds)
        if not chosen:
            return None
        path = Path(chosen)
        return path if path.suffix else path.with_suffix(f".{suffix}")

    def _saved(self, path: Path, write: Callable[[Path], None]) -> bool:
        try:
            write(path)
        except OSError as error:
            self.status_label.setText(
                f"Fichier non enregistré ({error.strerror or error}). S'il est ouvert dans "
                "Excel, fermez-le puis recommencez."
            )
            return False
        self.status_label.setText(f"Enregistré : {path}")
        return True

    def copy(self) -> None:
        if self._view == VIEW_OVERVIEW:
            text = table_tsv(overview_table(self._overview), self._decimal())
        else:
            text = to_tsv(self._report, self._decimal())
        QGuiApplication.clipboard().setText(text)
        self.status_label.setText("Copié : collez dans Excel ou dans un message.")

    def export_xlsx(self, path: Path) -> bool:
        if self._view == VIEW_OVERVIEW:
            return self._saved(
                path,
                lambda p: write_overview_xlsx(
                    self._overview,
                    p,
                    wanted=self.overview_filter(),
                    printed=self._printed(),
                    left_out=len(self._left_out()),
                ),
            )
        return self._saved(path, lambda p: write_xlsx(self._report, p, printed=self._printed()))

    def export_csv(self, path: Path) -> bool:
        if self._view == VIEW_OVERVIEW:
            return self._saved(
                path, lambda p: write_overview_csv(self._overview, p, self._decimal())
            )
        return self._saved(path, lambda p: write_csv(self._report, p, self._decimal()))

    def _orientation(self) -> QPageLayout.Orientation:
        """Upright for the lines of a site; on its side for the overview's many columns."""
        if self._view == VIEW_OVERVIEW:
            return QPageLayout.Orientation.Landscape
        return QPageLayout.Orientation.Portrait

    def _document(self) -> QTextDocument:
        document = QTextDocument(self)
        overview = self._view == VIEW_OVERVIEW
        # In points, not in pixels: a printer has many more dots than a screen.
        font = QFont(body_font(13))
        font.setPointSizeF(OVERVIEW_PRINT_POINT_SIZE if overview else PRINT_POINT_SIZE)
        document.setDefaultFont(font)
        if overview:
            page = overview_html(
                self._overview,
                wanted=self.overview_filter(),
                printed=self._printed(),
                decimal=self._decimal(),
                left_out=len(self._left_out()),
            )
        else:
            page = to_html(self._report, printed=self._printed(), decimal=self._decimal())
        document.setHtml(page)
        return document

    def export_pdf(self, path: Path) -> bool:
        def write(target: Path) -> None:
            with target.open("ab"):
                pass  # Refused here when the PDF is open in a reader: Qt would stay silent.
            writer = QPdfWriter(str(target))
            writer.setPageLayout(
                QPageLayout(
                    QPageSize(QPageSize.PageSizeId.A4),
                    self._orientation(),
                    # The document adds its own 2 cm around the text when it is printed.
                    QMarginsF(0, 0, 0, 0),
                    QPageLayout.Unit.Millimeter,
                )
            )
            writer.setTitle(TITLE)
            self._document().print_(writer)

        return self._saved(path, write)

    def print_report(self) -> None:
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(self._orientation())
        dialog = QPrintDialog(printer, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._document().print_(printer)
        self.status_label.setText("Envoyé à l'imprimante.")

    def _ask_xlsx(self) -> None:
        path = self._ask_path("xlsx", "Classeur Excel (*.xlsx)")
        if path is not None:
            self.export_xlsx(path)

    def _ask_csv(self) -> None:
        path = self._ask_path("csv", "CSV (*.csv)")
        if path is not None:
            self.export_csv(path)

    def _ask_pdf(self) -> None:
        path = self._ask_path("pdf", "PDF (*.pdf)")
        if path is not None:
            self.export_pdf(path)
