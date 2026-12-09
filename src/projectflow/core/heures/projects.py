"""Project numbers of a timesheet line: completion, search by text and designations.

The number box takes digits as a project number (``5022`` completes to ``2026-5022``
when one project ends so) and letters as a search through numbers, clients and
designations. The designation box is never searched nor turned into a number: what is
typed there stays free text.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from projectflow.core.heures.codes import CODES, fold

MAX_RESULTS: Final = 8
_YEAR_PREFIX: Final = re.compile(r"^20\d\d-(?=\d{3,})")
_YEAR_ONLY: Final = re.compile(r"^20\d\d$")
_NUMBER_TYPING: Final = re.compile(r"^[\d\s-]+$")
_SHORT_NUMBER: Final = re.compile(r"^\d{3,5}(?:-[0-9A-Za-z-]+)?$")


@dataclass(frozen=True, slots=True)
class ProjectChoice:
    number: str
    """Canonical number: ``2026-5022``."""
    client: str = ""
    designation: str = ""

    @property
    def short(self) -> str:
        """``2026-5022`` -> ``5022``; ``2026-5022-2`` -> ``5022-2``; ``5293-2`` stays.

        Only a year in front (2000 to 2099) comes off: ``5293`` in ``5293-2`` is the
        project number and ``-2`` its sub-project.
        """
        match = _YEAR_PREFIX.match(self.number)
        return self.number[match.end() :] if match else self.number

    @property
    def text(self) -> str:
        """``2026-5022 · Client · Désignation``, as in the planning's number list."""
        return " · ".join(part for part in (self.number, self.client, self.designation) if part)


def is_number_typing(text: str) -> bool:
    """Digits (and dashes): a number; anything with a letter is a search."""
    return bool(_NUMBER_TYPING.match(text.strip()))


class ProjectDirectory:
    """The projects known to ProjectFlow, read-only, newest first."""

    def __init__(self, projects: Iterable[ProjectChoice] = ()) -> None:
        self._projects: tuple[ProjectChoice, ...] = tuple(projects)
        self._by_number: Mapping[str, ProjectChoice] = {p.number: p for p in self._projects}
        by_short: dict[str, list[ProjectChoice]] = {}
        for project in self._projects:
            by_short.setdefault(project.short, []).append(project)
        self._by_short = by_short

    @property
    def projects(self) -> tuple[ProjectChoice, ...]:
        return self._projects

    def __len__(self) -> int:
        return len(self._projects)

    def find(self, number: str) -> ProjectChoice | None:
        """Return the project written ``number``: whole, or short when only one ends so."""
        text = number.strip()
        if not text:
            return None
        found = self._by_number.get(text)
        if found is not None:
            return found
        matches = self._by_short.get(text, [])
        return matches[0] if matches else None  # Newest first.

    def resolve(self, typed: str) -> str:
        """Return the number to store: as typed, a year in front left out.

        ``5293`` stays ``5293`` and ``5293-2`` stays ``5293-2``, known project or not:
        the timesheet never changes, refuses nor flags a number.
        """
        return short_number(typed.strip())

    def find_or_base(self, number: str) -> ProjectChoice | None:
        """Return the project of ``number``, else of its base number (``5293-2`` -> ``5293``).

        A sub-project missing from the répertoire takes its project's designation.
        """
        found = self.find(number)
        if found is not None:
            return found
        base, sep, _sub = number.strip().rpartition("-")
        if sep and base and not _YEAR_ONLY.match(base):
            return self.find(base)
        return None

    def designation(self, number: str) -> str:
        found = self.find_or_base(number)
        return found.designation if found is not None else ""

    def is_known(self, number: str) -> bool:
        return self.find_or_base(number) is not None

    def search(self, typed: str, limit: int = MAX_RESULTS) -> list[ProjectChoice]:
        """Projects whose number, client and designation hold every typed word."""
        words = fold(typed).split()
        if not words:
            return []
        results: list[ProjectChoice] = []
        for project in self._projects:
            haystack = fold(project.text)
            if all(word in haystack for word in words):
                results.append(project)
                if len(results) >= limit:
                    break
        return results


def short_number(number: str) -> str:
    return ProjectChoice(number).short


def looks_like_number(text: str) -> bool:
    return bool(_SHORT_NUMBER.match(text.strip())) or bool(
        re.match(r"^\d{4}-\d{3,6}(?:-[0-9A-Za-z-]+)?$", text.strip())
    )


def directory_from(projects: Sequence[tuple[str, str, str]]) -> ProjectDirectory:
    """Directory from ``(number, client, designation)`` triples."""
    return ProjectDirectory(ProjectChoice(n, c, d) for n, c, d in projects)


@dataclass(frozen=True, slots=True)
class Suggestion:
    text: str
    """Line shown in the list: ``5329 · Dépannage portail · Client``."""
    value: str
    """What is written in the number box when the line is chosen."""


def _starts_a_word(haystack: str, word: str) -> bool:
    return any(part.startswith(word) for part in re.split(r"[^a-z0-9]+", haystack))


def _code_suggestions(typed: str) -> list[Suggestion]:
    """Codes whose name starts with ``typed`` (``co`` -> congé, ``ma`` -> maladie)."""
    found = []
    for info in CODES.values():
        names = (fold(info.label), fold(info.designation), info.shortcut)
        if any(name.startswith(typed) for name in names):
            hours = f" · {info.hours:g} h" if info.hours is not None else ""
            found.append(Suggestion(f"{info.label} · {info.designation}{hours}", info.label))
    return found


def _line(project: ProjectChoice) -> Suggestion:
    parts = (project.short, project.designation, project.client)
    return Suggestion(" · ".join(part for part in parts if part), project.short)


def _by_number(
    digits: str, projects: ProjectDirectory, recent: Sequence[Suggestion]
) -> list[Suggestion]:
    """Numbers used last that start with ``digits``, then projects starting so, then holding."""
    found = [suggestion for suggestion in recent if suggestion.value.startswith(digits)]
    found.extend(_line(p) for p in projects.projects if p.short.startswith(digits))
    found.extend(_line(p) for p in projects.projects if digits in p.short)
    return found


def _rank(project: ProjectChoice, words: Sequence[str]) -> int | None:
    """0: every word starts a word of the designation; 1: of the line; 2: held; None: no."""
    designation, everything = fold(project.designation), fold(project.text)
    if not all(word in everything for word in words):
        return None
    if all(_starts_a_word(designation, word) for word in words):
        return 0
    return 1 if all(_starts_a_word(everything, word) for word in words) else 2


def _by_words(
    text: str, projects: ProjectDirectory, recent: Sequence[Suggestion]
) -> list[Suggestion]:
    """Codes named so, numbers used last holding the words, then projects, best first."""
    words = text.split()
    found = _code_suggestions(text)
    found.extend(s for s in recent if all(word in fold(s.text) for word in words))
    ranked = [
        (rank, position, project)
        for position, project in enumerate(projects.projects)
        if (rank := _rank(project, words)) is not None
    ]
    found.extend(_line(project) for _r, _p, project in sorted(ranked, key=lambda i: i[:2]))
    return found


def suggest(
    typed: str,
    projects: ProjectDirectory,
    recents: Sequence[tuple[str, str]] = (),
    limit: int = 10,
) -> list[Suggestion]:
    """Return what to offer under the number box for ``typed``, best first.

    Nothing typed: the numbers used last. Digits: the numbers that start so, then those
    that hold them. Letters: the codes whose name starts so, then the projects holding
    every word, those where a word of the designation starts so first.
    """
    text = fold(typed)
    recent = [
        Suggestion(" · ".join(part for part in (number, words) if part), short_number(number))
        for number, words in recents
    ]
    if not text:
        return recent[:limit]
    if is_number_typing(text):
        found = _by_number(text.replace(" ", ""), projects, recent)
    else:
        found = _by_words(text, projects, recent)
    unique: dict[str, Suggestion] = {}
    for suggestion in found:
        unique.setdefault(suggestion.value, suggestion)
    return list(unique.values())[:limit]
