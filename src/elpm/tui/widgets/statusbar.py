from datetime import datetime

from textual.widgets import Static


class StatusBar(Static):
    def update_status(
        self,
        cpu: float,
        memory: float,
        memory_used: int,
        memory_total: int,
        disk: float,
        process_count: int,
        paused: bool,
        interval: float,
    ):
        memory_used_gb = memory_used / (1024**3)
        memory_total_gb = memory_total / (1024**3)
        refresh_state = "paused" if paused else f"{interval:g}s"
        self.update(
            f"CPU {cpu:.1f}% | Memory {memory:.1f}% "
            f"({memory_used_gb:.1f}/{memory_total_gb:.1f} GB) | "
            f"Disk {disk:.1f}% | Processes: {process_count} | "
            f"{datetime.now():%H:%M:%S} | "
            f"r refresh  p {refresh_state}  k/K/s/c/n actions  ? help  q quit"
        )
