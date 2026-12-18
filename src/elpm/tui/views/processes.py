from rich.text import Text
from textual.containers import Horizontal, Vertical
from textual.events import Resize
from textual.widgets import Checkbox, DataTable, Input, Select

from elpm.core.process_details import get_cpu_color, get_status_color
from elpm.tui.widgets.details import DetailsPane
from models.process_model import ProcessModel, format_bytes


class ProcessesView(Vertical):
    def __init__(self, *, ascii_mode: bool = False):
        super().__init__(id="processes-view")
        self.ascii_mode = ascii_mode
        self.processes: dict[int, ProcessModel] = {}
        self.visible_processes: dict[int, ProcessModel] = {}
        self.displayed_cells: dict[int, tuple[tuple[str, str], ...]] = {}
        self.table_pids: set[int] = set()
        self.column_keys = {}
        self.auto_refresh_enabled = True
        self.wide_layout = False
        self.compact_controls = None

    def compose(self):
        yield Horizontal(
            Select(
                [("CPU%", "CPU%"), ("Memory%", "Memory%"), ("PID", "PID"), ("Name", "Name")],
                value="CPU%",
                id="process-sort",
            ),
            Checkbox(
                "Root only",
                id="root-only",
                compact=True,
                tooltip="Root only",
            ),
            Checkbox(
                "Hide kernel threads",
                id="hide-kernel",
                compact=True,
                tooltip="Hide kernel threads",
            ),
            Checkbox(
                "Auto-refresh",
                value=True,
                id="auto-refresh",
                compact=True,
                tooltip="Auto-refresh",
            ),
            Input(
                placeholder="Filter by name, PID, user, or command...",
                id="process-filter",
            ),
            id="process-controls",
        )
        yield Horizontal(
            DataTable(id="process-table", cursor_type="row", zebra_stripes=True),
            DetailsPane(id="details-pane"),
            id="process-layout",
        )

    def on_mount(self):
        table = self.query_one("#process-table", DataTable)
        widths = {
            "PID": 8,
            "User": 14,
            "CPU%": 9,
            "MEM%": 9,
            "VSZ": 11,
            "RSS": 11,
            "Status": 12,
            "Threads": 9,
            "Priority": 10,
            "Command": None,
        }
        for label, width in widths.items():
            self.column_keys[label] = table.add_column(label, key=label, width=width)
        self._set_layout(self.size.width)

    def on_resize(self, event: Resize):
        self._set_layout(event.size.width)

    def _set_layout(self, width: int):
        self.wide_layout = width >= 120
        if self.wide_layout:
            self.add_class("wide-layout")
        else:
            self.remove_class("wide-layout")
        compact_controls = width < 76
        if self.compact_controls != compact_controls:
            labels = (
                ("#root-only", "Root" if compact_controls else "Root only"),
                (
                    "#hide-kernel",
                    "Hide kernel" if compact_controls else "Hide kernel threads",
                ),
                ("#auto-refresh", "Auto" if compact_controls else "Auto-refresh"),
            )
            for selector, label in labels:
                self.query_one(selector, Checkbox).label = label
            self.compact_controls = compact_controls

    @property
    def auto_refresh(self) -> bool:
        return self.auto_refresh_enabled

    @property
    def filter_value(self) -> str:
        return self.query_one("#process-filter", Input).value

    def set_processes(self, processes: list[ProcessModel]):
        self.processes = {process.pid: process for process in processes}
        self._sync_table()

    def refresh_filter(self):
        self._sync_table()

    def selected_pid(self):
        table = self.query_one("#process-table", DataTable)
        if table.row_count == 0:
            return None
        row = table.cursor_row
        if row < 0 or row >= table.row_count:
            return None
        value = table.get_row_at(row)[0]
        return int(value.plain if isinstance(value, Text) else value)

    def selected_process(self):
        pid = self.selected_pid()
        return self.visible_processes.get(pid) if pid is not None else None

    def _values(self, process: ProcessModel):
        cpu_color = get_cpu_color(process.cpu)
        if process.cpu > 70:
            cpu_color = f"{cpu_color} on #3a1515"
        status_color = get_status_color(process.status)
        memory_color = "#e0e0e0 on #3a1515" if process.mem > 10 else "#e0e0e0"
        priority_color = (
            "#51cf66"
            if process.priority < 0
            else "#a0a0a0"
            if process.priority == 0
            else "#ff6b6b"
        )
        cells = (
            (str(process.pid), "#e0e0e0"),
            (process.user[:15], "#ff6347" if process.user == "root" else "#e0e0e0"),
            (f"{process.cpu:.1f}", cpu_color),
            (f"{process.mem:.1f}", memory_color),
            (format_bytes(process.vsz), "#a0a0a0"),
            (format_bytes(process.rss), "#a0a0a0"),
            (process.status, status_color),
            (str(process.threads), "#e0e0e0"),
            (str(process.priority), priority_color),
            (process.command[:80], "#e0e0e0"),
        )
        return cells

    def _filtered_processes(self):
        filtered = list(self.processes.values())
        if self.query_one("#root-only", Checkbox).value:
            filtered = [process for process in filtered if process.user == "root"]
        if self.query_one("#hide-kernel", Checkbox).value:
            filtered = [
                process
                for process in filtered
                if not process.command.startswith("[")
            ]

        query = self.filter_value.lower()
        if query:
            filtered = [
                process
                for process in filtered
                if query in process.command.lower()
                or query in str(process.pid)
                or query in process.user.lower()
            ]

        sort_by = self.query_one("#process-sort", Select).value
        if sort_by == "CPU%":
            filtered.sort(key=lambda process: process.cpu, reverse=True)
        elif sort_by == "Memory%":
            filtered.sort(key=lambda process: process.mem, reverse=True)
        elif sort_by == "PID":
            filtered.sort(key=lambda process: process.pid)
        elif sort_by == "Name":
            filtered.sort(key=lambda process: process.command.lower())
        return filtered

    def _sync_table(self):
        table = self.query_one("#process-table", DataTable)
        selected_pid = self.selected_pid()
        cursor_screen_row = max(0, table.cursor_row - int(table.scroll_y))
        filtered = self._filtered_processes()
        desired = {process.pid: process for process in filtered}
        desired_pids = set(desired)

        for pid in self.table_pids - desired_pids:
            table.remove_row(str(pid))
            self.displayed_cells.pop(pid, None)

        for process in filtered:
            cells = self._values(process)
            rendered = tuple(Text(value, style=color) for value, color in cells)
            if process.pid not in self.table_pids:
                table.add_row(*rendered, key=str(process.pid))
            elif self.displayed_cells.get(process.pid) != cells:
                for column, cell in zip(self.column_keys.values(), rendered):
                    table.update_cell(str(process.pid), column, cell)
            self.displayed_cells[process.pid] = cells

        self.table_pids = desired_pids
        self.visible_processes = desired
        sort_by = self.query_one("#process-sort", Select).value
        sort_columns = {
            "CPU%": ("CPU%", float, True),
            "Memory%": ("MEM%", float, True),
            "PID": ("PID", int, False),
            "Name": ("Command", str.lower, False),
        }
        column_name, converter, reverse = sort_columns[sort_by]

        def sort_value(value):
            raw = value.plain if isinstance(value, Text) else str(value)
            return converter(raw)

        table.sort(self.column_keys[column_name], key=sort_value, reverse=reverse)

        if table.row_count:
            if selected_pid in desired:
                row = table.get_row_index(str(selected_pid))
            else:
                row = min(max(table.cursor_row, 0), table.row_count - 1)
            cursor_screen_row = min(
                cursor_screen_row,
                max(0, table.size.height - 1),
            )
            table.move_cursor(row=row, scroll=False)
            table.scroll_to(
                y=max(0, row - cursor_screen_row),
                animate=False,
                immediate=True,
            )
            self._show_details(self.visible_processes.get(self.selected_pid()))
        else:
            self.query_one(DetailsPane).show_process(None, self.ascii_mode)

    def _show_details(self, process):
        self.query_one(DetailsPane).show_process(process, self.ascii_mode)

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted):
        if event.data_table.id == "process-table" and event.row_key is not None:
            pid = int(str(event.row_key.value))
            self._show_details(self.visible_processes.get(pid))

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == "process-sort":
            self._sync_table()

    def on_checkbox_changed(self, event: Checkbox.Changed):
        if event.checkbox.id == "auto-refresh":
            self.auto_refresh_enabled = event.value
        elif event.checkbox.id in {"root-only", "hide-kernel"}:
            self._sync_table()
