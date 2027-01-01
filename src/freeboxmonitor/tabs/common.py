"""Cells and device selection shared by the tabs."""
from PyQt6 import QtCore, QtWidgets

from freeboxmonitor.app import LmQtTools
from freeboxmonitor.app.LmTheme import LmTheme
from freeboxmonitor.app.LmTableWidget import NumericSortItem
from freeboxmonitor.app.lang import lx


def item(text, sort_value=None):
    if sort_value is None:
        return QtWidgets.QTableWidgetItem(text)
    cell = NumericSortItem(text)
    cell.setData(QtCore.Qt.ItemDataRole.UserRole, sort_value)
    return cell


def name_item(local_name):
    if local_name:
        return item(local_name)
    cell = item(lx("UNKNOWN"))
    if LmTheme.Modern:
        cell.setData(LmQtTools.ItemDataRole.BadgeRole, True)
    return cell


def selected_id(table):
    """Device id (hidden column 0) of the selected row, None without selection."""
    rows = table.selectionModel().selectedRows()
    return table.item(rows[0].row(), 0).text() if rows else None


def find_row(table, device_id):
    return next((r for r in range(table.rowCount()) if table.item(r, 0).text() == device_id), -1)


def sync_rows(table, devices, fill):
    """Update the table in place so that sort order and selection survive a refresh."""
    table.setSortingEnabled(False)
    ids = {d.id for d in devices}
    if selected_id(table) not in ids:
        # Qt would move the selection to a neighbour: actions must never change target by themselves
        table.clearSelection()
        table.setCurrentCell(-1, -1)
    for row in reversed(range(table.rowCount())):
        if table.item(row, 0).text() not in ids:
            table.removeRow(row)
    for d in devices:
        row = find_row(table, d.id)
        if row < 0:
            row = table.rowCount()
            table.insertRow(row)
            table.setItem(row, 0, item(d.id))
        fill(table, row, d)
    table.setSortingEnabled(True)
