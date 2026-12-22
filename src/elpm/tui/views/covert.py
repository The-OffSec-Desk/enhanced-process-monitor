from textual.containers import Vertical
from textual.widgets import DataTable, Static


class CovertView(Vertical):
    def __init__(self):
        super().__init__(id="covert-view")

    def compose(self):
        yield Static("Flagged permission-bit clusters", classes="pane-title")
        yield Static("No clusters flagged. Sensor: starting", id="covert-empty")
        yield DataTable(id="covert-table", cursor_type="row")

    def on_mount(self):
        table = self.query_one("#covert-table", DataTable)
        for label in (
            "Path",
            "Event count",
            "Exec-bit oscillations",
            "Distinct PIDs",
            "Tier",
        ):
            table.add_column(label, key=label)

    def set_sensor_state(self, state: str):
        empty = self.query_one("#covert-empty", Static)
        empty.update(f"No clusters flagged. Sensor: {state}")
        empty.display = self.query_one("#covert-table", DataTable).row_count == 0

    def add_flagged_cluster(self, cluster: dict):
        table = self.query_one("#covert-table", DataTable)
        table.add_row(
            cluster["path"],
            str(cluster["event_count"]),
            str(cluster["exec_bit_oscillations"]),
            str(cluster["distinct_pids"]),
            cluster.get("tier", {}).get("label", "?"),
        )
        self.query_one("#covert-empty", Static).display = False
