"""UI-independent process detail formatting and color rules."""

from dataclasses import dataclass
from typing import Union

from models.process_model import ProcessModel, format_bytes


@dataclass(frozen=True)
class DetailRow:
    label: str
    value: str
    color: str = "#e0e0e0"


@dataclass(frozen=True)
class DetailProgress:
    value: float
    color: str


@dataclass(frozen=True)
class DetailText:
    value: str
    color: str
    kind: str


DetailItem = Union[DetailRow, DetailProgress, DetailText]


@dataclass(frozen=True)
class DetailSection:
    title: str
    color: str
    items: tuple[DetailItem, ...]


def get_cpu_color(cpu):
    if cpu > 70:
        return "#ff6b6b"
    elif cpu > 40:
        return "#ffd93d"
    else:
        return "#51cf66"


def get_status_color(status):
    status_colors = {
        "running": "#51cf66",
        "sleeping": "#4ecdc4",
        "zombie": "#ff6b6b",
        "stopped": "#ffd93d",
        "dead": "#ff6b6b",
        "disk-sleep": "#4ecdc4",
        "idle": "#a0a0a0",
    }
    return status_colors.get(status, "#e0e0e0")


def build_process_details(process: ProcessModel) -> tuple[DetailSection, ...]:
    p = process
    proc_name = p.command.split()[0] if p.command else "Unknown"
    user_color = "#ff6347" if p.user == "root" else "#e0e0e0"
    priority_color = (
        "#51cf66" if p.priority < 0 else "#a0a0a0" if p.priority == 0 else "#ff6b6b"
    )
    cpu_color = get_cpu_color(p.cpu)
    mem_color = "#ff6b6b" if p.mem > 10 else "#51cf66"
    cpu_time_text = f"user={p.cpu_time_user:.1f}s sys={p.cpu_time_sys:.1f}s"

    return (
        DetailSection(
            "Process Information",
            "#00d4ff",
            (
                DetailRow("PID:", str(p.pid)),
                DetailRow("Name:", proc_name),
                DetailRow("Status:", p.status, get_status_color(p.status)),
                DetailRow("User:", p.user, user_color),
                DetailRow("Parent PID:", str(p.ppid), "#00d4ff"),
            ),
        ),
        DetailSection(
            "Resource Usage",
            "#ffd93d",
            (
                DetailRow("CPU:", f"{p.cpu:.1f}%", cpu_color),
                DetailProgress(p.cpu, cpu_color),
                DetailRow("Memory:", f"{p.mem:.1f}%"),
                DetailProgress(p.mem, mem_color),
                DetailRow("Memory RSS:", format_bytes(p.rss)),
                DetailRow("Memory VSZ:", format_bytes(p.vsz)),
                DetailRow("Threads:", str(p.threads)),
                DetailRow("Priority (Nice):", str(p.priority), priority_color),
            ),
        ),
        DetailSection(
            "Timing",
            "#51cf66",
            (
                DetailRow("Created:", p.created),
                DetailRow("CPU Time:", cpu_time_text),
            ),
        ),
        DetailSection(
            "Command",
            "#7c3aed",
            (DetailText(p.command, "#e0e0e0", "command"),),
        ),
        DetailSection(
            "Working Directory",
            "#00d4ff",
            (DetailText(p.cwd, "#a0a0a0", "cwd"),),
        ),
        DetailSection(
            "Files & Connections",
            "#ffa500",
            (
                DetailRow("Open files:", str(p.open_files)),
                DetailRow("Network connections:", str(p.network_conns)),
            ),
        ),
    )
