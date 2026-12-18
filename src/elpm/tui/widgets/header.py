from collections import deque

from textual.containers import Horizontal, Vertical
from textual.widgets import Sparkline, Static

from elpm import __version__


class HeaderStrip(Vertical):
    def __init__(self):
        super().__init__()
        self.cpu_samples = deque(maxlen=60)
        self.memory_samples = deque(maxlen=60)

    def compose(self):
        yield Horizontal(
            Static(f"ELPM v{__version__}", id="brand"),
            Static("sensor: starting", id="sensor-state"),
            Static("agent: on", id="agent-state"),
            id="branding-row",
        )
        yield Horizontal(
            Horizontal(
                Static("CPU: --", id="metric-cpu"),
                Sparkline(id="cpu-sparkline", min_color="#51cf66", max_color="#ff6b6b"),
                classes="metric-spark-group",
            ),
            Horizontal(
                Static("MEM: --", id="metric-memory"),
                Sparkline(
                    id="memory-sparkline",
                    min_color="#51cf66",
                    max_color="#ff6b6b",
                ),
                classes="metric-spark-group",
            ),
            Static("DISK I/O: --", id="metric-disk"),
            Static("NET I/O: --", id="metric-network"),
            id="metrics-row",
        )

    def set_sensor_state(self, state: str):
        self.query_one("#sensor-state", Static).update(f"sensor: {state}")

    def set_agent_available(self, available: bool):
        state = "on" if available else "off"
        self.query_one("#agent-state", Static).update(f"agent: {state}")

    def update_metrics(self, cpu: float, memory: float, disk_io: str, net_io: str):
        self.cpu_samples.append(cpu)
        self.memory_samples.append(memory)
        self.query_one("#metric-cpu", Static).update(f"CPU: {cpu:.1f}%")
        self.query_one("#metric-memory", Static).update(f"MEM: {memory:.1f}%")
        self.query_one("#metric-disk", Static).update(f"DISK I/O: {disk_io}")
        self.query_one("#metric-network", Static).update(f"NET I/O: {net_io}")
        self.query_one("#cpu-sparkline", Sparkline).data = list(self.cpu_samples)
        self.query_one("#memory-sparkline", Sparkline).data = list(self.memory_samples)
