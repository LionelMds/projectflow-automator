"""Named groups of project numbers, kept on this poste (« Heures par projet »).

A site often carries several numbers; a group remembers them under a name so that the
same total can be asked again. The file sits beside ``config.json`` and stays apart from
it: ``AppConfig`` refuses unknown fields, this one must survive a newer ProjectFlow.
"""

from __future__ import annotations

import json
import os
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Final, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from projectflow.core.heures.project_report import number_key, parse_numbers
from projectflow.exceptions import ConfigError
from projectflow.logging import get_logger
from projectflow.platform.paths import config_dir

GROUPS_FILE_NAME: Final = "heures-groupes.json"
BACKUP_SUFFIX: Final = ".bak"
LOGGER = get_logger(__name__)


def groups_file() -> Path:
    return config_dir() / GROUPS_FILE_NAME


class ProjectGroup(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str
    numbers: list[str] = Field(default_factory=list)
    with_subprojects: bool = True

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        name = " ".join(value.split())
        if not name:
            raise ValueError("Le groupe doit avoir un nom.")
        return name

    @field_validator("numbers")
    @classmethod
    def _numbers(cls, value: list[str]) -> list[str]:
        return list(parse_numbers(" ".join(value)))

    @property
    def key(self) -> str:
        return self.name.casefold()

    def same_numbers(self, numbers: tuple[str, ...]) -> bool:
        return {number_key(n) for n in self.numbers} == {number_key(n) for n in numbers}


class ProjectGroups(BaseModel):
    model_config = ConfigDict(extra="ignore")

    version: int = 1
    groups: list[ProjectGroup] = Field(default_factory=list)

    def find(self, name: str) -> ProjectGroup | None:
        key = " ".join(name.split()).casefold()
        return next((group for group in self.groups if group.key == key), None)

    def upsert(self, group: ProjectGroup) -> None:
        """Add ``group``, or put it in place of the group of the same name."""
        for index, known in enumerate(self.groups):
            if known.key == group.key:
                self.groups[index] = group
                return
        self.groups.append(group)
        self.groups.sort(key=lambda item: item.key)

    def remove(self, name: str) -> bool:
        group = self.find(name)
        if group is None:
            return False
        self.groups.remove(group)
        return True

    @classmethod
    def load(cls, path: Path | None = None) -> Self:
        """Read the groups; a file that cannot be read is set aside, never overwritten."""
        resolved = path or groups_file()
        if not resolved.exists():
            return cls()
        try:
            return cls.model_validate(json.loads(resolved.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, ValidationError) as error:
            LOGGER.warning("heures.groups_unreadable", path=str(resolved), error=str(error))
            with suppress(OSError):
                resolved.replace(resolved.with_name(resolved.name + BACKUP_SUFFIX))
            return cls()

    def save(self, path: Path | None = None) -> None:
        resolved = path or groups_file()
        content = self.model_dump_json(indent=2).encode("utf-8")
        temporary_path: Path | None = None
        try:
            resolved.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="wb",
                prefix=f".{resolved.stem}.",
                suffix=".tmp",
                dir=resolved.parent,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(content)
                temporary.flush()
                os.fsync(temporary.fileno())
            temporary_path.replace(resolved)
            temporary_path = None
        except OSError as exc:
            raise ConfigError(
                f"Impossible d'enregistrer les groupes de projets: {resolved}"
            ) from exc
        finally:
            if temporary_path is not None:
                with suppress(OSError):
                    temporary_path.unlink()
