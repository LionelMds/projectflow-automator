"""Columns of a list the reader sorts with a click and widens by dragging their edge.

The list itself is not sorted here: a click only says which column is wanted and which
way, and the owner fills the list again in that order. That keeps a total row last and
lets numbers sort as numbers, which the sort of the widget, on the text of the cells,
cannot do.
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from typing import Final

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHeaderView, QTreeWidget

from projectflow.ui.theme import icon

UP_MARK: Final = "chevron-up"
"""Smallest first, A before Z."""
DOWN_MARK: Final = "chevron-down"
"""Largest first."""
MARK_SIZE: Final = 12
FILLER_MINIMUM: Final = 140
HEADER_TOOLTIP: Final = (
    "Cliquer pour trier (encore pour inverser, puis pour revenir à l'ordre de départ). "
    "Tirer le bord droit pour changer la largeur, double-clic pour l'ajuster au contenu."
)


@dataclass(frozen=True, slots=True)
class ListColumn:
    """One column: what names it for the owner, its title and how it starts."""

    key: Hashable
    title: str
    width: int = 0
    """Starting width; 0 for the one column that takes the room the others leave."""
    largest_first: bool = False
    """The first click sorts downwards: what one wants of hours."""
    right: bool = False
    """Title on the right, above figures."""


class ListColumns(QObject):
    """Sort asked by a click on a title, and the widths the reader gave the columns.

    Both are kept by the key of the column, not its place: the columns of a list may
    come and go (people of the overview under a filter) without losing them.
    """

    sort_changed = Signal()

    def __init__(self, tree: QTreeWidget, *, filler_minimum: int = FILLER_MINIMUM) -> None:
        super().__init__(tree)
        self._tree = tree
        self._filler_minimum = filler_minimum
        self._columns: tuple[ListColumn, ...] = ()
        self._sort: tuple[Hashable, bool] | None = None
        self._chosen: dict[Hashable, int] = {}
        self._applying = False
        header = tree.header()
        header.setSectionsClickable(True)
        header.setStretchLastSection(False)
        header.sectionClicked.connect(self.toggle)
        header.sectionResized.connect(self._on_resized)
        tree.viewport().installEventFilter(self)

    # -- sort -----------------------------------------------------------------

    @property
    def sort_key(self) -> Hashable | None:
        """Key of the column the list is sorted by; None for the order it was built in."""
        return self._sort[0] if self._sort is not None else None

    @property
    def descending(self) -> bool:
        return self._sort is not None and self._sort[1]

    def toggle(self, index: int) -> None:
        """Take a click on a title: sort by it, then the other way, then not at all."""
        if not 0 <= index < len(self._columns):
            return
        column = self._columns[index]
        first = column.largest_first
        if self._sort is None or self._sort[0] != column.key:
            self._sort = (column.key, first)
        elif self._sort[1] == first:
            self._sort = (column.key, not first)
        else:
            self._sort = None
        self._mark_sorted()
        self.sort_changed.emit()

    def _mark(self, column: ListColumn) -> QIcon:
        # Drawn, not a character: the font of the titles has no arrow of its own.
        if self._sort is None or self._sort[0] != column.key:
            return QIcon()
        return icon(DOWN_MARK if self._sort[1] else UP_MARK, size=MARK_SIZE)

    def _mark_sorted(self) -> None:
        item = self._tree.headerItem()
        for index, column in enumerate(self._columns):
            item.setIcon(index, self._mark(column))

    # -- columns ----------------------------------------------------------------

    def lay_out(self, columns: Sequence[ListColumn]) -> None:
        """Set the columns of the list, each at the width the reader left it."""
        self._columns = tuple(columns)
        tree = self._tree
        header = tree.header()
        side = Qt.AlignmentFlag.AlignVCenter
        self._applying = True
        try:
            tree.setColumnCount(len(self._columns))
            item = tree.headerItem()
            for index, column in enumerate(self._columns):
                item.setText(index, column.title)
                item.setIcon(index, self._mark(column))
                item.setToolTip(index, HEADER_TOOLTIP)
                item.setTextAlignment(
                    index,
                    side
                    | (Qt.AlignmentFlag.AlignRight if column.right else Qt.AlignmentFlag.AlignLeft),
                )
                header.setSectionResizeMode(index, QHeaderView.ResizeMode.Interactive)
                width = self._chosen.get(column.key, column.width)
                if width:
                    header.resizeSection(index, width)
        finally:
            self._applying = False
        self._fit()

    def _filler(self) -> int | None:
        for index, column in enumerate(self._columns):
            if not column.width:
                return index
        return None

    def _fit(self) -> None:
        """Give the filling column the room left, until the reader sets its width."""
        filler = self._filler()
        if filler is None or self._columns[filler].key in self._chosen:
            return
        header = self._tree.header()
        taken = sum(
            header.sectionSize(index) for index in range(len(self._columns)) if index != filler
        )
        width = max(self._filler_minimum, self._tree.viewport().width() - taken)
        if width == header.sectionSize(filler):
            return
        self._applying = True
        try:
            header.resizeSection(filler, width)
        finally:
            self._applying = False

    def _on_resized(self, index: int, _old: int, new: int) -> None:
        if self._applying or not 0 <= index < len(self._columns):
            return
        self._chosen[self._columns[index].key] = new
        if index != self._filler():
            self._fit()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - Qt name
        if event.type() == QEvent.Type.Resize and watched is self._tree.viewport():
            self._fit()
        return False
