from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    field_validator,
)

from projectflow.exceptions import ConfigError
from projectflow.platform.paths import config_file, expand_user_path

PosteRole = Literal["bureau", "atelier"]
"""``bureau``: the whole application. ``atelier``: the workshop poste, which reads the
planning and fills the timesheets, nothing else."""


class UserConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    tenant_id: str = ""
    user_id: str = ""
    display_name: str = ""
    email: str = ""
    initials: str = ""
    heures_person: str = ""
    """Timesheet shown last on this poste (« Heures » tab), opened again next time."""
    role: PosteRole = "bureau"

    @field_validator("initials")
    @classmethod
    def normalize_initials(cls, value: str) -> str:
        return value.strip().upper()


class RepertoireChantierConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drive_id: str = ""
    item_id: str = ""
    display_path: str = ""
    open_path: str = ""
    cloud_only: bool = False

    @property
    def is_configured(self) -> bool:
        return bool(self.drive_id and self.item_id)

    @property
    def has_target(self) -> bool:
        return self.is_configured or bool(self.display_path.strip())


class PathsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    racine_projets: Path | None = None
    dossier_reference: Path | None = None
    repertoire_chantier: RepertoireChantierConfig = Field(
        default_factory=RepertoireChantierConfig,
    )
    fiche_heures: RepertoireChantierConfig = Field(
        default_factory=RepertoireChantierConfig,
    )
    """Timesheet workbook (« fiche d'heures »), located like the repertoire."""

    @field_validator("racine_projets", "dossier_reference", mode="before")
    @classmethod
    def expand_paths(cls, value: object) -> object:
        if value in (None, ""):
            return None
        if isinstance(value, str | Path):
            return expand_user_path(value)
        return value


class OutlookFolderConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    children: list[OutlookFolderConfig] = Field(default_factory=list)


class OutlookConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    company_domain: str = "balzmetal.ch"
    mailbox_email: str = ""
    mailbox_store_id: str = ""
    base_folder: str = "root"
    arborescence: list[OutlookFolderConfig] = Field(
        default_factory=lambda: [
            OutlookFolderConfig(
                name="[YYYY]",
                children=[
                    OutlookFolderConfig(name="[PROJECT_FOLDER]"),
                ],
            )
        ],
    )

    @property
    def target_mailbox(self) -> str:
        return self.mailbox_email.strip()

    @property
    def target_store_id(self) -> str:
        return self.mailbox_store_id.strip()

    @property
    def target_base_folder(self) -> str:
        return self.base_folder.strip() or "root"


class PlannerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    plan_id: str = ""
    plan_name: str = ""
    bucket_id: str = ""
    bucket_name: str = ""
    due_days: int = Field(default=7, ge=0, le=365)
    # Preselected in the creation forms: the connected Microsoft account may be shared,
    # so it no longer says who the task is for.
    default_assignee_ids: list[str] = Field(default_factory=list)
    default_assignee_names: list[str] = Field(default_factory=list)

    @property
    def target_plan_id(self) -> str:
        return self.plan_id.strip()

    @property
    def target_bucket_id(self) -> str:
        return self.bucket_id.strip()


class CadPropertyNames(BaseModel):
    """Names of the SolidWorks file-level custom properties filled by ProjectFlow."""

    model_config = ConfigDict(extra="forbid")

    projet: str = "Projet"
    client: str = "Client"
    auteur: str = "Auteur"
    description: str = "Description"
    revision: str = "Révision"
    revision_defaut: str = "A"

    @field_validator("projet", "client", "auteur", "description", "revision", "revision_defaut")
    @classmethod
    def strip_value(cls, value: str) -> str:
        return value.strip()


class CadConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    solidworks_template_dir: Path | None = None
    autocad_template_dir: Path | None = None
    destination_subfolder: str = "Plans/Plan d'exécution"
    properties: CadPropertyNames = Field(default_factory=CadPropertyNames)

    @field_validator("solidworks_template_dir", "autocad_template_dir", mode="before")
    @classmethod
    def expand_paths(cls, value: object) -> object:
        if value in (None, ""):
            return None
        if isinstance(value, str | Path):
            return expand_user_path(value)
        return value

    @field_validator("destination_subfolder")
    @classmethod
    def normalize_subfolder(cls, value: str) -> str:
        parts = [part.strip() for part in value.replace("\\", "/").split("/")]
        parts = [part for part in parts if part and part != "."]
        if any(part == ".." for part in parts) or (value.strip()[:1] in {"/", "\\"}):
            raise ValueError("Le sous-dossier CAO doit etre un chemin relatif au dossier projet.")
        if any(":" in part for part in parts):
            raise ValueError("Le sous-dossier CAO doit etre un chemin relatif au dossier projet.")
        return "/".join(parts)


class PrintingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    print_fiche_on_save: bool = False
    printer_name: str = ""


class AppearanceConfig(BaseModel):
    """Interface theme: light/dark mode and one of the neutral palettes."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["light", "dark", "system"] = "light"
    palette: Literal["acier", "graphite", "papier", "ardoise"] = "acier"


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = 1
    user: UserConfig = Field(default_factory=UserConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    outlook: OutlookConfig = Field(default_factory=OutlookConfig)
    planner: PlannerConfig = Field(default_factory=PlannerConfig)
    cad: CadConfig = Field(default_factory=CadConfig)
    printing: PrintingConfig = Field(default_factory=PrintingConfig)
    appearance: AppearanceConfig = Field(default_factory=AppearanceConfig)
    _atelier_session: bool = PrivateAttr(default=False)

    @property
    def is_atelier(self) -> bool:
        """Workshop poste: planning in consultation and timesheets only."""
        return self._atelier_session or self.user.role == "atelier"

    def try_atelier(self) -> None:
        """Be a workshop poste until the application closes; nothing of it is saved."""
        self._atelier_session = True

    @property
    def is_onboarded(self) -> bool:
        if self.is_atelier:
            # No project folder there: the « Heures » tab asks for its workbook itself.
            return True
        return bool(
            self.paths.racine_projets
            and self.paths.dossier_reference
            and self.paths.repertoire_chantier.has_target,
        )

    @classmethod
    def load(cls, path: Path | None = None) -> Self:
        resolved_path = path or config_file()
        if not resolved_path.exists():
            return cls()

        try:
            raw_data = json.loads(resolved_path.read_text(encoding="utf-8"))
            migrated_data = migrate_config(raw_data)
            return cls.model_validate(migrated_data)
        except (OSError, json.JSONDecodeError, ValidationError) as exc:
            raise ConfigError(f"Configuration invalide: {resolved_path}") from exc

    def save(self, path: Path | None = None) -> None:
        resolved_path = path or config_file()
        resolved_path.parent.mkdir(parents=True, exist_ok=True)
        data = self.model_dump(mode="json")
        if data["user"]["role"] == "bureau":
            # Written for a workshop poste only: a ProjectFlow from before the roles refuses
            # a file with a field it does not know, and would no longer start.
            del data["user"]["role"]
        resolved_path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def migrate_config(data: dict[str, Any]) -> dict[str, Any]:
    version = data.get("version", 1)
    if version != 1:
        raise ConfigError(f"Version de configuration non supportee: {version}")
    data.pop("microsoft_client_id", None)
    return data
