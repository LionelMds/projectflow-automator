"""Workshop poste (« poste atelier »): planning in consultation and timesheets only."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton

from projectflow.config import AppConfig
from projectflow.core.planning import poste_config as poste_config_module
from projectflow.core.planning.local_store import LocalPlanningStore
from projectflow.core.planning.poste_config import PlanningPosteConfig
from projectflow.core.planning.store import PlanningStore
from projectflow.services import ServiceContainer, uses_microsoft
from projectflow.ui.controller import ProjectFlowController
from projectflow.ui.dialogs.settings import SettingsDialog
from projectflow.ui.main_window import ATELIER_TAG, MainWindow
from projectflow.ui.onboarding.wizard import OnboardingWizard
from projectflow.ui.tray import ProjectFlowTray


def _atelier_config() -> AppConfig:
    config = AppConfig()
    config.user.role = "atelier"
    return config


def _shown_nav(window: MainWindow) -> list[str]:
    return [
        button.text()
        for button in window.findChildren(QPushButton)
        if button.property("variant") == "nav" and not button.isHidden()
    ]


def test_an_atelier_poste_needs_no_path_and_uses_microsoft() -> None:
    office, atelier = AppConfig(), _atelier_config()

    assert not office.is_atelier
    assert not office.is_onboarded
    assert not uses_microsoft(office)
    assert atelier.is_atelier
    assert atelier.is_onboarded
    # The planning and the timesheet workbook are in OneDrive: the header offers to sign in.
    assert uses_microsoft(atelier)


def test_the_role_survives_a_save(tmp_path: Any) -> None:
    path = tmp_path / "config.json"
    _atelier_config().save(path)

    assert AppConfig.load(path).is_atelier


def test_an_office_poste_writes_no_role(tmp_path: Any) -> None:
    """A ProjectFlow from before the roles refuses a field it does not know."""
    path = tmp_path / "config.json"
    AppConfig().save(path)

    assert "role" not in json.loads(path.read_text(encoding="utf-8"))["user"]
    assert not AppConfig.load(path).is_atelier


def test_trying_the_atelier_poste_saves_nothing(tmp_path: Any) -> None:
    path = tmp_path / "config.json"
    config = AppConfig()
    config.try_atelier()

    assert config.is_atelier
    assert config.is_onboarded

    config.save(path)

    assert "role" not in json.loads(path.read_text(encoding="utf-8"))["user"]
    assert not AppConfig.load(path).is_atelier


def test_atelier_window_offers_planning_and_timesheets_only(qtbot: Any) -> None:
    window = MainWindow(_atelier_config())
    qtbot.addWidget(window)

    assert _shown_nav(window) == ["Planning", "Heures"]
    assert window.tabs.currentWidget() is window.heures_tab
    for tab in window.office_tabs():
        assert not window.tabs.isTabVisible(window.tabs.indexOf(tab))
    assert window.repertoire_tag.text() == ATELIER_TAG
    # Adding people and importing sheets stay with the office.
    assert window.heures_tab.add_person_button.isHidden()
    assert window.heures_tab.import_button.isHidden()
    # Ctrl+S, Ctrl+O… belong to the creation form, which this poste does not have.
    for index in (window.planning_index, window.heures_index):
        window.tabs.setCurrentIndex(index)
        assert not any(action.isEnabled() for action in window.creation_actions)

    window.show_creation_tab()

    assert window.tabs.currentWidget() is not window.creation_tab


def test_office_window_keeps_every_tab(qtbot: Any) -> None:
    window = MainWindow(AppConfig())
    qtbot.addWidget(window)

    assert len(_shown_nav(window)) == window.tabs.count()
    assert window.tabs.currentWidget() is window.creation_tab
    assert window.repertoire_tag.text() != ATELIER_TAG
    assert not window.heures_tab.add_person_button.isHidden()
    assert all(action.isEnabled() for action in window.creation_actions)


def test_onboarding_sets_up_an_atelier_poste_in_one_click(qtbot: Any) -> None:
    wizard = OnboardingWizard(AppConfig())
    qtbot.addWidget(wizard)

    wizard.welcome_page.atelier_button.click()

    assert wizard.result() == wizard.DialogCode.Accepted
    assert wizard.config.is_atelier
    assert wizard.config.is_onboarded
    # None of the three paths was asked for, none was made up.
    assert wizard.config.paths.racine_projets is None
    assert wizard.config.paths.dossier_reference is None


def test_settings_show_and_change_the_role(qtbot: Any) -> None:
    config = _atelier_config()
    dialog = SettingsDialog(config)
    qtbot.addWidget(dialog)

    assert dialog.role_combo.currentData() == "atelier"

    dialog.role_combo.setCurrentIndex(dialog.role_combo.findData("bureau"))
    dialog.apply_to_config(config)

    assert config.user.role == "bureau"


def test_tray_hides_the_repertoire_on_an_atelier_poste(qtbot: Any) -> None:
    tray = ProjectFlowTray(icon=QIcon())
    menu = tray._menu  # noqa: SLF001

    def labels() -> list[str]:
        return [action.text() for action in menu.actions() if action.isVisible()]

    assert "Ouvrir repertoire" in labels()

    tray.set_office_actions_visible(False)

    assert "Ouvrir repertoire" not in labels()
    assert "Ouvrir le planning" in labels()


@pytest.mark.asyncio
async def test_a_fresh_atelier_poste_starts_without_any_path(
    qtbot: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The whole poste, as at launch: no folder, no repertoire, no timesheet workbook yet."""
    monkeypatch.setattr(poste_config_module, "data_dir", lambda: tmp_path / "data")
    monkeypatch.setattr(poste_config_module, "config_dir", lambda: tmp_path / "config")
    errors: list[str] = []
    monkeypatch.setattr(
        "PySide6.QtWidgets.QMessageBox.critical",
        lambda _parent, _title, message, *_args: errors.append(message),
    )
    config = _atelier_config()
    window = MainWindow(config)
    qtbot.addWidget(window)

    async def store_factory(poste: PlanningPosteConfig) -> PlanningStore:
        return LocalPlanningStore(poste.local_store_directory())

    controller = ProjectFlowController(
        window=window,
        config=config,
        services=ServiceContainer(config, interactive_sign_in=False),
        planning_config=PlanningPosteConfig(local_directory=str(tmp_path / "store")),
        planning_store_factory=store_factory,
        save_planning_config=lambda _poste: None,
    )
    planning = controller.planning
    assert planning is not None

    controller.start_planning()
    controller.start_shown_tab()
    for _ in range(100):
        if planning.service is not None and not window.heures_tab.setup_panel.isHidden():
            break
        await asyncio.sleep(0.05)

    # The planning is loaded and read only, without the banner of a poste to identify.
    assert planning.service is not None
    assert planning.consultation
    assert planning.read_only
    assert window.planning_tab.read_only
    assert window.planning_tab.identity_banner.isHidden()
    assert window.planning_tab.read_only_banner.isHidden()
    # The timesheets ask for their workbook themselves: nothing else is needed.
    assert not window.heures_tab.setup_panel.isHidden()
    assert errors == []
    await controller.aclose()
