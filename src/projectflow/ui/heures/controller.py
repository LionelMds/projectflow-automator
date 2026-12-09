"""Loads and saves the timesheets of the « Heures » tab, apart from the planning.

The workbook is read when the tab is first shown. An edit is saved 1.5 s after the last
keystroke (and at closing), one person at a time: a save refused because the worksheet
changed elsewhere reloads that person and says so. The project list (number → client,
designation) is read from the répertoire of the last three years, read only.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Any, Final

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from projectflow.core.background_io import run_file_io
from projectflow.core.heures.legacy_import import ImportedSheet, import_workbook
from projectflow.core.heures.models import PersonSheet, format_hours
from projectflow.core.heures.project_groups import ProjectGroups
from projectflow.core.heures.projects import ProjectChoice, ProjectDirectory
from projectflow.core.heures.workbook import (
    TimesheetConflictError,
    TimesheetError,
    TimesheetWorkbook,
    check_sheet_name,
    create_blank_workbook,
)
from projectflow.core.repertoire_service import RepertoireSnapshot
from projectflow.exceptions import ConfigError, ProjectFlowError
from projectflow.logging import get_logger
from projectflow.ui.heures.heures_tab import HeuresTab
from projectflow.ui.heures.project_report_dialog import ProjectReportDialog
from projectflow.ui.modal import ask_outside_task
from projectflow.ui.planning_controller import number_key, project_from_row

SAVE_DELAY_MS: Final = 1500
PROJECT_YEARS: Final = 3
SEVERAL_ACCOUNTS: Final = "Plusieurs comptes OneDrive"


def setup_message(error: str) -> str:
    """Return the reason shown in the workbook box, in the words of the timesheets."""
    if error.startswith("Aucune fiche d'heures"):
        return ""
    if SEVERAL_ACCOUNTS in error or "identifier de maniere unique" in error:
        return (
            "Ce classeur est dans OneDrive, mais plusieurs comptes OneDrive sont "
            "synchronisés sur ce poste : ProjectFlow ne sait pas lequel utiliser. Dans "
            "OneDrive, faites Partager > Copier le lien sur le classeur, puis « Coller un "
            "lien OneDrive… »."
        )
    return error.replace("Parametres > Repertoire chantier", "« Coller un lien OneDrive… »")


LOGGER = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class HeuresHooks:
    open_workbook: Callable[[], TimesheetWorkbook]
    """The configured workbook; raises ``ConfigError`` when none is set."""
    read_repertoire: Callable[[int], Awaitable[RepertoireSnapshot]]
    schedule: Callable[[Coroutine[Any, Any, None]], None]
    open_workbook_file: Callable[[], None]
    """Open the workbook in Excel (or the browser)."""
    set_workbook_path: Callable[[str], None] | None = None
    """Make a path or a OneDrive link the timesheet workbook (saved in the settings)."""
    last_person: Callable[[], str] | None = None
    """Worksheet name of the timesheet shown last on this poste."""
    remember_person: Callable[[str], None] | None = None


class PersonDialog(QDialog):
    """New person: short name (the worksheet), full name, carried-over balance, vacations."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Nouvelle fiche d'heures")
        self.short_name = QLineEdit()
        self.short_name.setPlaceholderText("Prénom (nom de l'onglet)")
        self.full_name = QLineEdit()
        self.report = QDoubleSpinBox()
        self.report.setRange(-999, 999)
        self.report.setDecimals(2)
        self.report.setSingleStep(0.25)
        self.vacation = QDoubleSpinBox()
        self.vacation.setRange(0, 60)
        self.vacation.setDecimals(1)
        self.vacation.setValue(22)
        form = QFormLayout()
        form.addRow("Prénom", self.short_name)
        form.addRow("Nom complet", self.full_name)
        form.addRow("Report heures sup.", self.report)
        form.addRow("Vacances (jours / an)", self.vacation)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def sheet(self) -> PersonSheet:
        return PersonSheet(
            sheet_name=check_sheet_name(self.short_name.text()),
            full_name=self.full_name.text().strip(),
            hs_report=self.report.value(),
            vacation_days=self.vacation.value(),
        )


def import_summary(imported: list[ImportedSheet]) -> str:
    lines = []
    for item in imported:
        sheet = item.sheet
        hours = sum(entry.hours for entry in sheet.entries)
        line = (
            f"• {sheet.sheet_name} ({sheet.title}) : {len(sheet.entries)} lignes, "
            f"{format_hours(hours)} h, {len(item.fixes)} correction(s), "
            f"{item.issues} point(s) à vérifier"
        )
        if item.skipped:
            line += f", {len(item.skipped)} semaine(s) ignorée(s)"
        lines.append(line)
    return "\n".join(lines)


class HeuresController(QObject):
    def __init__(
        self,
        tab: HeuresTab,
        *,
        hooks: HeuresHooks,
        today: Callable[[], date] = date.today,
        groups_path: Path | None = None,
    ) -> None:
        super().__init__(tab)
        self._tab = tab
        self._hooks = hooks
        self._today = today
        self._groups_path = groups_path
        self.report_dialog: ProjectReportDialog | None = None
        self._workbook: TimesheetWorkbook | None = None
        self._pending: dict[str, PersonSheet] = {}
        self._saving = asyncio.Lock()
        self._started = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SAVE_DELAY_MS)
        self._timer.timeout.connect(self._flush_later)
        tab.sheet_changed.connect(self._on_sheet_changed)
        tab.add_person_requested.connect(self._add_person)
        tab.import_requested.connect(self._import)
        tab.project_report_requested.connect(self.show_project_report)
        tab.reload_requested.connect(self.reload)
        tab.open_workbook_requested.connect(hooks.open_workbook_file)
        tab.create_workbook_requested.connect(self.create_workbook)
        tab.choose_workbook_requested.connect(self.choose_workbook)
        tab.link_workbook_requested.connect(self.link_workbook)
        if hooks.remember_person is not None:
            tab.person_changed.connect(hooks.remember_person)

    # -- loading --------------------------------------------------------------

    def start(self) -> None:
        """Read the workbook and the projects the first time the tab is shown."""
        if self._started:
            return
        self._started = True
        self.reload()

    def reload(self) -> None:
        self._hooks.schedule(self._load())
        self._hooks.schedule(self._load_projects())

    def _open(self) -> TimesheetWorkbook:
        if self._workbook is None:
            self._workbook = self._hooks.open_workbook()
        return self._workbook

    def forget_workbook(self) -> None:
        """Drop the workbook after its setting changed: the next read opens the new one."""
        self._workbook = None
        if self._started:
            self.reload()

    async def _load(self, select: str | None = None) -> None:
        await self._flush()
        self._tab.set_status("Lecture des fiches d'heures…")
        try:
            workbook = self._open()
        except ConfigError as error:
            self._unusable(error)
            return
        try:
            sheets = await workbook.load()
        except (ConfigError, TimesheetError) as error:
            self._workbook = None
            self._unusable(error)
            return
        except ProjectFlowError as error:
            self._tab.set_sheets([])
            self._tab.set_status(str(error), error=True)
            return
        self._tab.show_setup(visible=False)
        self._tab.set_excel_mode(excel=workbook.legacy)
        current = self._tab.current_sheet()
        remembered = self._hooks.last_person() if self._hooks.last_person is not None else ""
        self._tab.set_sheets(
            sheets, select or (current.sheet_name if current else None) or remembered or None
        )
        self._tab.set_status(
            ""
            if sheets
            else "Le classeur ne contient encore aucune fiche : « + Personne » "
            "en crée une, « Importer une fiche Excel… » reprend l'ancienne fiche."
        )

    async def _load_projects(self) -> None:
        projects: dict[str, ProjectChoice] = {}
        year = self._today().year
        for wanted in range(year, year - PROJECT_YEARS, -1):
            try:
                snapshot = await self._hooks.read_repertoire(wanted)
            except Exception as error:  # noqa: BLE001 - the list is a help, never a blocker
                LOGGER.info("heures.projects_unavailable", year=wanted, error=str(error))
                continue
            for row in snapshot.rows:
                info = project_from_row(row.values, wanted)
                if info is not None:
                    projects.setdefault(
                        info.number, ProjectChoice(info.number, info.client, info.designation)
                    )
        ordered = sorted(projects.values(), key=lambda p: number_key(p.number), reverse=True)
        self._tab.set_projects(ProjectDirectory(ordered))

    # -- saving ---------------------------------------------------------------

    def _on_sheet_changed(self, sheet: PersonSheet) -> None:
        self._pending[sheet.sheet_name] = sheet
        self._tab.set_status("Enregistrement…")
        self._timer.start()

    def _flush_later(self) -> None:
        self._hooks.schedule(self._flush())

    async def _flush(self) -> None:
        async with self._saving:
            while self._pending:
                name, sheet = next(iter(self._pending.items()))
                del self._pending[name]
                await self._save(sheet)

    async def _save(self, sheet: PersonSheet) -> None:
        workbook = self._open()
        try:
            await workbook.save(sheet)
        except TimesheetConflictError as error:
            newer = workbook.loaded(sheet.sheet_name)
            if newer is not None:
                self._tab.replace_sheet(newer)
            self._tab.set_status(str(error), error=True)
            return
        except ProjectFlowError as error:
            self._pending.setdefault(sheet.sheet_name, sheet)
            self._tab.set_status(
                f"Fiche de {sheet.title} non enregistrée : {error} Nouvel essai à la "
                "prochaine modification.",
                error=True,
            )
            return
        if not self._pending:
            self._tab.set_status("Enregistré")

    async def aclose(self) -> None:
        self._timer.stop()
        try:
            await self._flush()
        except ProjectFlowError as error:  # pragma: no cover - logged at exit
            LOGGER.warning("heures.final_save_failed", error=str(error))

    # -- hours per project ----------------------------------------------------

    def show_project_report(self) -> None:
        """Open « Heures par projet » on the timesheets as the tab shows them now."""
        if self.report_dialog is not None:
            self.report_dialog.close()
            self.report_dialog.deleteLater()
        path = self._groups_path
        self.report_dialog = ProjectReportDialog(
            self._tab.sheets(),
            self._tab.projects(),
            groups=ProjectGroups.load(path),
            save_groups=lambda groups: groups.save(path),
            today=self._today(),
            parent=self._tab,
        )
        self.report_dialog.open()

    # -- people and import ----------------------------------------------------

    def _add_person(self) -> None:
        dialog = PersonDialog(self._tab)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            sheet = dialog.sheet()
        except ProjectFlowError as error:
            self._tab.set_status(str(error), error=True)
            return
        self._hooks.schedule(self._create(sheet))

    async def _create(self, sheet: PersonSheet) -> None:
        try:
            await self._open().add_person(sheet)
        except ProjectFlowError as error:
            self._tab.set_status(str(error), error=True)
            return
        await self._load(select=sheet.sheet_name)

    def _unusable(self, error: ProjectFlowError) -> None:
        """No workbook, or one that cannot be used: ask for another, saying why."""
        self._tab.set_sheets([])
        self._tab.set_status("")
        self._tab.show_setup(visible=True, message=setup_message(str(error)))

    # -- choosing the workbook ---------------------------------------------------

    def create_workbook(self) -> bool:
        path, _filter = QFileDialog.getSaveFileName(
            self._tab,
            "Créer le classeur des fiches d'heures",
            "Fiches d'heures.xlsx",
            "Classeurs Excel (*.xlsx)",
        )
        if not path:
            return False
        try:
            create_blank_workbook(Path(path))
        except (OSError, ProjectFlowError) as error:
            self._tab.set_status(f"Classeur non créé : {error}", error=True)
            return False
        return self._use_workbook(Path(path))

    def choose_workbook(self) -> bool:
        path, _filter = QFileDialog.getOpenFileName(
            self._tab, "Choisir le classeur des fiches d'heures", "", "Classeurs Excel (*.xlsx)"
        )
        return bool(path) and self._use_workbook(path)

    def link_workbook(self) -> bool:
        link, accepted = QInputDialog.getText(
            self._tab,
            "Classeur partagé",
            "Lien de partage OneDrive / SharePoint du classeur des fiches d'heures :",
        )
        link = link.strip()
        if not accepted or not link:
            return False
        if not link.casefold().startswith("https://"):
            self._tab.show_setup(visible=True, message="Un lien de partage commence par https://.")
            return False
        return self._use_workbook(link)

    def _use_workbook(self, location: Path | str) -> bool:
        if self._hooks.set_workbook_path is None:
            return False
        path = str(location)
        self._hooks.set_workbook_path(path)
        self._started = True
        self.forget_workbook()
        self._tab.set_status(f"Classeur des fiches d'heures : {path}")
        return True

    def _ensure_workbook(self) -> bool:
        """Return whether a workbook is set, asking for one first when none is."""
        try:
            self._open()
        except ConfigError:
            answer = QMessageBox.question(
                self._tab,
                "Fiche d'heures",
                "Aucun classeur de fiches d'heures n'est choisi : l'import a besoin d'un "
                "classeur où écrire.\n\nCréer un nouveau classeur maintenant ? "
                "(Non : choisir un classeur existant)",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel,
            )
            if answer == QMessageBox.StandardButton.Yes:
                return self.create_workbook()
            if answer == QMessageBox.StandardButton.No:
                return self.choose_workbook()
            return False
        except ProjectFlowError as error:
            self._tab.set_status(str(error), error=True)
            return False
        return True

    def _import(self) -> None:
        if not self._ensure_workbook():
            return
        path, _filter = QFileDialog.getOpenFileName(
            self._tab, "Importer une fiche d'heures Excel", "", "Classeurs Excel (*.xlsx *.xlsm)"
        )
        if path:
            self._hooks.schedule(self._import_file(Path(path)))

    async def _import_file(self, path: Path) -> None:
        self._tab.set_status(f"Lecture de {path.name}…")
        try:
            imported = await run_file_io(import_workbook, path)
        except (OSError, ValueError, KeyError) as error:
            self._tab.set_status(f"Lecture impossible : {error}", error=True)
            return
        if not imported:
            self._tab.set_status(f"Aucune fiche reconnue dans {path.name}.", error=True)
            return
        # A modal dialog inside a task step would stall the other tasks (see ui.modal).
        answer = await ask_outside_task(lambda: self._confirm_import(path, imported))
        if answer != QMessageBox.StandardButton.Yes:
            self._tab.set_status("")
            return
        await self._write_imported(imported)

    def _confirm_import(
        self, path: Path, imported: list[ImportedSheet]
    ) -> QMessageBox.StandardButton:
        return QMessageBox.question(
            self._tab,
            "Importer les fiches d'heures",
            f"{path.name} : {len(imported)} fiche(s) lue(s).\n\n{import_summary(imported)}\n\n"
            "Les fiches déjà remplies dans ProjectFlow ne seront pas touchées. Importer ?",
        )

    async def _write_imported(self, imported: list[ImportedSheet]) -> None:
        workbook = self._open()
        existing = {sheet.sheet_name.casefold(): sheet for sheet in await workbook.load()}
        done, kept = [], []
        for item in imported:
            found = existing.get(item.sheet.sheet_name.casefold())
            try:
                if found is None:
                    await workbook.add_person(item.sheet)
                elif not found.entries:
                    await workbook.save(replace(item.sheet, sheet_name=found.sheet_name))
                else:
                    kept.append(item.sheet.sheet_name)
                    continue
            except ProjectFlowError as error:
                kept.append(f"{item.sheet.sheet_name} ({error})")
                continue
            done.append(item.sheet.sheet_name)
        await self._load()
        message = f"Importé : {', '.join(done) or 'rien'}."
        if kept:
            message += f" Non importé (fiche déjà remplie ou erreur) : {', '.join(kept)}."
        self._tab.set_status(message, error=bool(kept) and not done)
