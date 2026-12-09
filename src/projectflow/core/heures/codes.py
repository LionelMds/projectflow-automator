"""Codes written instead of a project number: workshop, leave, public holiday, sickness...

The old Excel timesheets spelled them freely (``CONGE``, ``congé``, ``conge``, ``férié``,
``absent``...); ``parse_code`` reads every spelling found there. Each code proposes its
hours (8 h for a paid day off, 0 h for an unpaid one); the proposal stays editable.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from typing import Final


class EntryCode(StrEnum):
    ATELIER = "ATELIER"
    CONGE = "CONGE"
    FERIE = "FERIE"
    MALADIE = "MALADIE"
    CARENCE = "CARENCE"
    COMPENSATION_HS = "COMPENSATION_HS"
    ABSENT = "ABSENT"


@dataclass(frozen=True, slots=True)
class CodeInfo:
    code: EntryCode
    label: str
    """Shown in the number column, e.g. « CONGÉ »."""
    designation: str
    """Default designation of the line, e.g. « Vacances »."""
    hours: float | None
    """Hours proposed when the code is chosen; None for the workshop (hours worked)."""
    shortcut: str
    absence: bool


CODES: Final[dict[EntryCode, CodeInfo]] = {
    EntryCode.ATELIER: CodeInfo(EntryCode.ATELIER, "ATELIER", "Atelier", None, "at", absence=False),
    EntryCode.CONGE: CodeInfo(EntryCode.CONGE, "CONGÉ", "Vacances", 8.0, "co", absence=True),
    EntryCode.FERIE: CodeInfo(EntryCode.FERIE, "FÉRIÉ", "Jour férié", 8.0, "fe", absence=True),
    EntryCode.MALADIE: CodeInfo(EntryCode.MALADIE, "MALADIE", "Maladie", 8.0, "ma", absence=True),
    EntryCode.CARENCE: CodeInfo(
        EntryCode.CARENCE, "CARENCE", "Maladie, jour de carence", 0.0, "ca", absence=True
    ),
    EntryCode.COMPENSATION_HS: CodeInfo(
        EntryCode.COMPENSATION_HS,
        "COMP. HS",
        "Compensation des heures sup.",
        0.0,
        "hs",
        absence=True,
    ),
    EntryCode.ABSENT: CodeInfo(EntryCode.ABSENT, "ABSENT", "Absence", 0.0, "ab", absence=True),
}

_SPELLINGS: Final[dict[str, EntryCode]] = {
    "atelier": EntryCode.ATELIER,
    "at": EntryCode.ATELIER,
    "conge": EntryCode.CONGE,
    "conges": EntryCode.CONGE,
    "vacances": EntryCode.CONGE,
    "co": EntryCode.CONGE,
    "ferie": EntryCode.FERIE,
    "ferier": EntryCode.FERIE,
    "fe": EntryCode.FERIE,
    "maladie": EntryCode.MALADIE,
    "malade": EntryCode.MALADIE,
    "ma": EntryCode.MALADIE,
    "carence": EntryCode.CARENCE,
    "ca": EntryCode.CARENCE,
    "hs": EntryCode.COMPENSATION_HS,
    "comp. hs": EntryCode.COMPENSATION_HS,
    "comp hs": EntryCode.COMPENSATION_HS,
    "compensation_hs": EntryCode.COMPENSATION_HS,
    "compensation hs": EntryCode.COMPENSATION_HS,
    "a compenser": EntryCode.COMPENSATION_HS,
    "absent": EntryCode.ABSENT,
    "abs": EntryCode.ABSENT,
    "ab": EntryCode.ABSENT,
}


def fold(text: str) -> str:
    """Lower case without accents and with single spaces: ``« Congé  »`` -> ``conge``."""
    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().split())


def parse_code(text: str) -> EntryCode | None:
    """Return the code ``text`` names (label, shortcut, old spelling), else None."""
    return _SPELLINGS.get(fold(text))


def code_info(code: EntryCode) -> CodeInfo:
    return CODES[code]
