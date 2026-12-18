from textual.containers import Grid
from textual.widgets import Static


class SystemView(Grid):
    def __init__(self):
        super().__init__(id="system-view")

    def compose(self):
        yield Static("CPU: --", id="system-cpu", classes="metric-card")
        yield Static("Memory: --", id="system-memory", classes="metric-card")
        yield Static("Disk I/O: --", id="system-disk", classes="metric-card")
        yield Static("Network I/O: --", id="system-network", classes="metric-card")
        yield Static(
            "System metrics are current values; graph history is not available in the shared core.",
            id="system-note",
            classes="system-note",
        )

    def update_metrics(self, metrics):
        self.query_one("#system-cpu", Static).update(
            f"CPU\n{metrics['cpu']:.1f}%"
        )
        self.query_one("#system-memory", Static).update(
            f"Memory\n{metrics['memory']:.1f}% "
            f"({metrics['memory_used'] / 1024**3:.1f}/"
            f"{metrics['memory_total'] / 1024**3:.1f} GB)"
        )
        self.query_one("#system-disk", Static).update(
            f"Disk I/O\n{metrics['disk_io']}"
        )
        self.query_one("#system-network", Static).update(
            f"Network I/O\n{metrics['network_io']}"
        )
