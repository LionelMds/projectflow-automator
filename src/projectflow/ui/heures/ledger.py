"""The ledger of a timesheet: weeks folded like the Excel blocks, one row per line.

Every weekday always shows a line, empty until filled, so a day is chosen by its row and
a date is never typed. Ctrl+Entrée adds a line to the same day. The number box takes a
project number, a code (``co``, ``fe``, ``ma``...) or letters that search the projects;
the designation box shows the project's designation in grey until something is typed
over it. A night line shows its times, with the 8 h rests before and after it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum, auto
from typing import Any, Final

from PySide6.QtCore import (
    QAbstractItemModel,
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QPointF,
    QRectF,
    QRegularExpression,
    QStringListModel,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QKeyEvent,
    QKeySequence,
    QMouseEvent,
    QPainter,
    QPen,
    QRegularExpressionValidator,
)
from PySide6.QtWidgets import (
    QAbstractItemDelegate,
    QAbstractItemView,
    QCompleter,
    QHeaderView,
    QLineEdit,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeView,
    QWidget,
)

from projectflow.core.heures.codes import EntryCode, code_info, parse_code
from projectflow.core.heures.models import (
    PersonSheet,
    TimeEntry,
    format_hours,
    format_signed,
    parse_hours,
    round_hours,
)
from projectflow.core.heures.nights import (
    day_window,
    night_text,
    rest_after_text,
    rest_before_text,
)
from projectflow.core.heures.projects import (
    ProjectDirectory,
    is_number_typing,
    short_number,
    suggest,
)
from projectflow.core.heures.weeks import DaySummary, WeekSummary, monday_of, summarize
from projectflow.core.planning.calendar import cantonal_holidays
from projectflow.ui.theme import body_font, current_theme, heading_font

COL_DAY, COL_NUMBER, COL_DESIGNATION, COL_TIMES, COL_HOURS, COL_TOTAL, COL_ACTION = range(7)
COLUMN_COUNT: Final = 7
PLACEHOLDERS: Final = {COL_NUMBER: "n° ou code", COL_HOURS: "h"}
"""Grey hints in the empty fields of a line."""
HEADERS: Final = ("Jour", "N° projet", "Désignation", "Nuit", "Heures", "Total", "")
COLUMN_WIDTHS: Final = (124, 150, 0, 190, 96, 70, 44)
DITTO: Final = '"'
"""Shown for the next lines of a day (Barlow has no ditto mark)."""
WEEKDAYS: Final = ("Lu", "Ma", "Me", "Je", "Ve", "Sa", "Di")
MONTHS: Final = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)
ENTRY_ROLE: Final = Qt.ItemDataRole.UserRole + 1
KIND_ROLE: Final = Qt.ItemDataRole.UserRole + 2
WEEK_ROLE: Final = Qt.ItemDataRole.UserRole + 3
DEFAULT_TEXT_ROLE: Final = Qt.ItemDataRole.UserRole + 4
HOURS_TYPING: Final = QRegularExpression(r"^\d{0,2}\s?([.,:hH]\s?\d{0,2})?\s?[hH]?$")
"""``8``, ``8,5``, ``8h30``, ``8:30``: see ``parse_hours``."""
WEEK_ROW_HEIGHT: Final = 46
LINE_ROW_HEIGHT: Final = 40
SPARE_ROW_HEIGHT: Final = 34
OTHER_NUMBER: Final = "+ autre n°"
SUGGESTIONS_WIDTH: Final = 560
"""Width of the list under the number box: wide enough to read a whole designation."""
"""Hint of the empty line kept under the lines of a day."""
TOP: Final = 0
CHEVRON_SIZE: Final = 5.0
_EMPTY_INDEX: Final = QModelIndex()
ALIGN_RIGHT: Final = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
MAX_HOURS: Final = 24.0
"""Internal id of a week index; a row of week ``n`` has the id ``n + 1``."""


class RowKind(Enum):
    WEEK = auto()
    LINE = auto()
    REST = auto()


@dataclass(slots=True)
class LedgerRow:
    kind: RowKind
    entry: TimeEntry | None = None
    text: str = ""
    first_of_day: bool = False
    day_total: float = 0.0
    holiday: str = ""
    warning: bool = False
    hint: str = ""
    """Grey text of an empty line, e.g. a day the rest of a night covers."""
    extra: bool = False
    """The empty line kept ready under the other lines of its day."""


@dataclass(slots=True)
class WeekNode:
    week: WeekSummary
    rows: list[LedgerRow] = field(default_factory=list)


def _structure(weeks: Sequence[WeekNode]) -> list[tuple[date, list[tuple[RowKind, str]]]]:
    """Return the shape of the tree: a change here needs a reset, anything else a repaint."""
    return [
        (
            node.week.monday,
            [
                (row.kind, row.entry.entry_id if row.entry is not None else row.text)
                for row in node.rows
            ],
        )
        for node in weeks
    ]


def week_title(week: WeekSummary) -> str:
    """Title of a week band: ``Semaine 17 · 20 - 24 avril 2026`` (with an en dash)."""
    first, last = week.monday, week.days[-1].day
    if first.month == last.month:
        span = f"{first.day} \N{EN DASH} {last.day} {MONTHS[last.month - 1]} {last.year}"
    else:
        span = (
            f"{first.day} {MONTHS[first.month - 1]} \N{EN DASH} "
            f"{last.day} {MONTHS[last.month - 1]} {last.year}"
        )
    return f"Semaine {week.number} · {span}"


def day_label(day: date) -> str:
    return f"{WEEKDAYS[day.weekday()]} {day:%d.%m}"


class LedgerModel(QAbstractItemModel):
    """Weeks (top level) and their rows, built from one person's sheet."""

    sheet_edited = Signal(object)
    """The new ``PersonSheet`` after an edit in the ledger."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sheet = PersonSheet("")
        self._projects = ProjectDirectory()
        self._weeks: list[WeekNode] = []
        self._first: date | None = None
        self._last: date | None = None
        self._extra_days: set[date] = set()
        """Saturdays and Sundays shown although they hold no line yet."""
        self._warned_days: frozenset[date] = frozenset()
        self._warned_entries: frozenset[str] = frozenset()
        self._holidays: dict[date, str] = {}

    # -- content --------------------------------------------------------------

    @property
    def sheet(self) -> PersonSheet:
        return self._sheet

    @property
    def projects(self) -> ProjectDirectory:
        return self._projects

    def set_projects(self, projects: ProjectDirectory) -> None:
        self._projects = projects
        if self._weeks:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self._weeks) - 1, 0))
            self._rebuild()

    def set_sheet(
        self,
        sheet: PersonSheet,
        *,
        first: date,
        last: date,
        warned_days: frozenset[date] = frozenset(),
        warned_entries: frozenset[str] = frozenset(),
    ) -> None:
        """Show ``sheet`` from the week of ``first`` to the week of ``last``."""
        if sheet.sheet_name != self._sheet.sheet_name:
            self._extra_days = set()
        self._sheet = sheet
        self._first, self._last = first, last
        self._warned_days, self._warned_entries = warned_days, warned_entries
        self._rebuild()

    def set_warnings(self, days: frozenset[date], entries: frozenset[str]) -> None:
        if (days, entries) != (self._warned_days, self._warned_entries):
            self._warned_days, self._warned_entries = days, entries
            self._refresh()

    def weeks(self) -> list[WeekSummary]:
        return [node.week for node in self._weeks]

    def _rebuild(self) -> None:
        self.beginResetModel()
        self._weeks = []
        years = {self._first.year if self._first else date.today().year}
        if self._last is not None:
            years.add(self._last.year)
        self._holidays = {
            day: holiday.name
            for year in years | {year - 1 for year in years}
            for day, holiday in cantonal_holidays(year).items()
        }
        for week in summarize(self._sheet, self._first, self._last):
            self._weeks.append(WeekNode(week, self._week_rows(week)))
        self.endResetModel()

    def _refresh(self) -> None:
        """Rebuild; when the rows stay the same, only repaint them (no jump, no reset)."""
        before = _structure(self._weeks)
        weeks = [
            WeekNode(week, self._week_rows(week))
            for week in summarize(self._sheet, self._first, self._last)
        ]
        if not self._weeks or _structure(weeks) != before:
            self._rebuild()
            return
        self._weeks = weeks
        last = COLUMN_COUNT - 1
        self.dataChanged.emit(self.index(0, 0), self.index(len(weeks) - 1, last))
        for row, node in enumerate(weeks):
            if node.rows:
                parent = self.index(row, 0)
                self.dataChanged.emit(
                    self.index(0, 0, parent), self.index(len(node.rows) - 1, last, parent)
                )

    def _week_rows(self, week: WeekSummary) -> list[LedgerRow]:
        rows: list[LedgerRow] = []
        all_nights = [entry for entry in self._sheet.entries if entry.night is not None]
        shown = {day.day for day in week.days}
        extra = sorted(
            d for d in self._extra_days if monday_of(d) == week.monday and d not in shown
        )
        for day in [*week.days, *(DaySummary(day=d, entries=()) for d in extra)]:
            window = day_window(day.day, all_nights) if all_nights else None
            hint = ""
            if window is not None and window.limited and window.usual:
                hint = (
                    "Journée couverte par le repos d'une nuit (non payé)"
                    if not window.hours
                    else f"{format_hours(window.hours)} h de jour possibles hors repos"
                )
            lines = [entry for entry in day.entries if entry.night is None]
            nights = [entry for entry in day.entries if entry.night is not None]
            # One empty line is always ready under the lines of the day, as in the Excel
            # blocks: filling it is how a line is added.
            known = {entry.entry_id for entry in day.entries}
            number = 0
            while (blank_id := f"blank-{day.day.isoformat()}-{number}") in known:
                number += 1
            has_lines = bool(lines)
            lines.append(TimeEntry(day=day.day, entry_id=blank_id))
            first = True
            for entry in [*lines, *nights]:
                if entry.night is not None:
                    rows.append(LedgerRow(RowKind.REST, text=rest_before_text(entry.night)))
                rows.append(
                    LedgerRow(
                        RowKind.LINE,
                        entry=entry,
                        first_of_day=first,
                        day_total=day.total,
                        holiday=self._holidays.get(day.day, "") if first else "",
                        warning=entry.entry_id in self._warned_entries
                        or (first and day.day in self._warned_days),
                        hint=hint if entry.is_blank else "",
                        extra=entry.is_blank and has_lines,
                    )
                )
                if entry.night is not None:
                    rows.append(LedgerRow(RowKind.REST, text=rest_after_text(day.day, entry.night)))
                first = False
        return rows

    # -- editing --------------------------------------------------------------

    def blank_of(self, day: date) -> TimeEntry | None:
        """Return the empty line of ``day``, None when the day is not shown."""
        for node in self._weeks:
            for row in node.rows:
                if row.entry is not None and row.entry.day == day and row.entry.is_blank:
                    return row.entry
        return None

    def add_day(self, day: date) -> None:
        """Show ``day`` (a Saturday or a Sunday) with its empty line."""
        if self.blank_of(day) is None:
            self._extra_days.add(day)
            self._rebuild()

    def shown_days(self, monday: date) -> list[date]:
        row = self.week_row(monday)
        if row < 0:
            return []
        return sorted({r.entry.day for r in self._weeks[row].rows if r.entry is not None})

    def replace_entry(self, entry: TimeEntry) -> None:
        self._commit(self._sheet.upsert(entry))

    def remove_entry(self, entry_id: str) -> None:
        self._commit(self._sheet.remove(entry_id))

    def _commit(self, sheet: PersonSheet) -> None:
        self._sheet = sheet
        self._refresh()
        self.sheet_edited.emit(sheet)

    def edited_entry(self, entry: TimeEntry, column: int, text: str) -> TimeEntry | None:
        """Return ``entry`` after ``text`` is typed in ``column``; None when refused."""
        edit = {
            COL_NUMBER: self._edited_number,
            COL_DESIGNATION: self._edited_designation,
            COL_HOURS: self._edited_hours,
        }.get(column)
        return edit(entry, text.strip()) if edit is not None else None

    def _edited_number(self, entry: TimeEntry, value: str) -> TimeEntry | None:
        code = None if is_number_typing(value) or not value else parse_code(value)
        if code is not None:
            hours = entry.hours or (code_info(code).hours or 0.0)
            return entry.with_changes(code=code, project="", designation="", hours=hours)
        if value and not is_number_typing(value):
            return None
        project = self._projects.resolve(value)
        designation = entry.designation
        if project and not designation and not self._projects.designation(project):
            # No dossier for this number: take the words last written with it.
            designation = next(
                (
                    other.designation
                    for other in reversed(self._sheet.entries)
                    if other.project == project and other.designation
                ),
                "",
            )
        return entry.with_changes(project=project, code=None, designation=designation)

    def _edited_designation(self, entry: TimeEntry, value: str) -> TimeEntry:
        default = self.default_designation(entry)
        return entry.with_changes(designation="" if value == default else value)

    @staticmethod
    def _edited_hours(entry: TimeEntry, value: str) -> TimeEntry | None:
        if entry.night is not None:
            return None
        typed = parse_hours(value) if value else 0.0
        if typed is None or not 0 <= typed <= MAX_HOURS:
            return None
        return entry.with_changes(hours=round_hours(typed))

    def default_designation(self, entry: TimeEntry) -> str:
        if entry.code is not None:
            return code_info(entry.code).designation
        return self._projects.designation(entry.project) if entry.project else ""

    # -- model ----------------------------------------------------------------

    def index(
        self, row: int, column: int, parent: QModelIndex | QPersistentModelIndex = _EMPTY_INDEX
    ) -> QModelIndex:
        if not self.hasIndex(row, column, parent):
            return QModelIndex()
        if not parent.isValid():
            return self.createIndex(row, column, TOP)
        return self.createIndex(row, column, parent.row() + 1)

    def parent(self, child: QModelIndex | QPersistentModelIndex = _EMPTY_INDEX) -> QModelIndex:  # type: ignore[override]
        if not child.isValid():
            return QModelIndex()
        week = child.internalId() - 1
        if week < 0 or week >= len(self._weeks):
            return QModelIndex()
        return self.createIndex(week, 0, TOP)

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = _EMPTY_INDEX) -> int:  # noqa: N802
        if not parent.isValid():
            return len(self._weeks)
        if parent.internalId() == TOP and parent.column() == 0:
            return len(self._weeks[parent.row()].rows)
        return 0

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex = _EMPTY_INDEX) -> int:  # noqa: N802
        del parent
        return COLUMN_COUNT

    def headerData(  # noqa: N802
        self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole
    ) -> object:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return HEADERS[section].upper()
        if role == Qt.ItemDataRole.TextAlignmentRole and section in {COL_HOURS, COL_TOTAL}:
            return ALIGN_RIGHT
        return None

    def row_at(self, index: QModelIndex | QPersistentModelIndex) -> LedgerRow | None:
        if not index.isValid() or index.internalId() == TOP:
            return None
        node = self._weeks[index.internalId() - 1]
        return node.rows[index.row()] if index.row() < len(node.rows) else None

    def week_at(self, index: QModelIndex | QPersistentModelIndex) -> WeekSummary | None:
        if not index.isValid():
            return None
        week = index.row() if index.internalId() == TOP else index.internalId() - 1
        return self._weeks[week].week if 0 <= week < len(self._weeks) else None

    def flags(self, index: QModelIndex | QPersistentModelIndex) -> Qt.ItemFlag:
        row = self.row_at(index)
        base = Qt.ItemFlag.ItemIsEnabled
        if row is None:
            return base
        if row.kind is not RowKind.LINE or row.entry is None:
            return base
        flags = base | Qt.ItemFlag.ItemIsSelectable
        editable = {COL_NUMBER, COL_DESIGNATION} | (
            {COL_HOURS} if row.entry.night is None else set()
        )
        if index.column() in editable:
            flags |= Qt.ItemFlag.ItemIsEditable
        return flags

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if index.isValid() and index.internalId() == TOP:
            return self._week_data(index.row(), index.column(), role)
        row = self.row_at(index)
        if row is None:
            return None
        if role in {KIND_ROLE, ENTRY_ROLE}:
            return row.kind if role == KIND_ROLE else row.entry
        if row.kind is RowKind.REST:
            shown = role == Qt.ItemDataRole.DisplayRole and index.column() == COL_DESIGNATION
            return row.text if shown else None
        return None if row.entry is None else self._line_data(row, row.entry, index.column(), role)

    def _week_data(self, row: int, column: int, role: int) -> object:
        week = self._weeks[row].week
        if role == WEEK_ROLE:
            return week
        if role == KIND_ROLE:
            return RowKind.WEEK
        if role == Qt.ItemDataRole.DisplayRole and column == 0:
            return week_title(week)
        return None

    def _line_data(self, row: LedgerRow, entry: TimeEntry, column: int, role: int) -> object:
        if role == Qt.ItemDataRole.DisplayRole:
            return self._display(row, entry, column)
        if role == Qt.ItemDataRole.EditRole:
            return self._edit_text(entry, column)
        if role == DEFAULT_TEXT_ROLE:
            return column == COL_DESIGNATION and not entry.designation_custom
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._tooltip(row, entry, column)
        if role == Qt.ItemDataRole.TextAlignmentRole and column in {COL_HOURS, COL_TOTAL}:
            return ALIGN_RIGHT
        return None

    def _display(self, row: LedgerRow, entry: TimeEntry, column: int) -> str:
        if column == COL_DAY:
            return day_label(entry.day) if row.first_of_day else DITTO
        if column == COL_NUMBER:
            if entry.code is not None:
                return code_info(entry.code).label
            return short_number(entry.project)
        texts = {
            COL_DESIGNATION: entry.designation or self.default_designation(entry) or row.hint,
            COL_TIMES: f"Nuit {night_text(entry.night)}" if entry.night else "",
            COL_HOURS: "" if entry.is_blank else format_hours(entry.hours),
            COL_TOTAL: format_hours(row.day_total) if row.first_of_day and row.day_total else "",
        }
        return texts.get(column, "")

    def _edit_text(self, entry: TimeEntry, column: int) -> str:
        if column == COL_NUMBER:
            return code_info(entry.code).label if entry.code else entry.project
        if column == COL_DESIGNATION:
            return entry.designation
        if column == COL_HOURS:
            return format_hours(entry.hours) if entry.hours else ""
        return ""

    def _tooltip(self, row: LedgerRow, entry: TimeEntry, column: int) -> str | None:
        if column == COL_DAY and row.holiday:
            return f"{row.holiday} (jour férié)"
        if column == COL_DESIGNATION:
            if entry.designation_custom:
                default = self.default_designation(entry)
                suffix = f" Projet : {default}." if default else ""
                return f"Saisie libre : videz la case pour revenir à la désignation.{suffix}"
            return "Désignation du projet, reprise d'office : tapez par-dessus pour la changer."
        if entry.issue:
            return entry.issue
        return None

    def setData(  # noqa: N802
        self,
        index: QModelIndex | QPersistentModelIndex,
        value: Any,  # noqa: ANN401
        role: int = Qt.ItemDataRole.EditRole,
    ) -> bool:
        row = self.row_at(index)
        if role != Qt.ItemDataRole.EditRole or row is None or row.entry is None:
            return False
        edited = self.edited_entry(row.entry, index.column(), str(value or ""))
        if edited is None:
            return False
        if edited == row.entry:
            return True
        if edited.issue and edited != row.entry:
            edited = edited.with_changes(issue="")
        self.replace_entry(edited)
        return True

    # -- lookups --------------------------------------------------------------

    def find_entry(self, entry_id: str) -> QModelIndex:
        for week_row, node in enumerate(self._weeks):
            for row_index, row in enumerate(node.rows):
                if row.entry is not None and row.entry.entry_id == entry_id:
                    return self.index(row_index, COL_NUMBER, self.index(week_row, 0))
        return QModelIndex()

    def find_day(self, day: date) -> QModelIndex:
        for week_row, node in enumerate(self._weeks):
            for row_index, row in enumerate(node.rows):
                if row.entry is not None and row.entry.day == day and row.first_of_day:
                    return self.index(row_index, COL_NUMBER, self.index(week_row, 0))
        return QModelIndex()

    def week_row(self, monday: date) -> int:
        return next((i for i, n in enumerate(self._weeks) if n.week.monday == monday), -1)


# -- painting and editors ---------------------------------------------------------


def _paint_chevron(painter: QPainter, center: QPointF, color: QColor, *, open_: bool) -> None:
    """Draw the fold arrow of a week band: down when open, right when folded."""
    size = CHEVRON_SIZE
    pen = QPen(color)
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    x, y = center.x(), center.y()
    if open_:
        points = [
            QPointF(x - size, y - size / 2),
            QPointF(x, y + size / 2),
            QPointF(x + size, y - size / 2),
        ]
    else:
        points = [
            QPointF(x - size / 2, y - size),
            QPointF(x + size / 2, y),
            QPointF(x - size / 2, y + size),
        ]
    painter.drawPolyline(points)


def _paint_cross(painter: QPainter, center: QPointF, color: QColor) -> None:
    """Draw the « remove this line » cross."""
    pen = QPen(color)
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    arm = 5.0
    x, y = center.x(), center.y()
    painter.drawLine(QPointF(x - arm, y - arm), QPointF(x + arm, y + arm))
    painter.drawLine(QPointF(x - arm, y + arm), QPointF(x + arm, y - arm))


class LedgerDelegate(QStyledItemDelegate):
    """Paints the week bands, the rest bands and night lines; edits numbers and hours."""

    def __init__(self, view: LedgerView) -> None:
        super().__init__(view)
        self._view = view
        self._choices: dict[str, str] = {}
        self._projects = ProjectDirectory()
        self._recents: tuple[tuple[str, str], ...] = ()

    def set_projects(self, projects: ProjectDirectory) -> None:
        self._projects = projects

    def set_recents(self, recents: Sequence[tuple[str, str]]) -> None:
        """Numbers (with their designation) the person used last, offered first."""
        self._recents = tuple(recents)

    def _offer(self, editor: QLineEdit, completer: QCompleter, typed: str) -> None:
        """Fill the list under the number box for ``typed`` and show it."""
        rows = suggest(typed, self._projects, self._recents)
        self._choices = {row.text: row.value for row in rows}
        model = completer.model()
        popup = completer.popup()
        if not isinstance(model, QStringListModel) or popup is None:
            return
        model.setStringList([row.text for row in rows])
        if not rows:
            popup.hide()
            return
        completer.complete()
        if typed.strip() and not is_number_typing(typed):
            # Letters are a search: the best line is ready, Entrée takes it.
            popup.setCurrentIndex(model.index(0, 0))
        else:
            # A number typed stays as typed: no line is taken unless the person picks one.
            popup.setCurrentIndex(QModelIndex())
        del editor

    def createEditor(  # noqa: N802
        self,
        parent: QWidget,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QWidget:
        editor = QLineEdit(parent)
        editor.setFrame(False)
        entry = index.data(ENTRY_ROLE)
        if isinstance(entry, TimeEntry):
            self._view.note_editing(entry.entry_id, index.column())
        editor.setFont(body_font(15))
        if index.column() == COL_NUMBER:
            editor.setPlaceholderText("n° ou nom du chantier")
            completer = QCompleter(QStringListModel(editor), editor)
            # The list is ours (``suggest`` ranks it): the completer only shows it.
            completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
            completer.setMaxVisibleItems(10)
            completer.setWidget(editor)
            editor.setProperty("pf_completer", completer)
            completer.activated.connect(lambda chosen: self._take_choice(editor, chosen))
            editor.textEdited.connect(lambda typed: self._offer(editor, completer, typed))
            popup = completer.popup()
            if popup is not None:
                popup.setFont(body_font(15))
                popup.setMinimumWidth(SUGGESTIONS_WIDTH)
            if isinstance(entry, TimeEntry) and entry.is_blank and self._recents:
                # An empty line first offers the numbers used last: one click to pick one.
                QTimer.singleShot(0, editor, lambda: self._offer_recents(editor, completer))
        elif index.column() == COL_HOURS:
            editor.setValidator(QRegularExpressionValidator(HOURS_TYPING, editor))
            editor.setAlignment(Qt.AlignmentFlag.AlignRight)
        elif index.column() == COL_DESIGNATION:
            model = index.model()
            entry = model.data(index, ENTRY_ROLE) if model is not None else None
            if isinstance(entry, TimeEntry):
                ledger = self._view.ledger_model()
                editor.setPlaceholderText(ledger.default_designation(entry))
        del option
        return editor

    def _offer_recents(self, editor: QLineEdit, completer: QCompleter) -> None:
        if not editor.text():  # Nothing typed meanwhile.
            self._offer(editor, completer, "")

    def _take_choice(self, editor: QLineEdit, chosen: str) -> None:
        value = self._choices.get(chosen)
        if value is not None:
            editor.setText(value)
            self.commitData.emit(editor)
            self.closeEditor.emit(editor, QStyledItemDelegate.EndEditHint.SubmitModelCache)

    def setEditorData(self, editor: QWidget, index: QModelIndex | QPersistentModelIndex) -> None:  # noqa: N802
        if isinstance(editor, QLineEdit):
            editor.setText(str(index.data(Qt.ItemDataRole.EditRole) or ""))
            editor.selectAll()

    def setModelData(  # noqa: N802
        self,
        editor: QWidget,
        model: QAbstractItemModel,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        if not isinstance(editor, QLineEdit):
            return
        text = editor.text()
        completer = editor.property("pf_completer")
        popup = completer.popup() if isinstance(completer, QCompleter) else None
        if popup is not None and popup.isVisible() and popup.currentIndex().isValid():
            # The line highlighted in the list wins over what is typed.
            text = self._choices.get(str(popup.currentIndex().data()), text)
            popup.hide()
        searched = index.column() == COL_NUMBER and text.strip() and not is_number_typing(text)
        if searched and parse_code(text) is None:
            # Letters: a search. Take the single match, else keep the cell as it was.
            matches = self._view.ledger_model().projects.search(text)
            if len(matches) != 1:
                self._view.search_failed.emit(text, len(matches))
                return
            text = matches[0].number
        if not model.setData(index, text, Qt.ItemDataRole.EditRole):
            self._view.refused.emit(index.column(), text)

    def paint(  # noqa: C901, PLR0912
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        kind = index.data(KIND_ROLE)
        theme = current_theme()
        rect = QRectF(option.rect)
        if kind is RowKind.WEEK:
            self._paint_week(painter, rect, index)
            return
        if kind is RowKind.REST:
            painter.save()
            painter.fillRect(rect, theme.color("night-rest", 0.12))
            if index.column() == COL_DESIGNATION:
                painter.setPen(theme.color("night"))
                painter.setFont(body_font(13))
                painter.drawText(
                    rect.adjusted(8, 0, -4, 0),
                    int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                    str(index.data() or ""),
                )
            painter.restore()
            return
        entry = index.data(ENTRY_ROLE)
        model = self._view.ledger_model()
        row = model.row_at(index)
        option_copy = QStyleOptionViewItem(option)
        self.initStyleOption(option_copy, index)
        painter.save()
        night = isinstance(entry, TimeEntry) and entry.night is not None
        if night:
            painter.fillRect(rect, theme.color("night"))
        elif row is not None and (row.warning or (isinstance(entry, TimeEntry) and entry.issue)):
            painter.fillRect(rect, theme.color("err", 0.08))
        if self._view.is_hovered(index):
            painter.fillRect(rect, theme.color("night-ink" if night else "accent", 0.08))
        editable = bool(index.flags() & Qt.ItemFlag.ItemIsEditable)
        current = self._view.currentIndex() == index
        if editable:
            # The spare line under a day's lines stays in the background until used.
            spare = row is not None and row.extra and not current
            box = rect.adjusted(4, 5, -4, -5)
            edge = theme.color("night-ink" if night else "text", 0.10 if spare else 0.22)
            painter.setPen(theme.color("accent") if current else edge)
            if spare:
                painter.setBrush(Qt.BrushStyle.NoBrush)
            else:
                painter.setBrush(
                    theme.color("night-ink", 0.10) if night else theme.color("surface")
                )
            painter.drawRect(box)
        elif option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(rect, theme.color("accent", 0.16))
        text = str(index.data() or "")
        placeholder = ""
        column = index.column()
        if editable and not text:
            placeholder = PLACEHOLDERS.get(column, "")
            if column == COL_NUMBER and row is not None and row.extra:
                placeholder = OTHER_NUMBER
        color = theme.color("night-ink") if night else theme.color("text")
        font = body_font(15)
        if column == COL_ACTION:
            filled = isinstance(entry, TimeEntry) and not entry.is_blank
            if filled:
                hot = self._view.is_hovered(index)
                ink = "night-ink" if night else ("err" if hot else "text")
                _paint_cross(painter, rect.center(), theme.color(ink, 1.0 if hot else 0.35))
            painter.restore()
            return
        if column == COL_DAY:
            if text == DITTO:
                text = ""
            else:
                font = body_font(15, QFont.Weight.DemiBold)
                if row is not None and row.holiday:
                    color = theme.color("absence-ink")
                if isinstance(entry, TimeEntry) and entry.day == self._view.today and not night:
                    pill = rect.adjusted(6, 7, -8, -7)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(theme.color("accent"))
                    painter.drawRect(pill)
                    color = theme.color("bg")
        elif column == COL_NUMBER:
            font = heading_font(17)
            if isinstance(entry, TimeEntry) and entry.code is not None:
                font = body_font(13, QFont.Weight.DemiBold)
                color = theme.color("absence-ink") if code_info(entry.code).absence else color
        elif column == COL_HOURS:
            font = body_font(16, QFont.Weight.Medium)
        elif column == COL_DESIGNATION and index.data(DEFAULT_TEXT_ROLE):
            color = theme.color("night-ink", 0.7) if night else theme.color("text", 0.58)
        elif column == COL_TOTAL:
            font = heading_font(18)
            color = theme.color("moon") if night else theme.color("accent-800")
        if placeholder:
            text, font = placeholder, body_font(13)
            color = theme.color("night-ink", 0.45) if night else theme.color("text", 0.38)
        painter.setFont(font)
        painter.setPen(color)
        align = index.data(Qt.ItemDataRole.TextAlignmentRole) or int(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        elided = painter.fontMetrics().elidedText(
            text, Qt.TextElideMode.ElideRight, int(rect.width()) - 16
        )
        painter.drawText(rect.adjusted(10, 0, -10, 0), int(align), elided)
        if row is not None and row.first_of_day and column == 0:
            painter.setPen(theme.color("text", 0.16))
            painter.drawLine(rect.topLeft(), rect.topRight())
        painter.restore()

    def _paint_week(
        self, painter: QPainter, rect: QRectF, index: QModelIndex | QPersistentModelIndex
    ) -> None:
        week = index.data(WEEK_ROLE)
        if not isinstance(week, WeekSummary) or index.column() != 0:
            return
        theme = current_theme()
        edited = week.monday == self._view.edited_week()
        full = QRectF(self._view.viewport().rect())
        band = QRectF(0, rect.top(), full.width(), rect.height())
        painter.save()
        painter.fillRect(band, theme.color("accent-100" if edited else "surface"))
        if edited:
            painter.fillRect(QRectF(0, rect.top(), 4, rect.height()), theme.color("accent"))
        painter.setPen(theme.color("text", 0.14))
        painter.drawLine(band.bottomLeft(), band.bottomRight())
        ink = theme.color("accent-800") if edited else theme.color("text")
        _paint_chevron(
            painter, QPointF(18, band.center().y()), ink, open_=self._view.isExpanded(index)
        )
        if self._view.is_hovered(index):
            painter.fillRect(band, theme.color("accent", 0.06))
        painter.setFont(heading_font(20 if edited else 17))
        painter.setPen(ink)
        painter.drawText(
            band.adjusted(34, 0, 0, 0),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            week_title(week),
        )
        parts = []
        if week.night_hours or week.evening_hours:
            parts.append(
                f"dont nuit {format_hours(week.night_hours)} h"
                f" · soir {format_hours(week.evening_hours)} h"
            )
        parts.append(f"{format_hours(week.total)} h")
        gap = format_signed(week.delta) if week.counted else "—"
        parts.append(f"{gap} sur 40 h")
        parts.append(f"solde HS {format_hours(week.balance)}")
        painter.setFont(body_font(14, QFont.Weight.Medium))
        painter.setPen(theme.color("err-ink") if week.delta < 0 else ink)
        painter.drawText(
            band.adjusted(0, 0, -16, 0),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
            "    ·    ".join(parts),
        )
        painter.restore()

    def sizeHint(  # noqa: N802
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> Any:  # noqa: ANN401
        size = super().sizeHint(option, index)
        kind = index.data(KIND_ROLE)
        size.setHeight(WEEK_ROW_HEIGHT if kind is RowKind.WEEK else LINE_ROW_HEIGHT)
        if kind is RowKind.REST:
            size.setHeight(26)
        elif kind is RowKind.LINE:
            row = self._view.ledger_model().row_at(index)
            if row is not None and row.extra:
                size.setHeight(SPARE_ROW_HEIGHT)
        return size


EDIT_TRIGGERS: Final = (
    QAbstractItemView.EditTrigger.CurrentChanged
    | QAbstractItemView.EditTrigger.SelectedClicked
    | QAbstractItemView.EditTrigger.DoubleClicked
    | QAbstractItemView.EditTrigger.EditKeyPressed
    | QAbstractItemView.EditTrigger.AnyKeyPressed
)
"""A field opens at the first click, like a form."""


class LedgerView(QTreeView):
    """Tree of weeks; keeps the open weeks and the cursor through every rebuild."""

    night_requested = Signal(object)
    """``(day, entry or None)``: open the night dialog."""
    week_changed = Signal(object)
    """Monday of the week the cursor is in."""
    search_failed = Signal(str, int)
    refused = Signal(int, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._model = LedgerModel(self)
        self.setModel(self._model)
        self._delegate = LedgerDelegate(self)
        self.setItemDelegate(self._delegate)
        self.setUniformRowHeights(False)
        self.setRootIsDecorated(True)
        self.setIndentation(0)
        self.setAllColumnsShowFocus(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(EDIT_TRIGGERS)
        self.setExpandsOnDoubleClick(False)
        self.setMouseTracking(True)
        self._hovered: tuple[int, int] | None = None
        self._scroll = 0
        self._editing: tuple[str, int] | None = None
        self._scroll_request = 0
        """Counts the moves asked for: a scroll position kept from before one is dropped."""
        self.today = date.today()
        self.setAccessibleName("Registre des heures")
        header = self.header()
        header.setStretchLastSection(False)
        for column, width in enumerate(COLUMN_WIDTHS):
            if width:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
                header.resizeSection(column, width)
            else:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self._edited_week: date | None = None
        self._open_weeks: set[date] = set()
        self._cursor: tuple[str, int] | None = None
        self._model.modelAboutToBeReset.connect(self._remember)
        self._model.modelReset.connect(self._restore)
        self.doubleClicked.connect(self._on_double_click)
        self.clicked.connect(self._on_click)

    def ledger_model(self) -> LedgerModel:
        return self._model

    def set_projects(self, projects: ProjectDirectory) -> None:
        self._delegate.set_projects(projects)
        self._model.set_projects(projects)

    def set_recents(self, recents: Sequence[tuple[str, str]]) -> None:
        self._delegate.set_recents(recents)

    def edited_week(self) -> date | None:
        return self._edited_week

    def set_edited_week(self, monday: date, *, fold_others: bool = False) -> None:
        """Open the week of ``monday`` at the top; ``fold_others`` closes the other weeks."""
        self._edited_week = monday_of(monday)
        self._scroll_request += 1
        if fold_others:
            self.collapseAll()
            self._open_weeks = set()
        self._open_weeks.add(self._edited_week)
        row = self._model.week_row(self._edited_week)
        if row >= 0:
            index = self._model.index(row, 0)
            self.expand(index)
            self.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtTop)
            # Once more when the rows just opened or folded are laid out.
            request = self._scroll_request
            QTimer.singleShot(0, self, lambda: self._scroll_week_to_top(request))
        self.viewport().update()
        self.week_changed.emit(self._edited_week)

    def _scroll_week_to_top(self, request: int) -> None:
        if request != self._scroll_request or self._edited_week is None:
            return
        row = self._model.week_row(self._edited_week)
        if row >= 0:
            self.scrollTo(self._model.index(row, 0), QAbstractItemView.ScrollHint.PositionAtTop)

    def select(self, index: QModelIndex, *, edit: bool = False) -> None:
        """Put the cursor on ``index``; the field opens only when ``edit`` is set."""
        if not index.isValid():
            return
        self.setEditTriggers(EDIT_TRIGGERS & ~QAbstractItemView.EditTrigger.CurrentChanged)
        self.setCurrentIndex(index)
        self.setEditTriggers(EDIT_TRIGGERS)
        self.scrollTo(index)
        if edit and index.flags() & Qt.ItemFlag.ItemIsEditable:
            self.edit(index)

    def show_day(self, day: date, *, fold_others: bool = False) -> None:
        self.set_edited_week(day, fold_others=fold_others)
        self.select(self._model.find_day(day))

    def show_entry(self, entry_id: str, *, edit: bool = False) -> None:
        index = self._model.find_entry(entry_id)
        if index.isValid():
            self.expand(index.parent())
            self.select(index, edit=edit)

    def note_editing(self, entry_id: str, column: int) -> None:
        self._editing = (entry_id, column)

    def closeEditor(  # noqa: N802
        self, editor: QWidget, hint: QAbstractItemDelegate.EndEditHint
    ) -> None:
        """After Entrée or Tab, go on to the next field to fill: number, hours, next line."""
        forward = hint in {
            QAbstractItemDelegate.EndEditHint.SubmitModelCache,
            QAbstractItemDelegate.EndEditHint.EditNextItem,
        }
        editing, self._editing = self._editing, None
        super().closeEditor(editor, QAbstractItemDelegate.EndEditHint.NoHint if forward else hint)
        if forward and editing is not None:
            QTimer.singleShot(0, self, lambda: self._advance(*editing))

    def _advance(self, entry_id: str, column: int) -> None:
        index = self._model.find_entry(entry_id)
        entry = index.data(ENTRY_ROLE)
        if not isinstance(entry, TimeEntry):
            return
        absence = entry.code is not None and code_info(entry.code).absence
        to_hours = column in {COL_NUMBER, COL_DESIGNATION} and not entry.is_blank
        if to_hours and entry.night is None and not absence:
            self.select(index.siblingAtColumn(COL_HOURS), edit=True)
            return
        parent = index.parent()
        for row in range(index.row() + 1, self._model.rowCount(parent)):
            target = self._model.index(row, COL_NUMBER, parent)
            if target.flags() & Qt.ItemFlag.ItemIsEditable:
                self.select(target, edit=True)
                return

    def current_entry(self) -> TimeEntry | None:
        entry = self.currentIndex().data(ENTRY_ROLE)
        return entry if isinstance(entry, TimeEntry) else None

    def is_hovered(self, index: QModelIndex | QPersistentModelIndex) -> bool:
        return self._hovered == (int(index.internalId()), index.row())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        index = self.indexAt(event.position().toPoint())
        hovered = (int(index.internalId()), index.row()) if index.isValid() else None
        if hovered != self._hovered:
            self._hovered = hovered
            self.viewport().update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        self._hovered = None
        self.viewport().update()
        super().leaveEvent(event)

    def _on_click(self, index: QModelIndex) -> None:
        """Open or fold a week by its band; remove a line by its cross."""
        if not index.isValid():
            return
        if index.internalId() == TOP:
            self.setExpanded(index, not self.isExpanded(index))
            return
        entry = index.data(ENTRY_ROLE)
        if index.column() == COL_ACTION and isinstance(entry, TimeEntry) and not entry.is_blank:
            self._model.remove_entry(entry.entry_id)

    def _remember(self) -> None:
        self._scroll = self.verticalScrollBar().value()
        self._open_weeks = {
            week.monday
            for row, week in enumerate(self._model.weeks())
            if self.isExpanded(self._model.index(row, 0))
        } | ({self._edited_week} if self._edited_week else set())
        entry = self.current_entry()
        self._cursor = (entry.entry_id, self.currentIndex().column()) if entry else None

    def _restore(self) -> None:
        for row in range(self._model.rowCount()):
            index = self._model.index(row, 0)
            self.setFirstColumnSpanned(row, QModelIndex(), True)  # noqa: FBT003
            week = self._model.week_at(index)
            if week is not None and week.monday in self._open_weeks:
                self.expand(index)
        # The night column only shows for someone who has nights.
        nights = any(entry.night is not None for entry in self._model.sheet.entries)
        self.setColumnHidden(COL_TIMES, not nights)
        if self._cursor is not None:
            found = self._model.find_entry(self._cursor[0])
            if found.isValid():
                # Putting the cursor back must not open an editor by itself.
                self.select(found.siblingAtColumn(self._cursor[1]))
        scroll, request = self._scroll, self._scroll_request
        # Tied to the view: dropped if the view is gone before the event loop runs it,
        # and when a week was asked for meanwhile (another person, « Aujourd'hui »).
        QTimer.singleShot(0, self, lambda: self._restore_scroll(scroll, request))

    def _restore_scroll(self, scroll: int, request: int) -> None:
        if request == self._scroll_request:
            self.verticalScrollBar().setValue(scroll)

    def currentChanged(  # noqa: N802
        self,
        current: QModelIndex | QPersistentModelIndex,
        previous: QModelIndex | QPersistentModelIndex,
    ) -> None:
        super().currentChanged(current, previous)
        week = self._model.week_at(current)
        if week is not None and week.monday != self._edited_week:
            self._edited_week = week.monday
            self.viewport().update()
            self.week_changed.emit(week.monday)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        entry = self.current_entry()
        enter = event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter}
        if enter and event.modifiers() & Qt.KeyboardModifier.ControlModifier and entry:
            self.add_line(entry.day)
            return
        if event.matches(QKeySequence.StandardKey.Delete) and entry and not entry.is_blank:
            self._model.remove_entry(entry.entry_id)
            return
        super().keyPressEvent(event)

    def add_line(self, day: date) -> None:
        """Go to the empty line of ``day`` (there is always one)."""
        blank = self._model.blank_of(day)
        if blank is not None:
            self.show_entry(blank.entry_id, edit=True)

    def _on_double_click(self, index: QModelIndex) -> None:
        entry = index.data(ENTRY_ROLE)
        if index.column() == COL_TIMES and isinstance(entry, TimeEntry):
            self.night_requested.emit((entry.day, entry if entry.night else None))

    def weeks_between(self) -> Sequence[WeekSummary]:
        return self._model.weeks()


def week_range(sheet: PersonSheet, today: date) -> tuple[date, date]:
    """Weeks to show: from the first line (or the year's first week) to next week."""
    start = date(today.year, 1, 1)
    if sheet.entries:
        start = min(start, sheet.entries[0].day)
    end = max(today + timedelta(days=7), sheet.entries[-1].day if sheet.entries else today)
    return monday_of(start), end


__all__ = [
    "EntryCode",
    "LedgerModel",
    "LedgerView",
    "QColor",
    "RowKind",
    "week_range",
    "week_title",
]
