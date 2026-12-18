"""UI-independent process actions and CSV export."""

import csv
import os
import subprocess
from dataclasses import dataclass
from typing import Optional

import psutil

from models.process_model import ProcessModel, format_bytes


@dataclass(frozen=True)
class OperationResult:
    status: str
    title: str
    message: str
    history_message: Optional[str] = None
    history_success: bool = True
    refresh: bool = False


@dataclass(frozen=True)
class PriorityContext:
    process: psutil.Process
    pid: int
    process_name: str
    current_nice: int


def signal_confirmation(process: Optional[ProcessModel], signal_name: str):
    if not process:
        return "No Selection", "Please select a process first"

    proc_name = process.command.split()[0] if process.command else "Unknown"
    return (
        "Confirm Signal",
        f"Send {signal_name} to:\n\n"
        f"PID: {process.pid}\n"
        f"Name: {proc_name}\n\n"
        "Continue?",
    )


def send_signal(
    process: Optional[ProcessModel], signal_number: int, signal_name: str
) -> OperationResult:
    if not process:
        return OperationResult("warning", "No Selection", "Please select a process first")

    pid = process.pid
    proc_name = process.command.split()[0] if process.command else "Unknown"

    try:
        os.kill(pid, signal_number)
        return OperationResult(
            "success",
            "Success",
            f"{signal_name} sent to PID {pid}",
            f"Sent {signal_name} to {proc_name} (PID: {pid})",
            refresh=True,
        )
    except PermissionError:
        return OperationResult(
            "permission",
            "Permission Required",
            "Permission denied. Try with sudo privileges?\n\n"
            "Note: This will prompt for your password in terminal.",
        )
    except ProcessLookupError:
        return OperationResult(
            "error",
            "Error",
            "Process no longer exists",
            f"Failed to send {signal_name} to {proc_name} (PID: {pid}): Process no longer exists",
            history_success=False,
        )
    except Exception as error:
        return OperationResult(
            "error",
            "Error",
            f"Failed to send signal: {str(error)}",
            f"Failed to send {signal_name} to {proc_name} (PID: {pid}): {str(error)}",
            history_success=False,
        )


def send_signal_with_sudo(
    process: ProcessModel, signal_number: int, signal_name: str
) -> OperationResult:
    pid = process.pid
    proc_name = process.command.split()[0] if process.command else "Unknown"

    try:
        result = subprocess.run(
            ["sudo", "kill", f"-{signal_number}", str(pid)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return OperationResult(
                "success",
                "Success",
                f"{signal_name} sent to PID {pid}",
                f"Sent {signal_name} to {proc_name} (PID: {pid}) with sudo",
                refresh=True,
            )
        return OperationResult(
            "error",
            "Error",
            f"Failed: {result.stderr}",
            f"Failed to send {signal_name} to {proc_name} (PID: {pid}): {result.stderr}",
            history_success=False,
        )
    except subprocess.TimeoutExpired:
        return OperationResult("error", "Error", "Command timed out")
    except Exception as error:
        return OperationResult("error", "Error", f"Failed: {str(error)}")


def get_priority_context(
    process: Optional[ProcessModel],
) -> tuple[Optional[PriorityContext], Optional[OperationResult]]:
    if not process:
        return None, OperationResult(
            "warning", "No Selection", "Please select a process first"
        )

    pid = process.pid
    proc_name = process.command.split()[0] if process.command else "Unknown"

    try:
        proc = psutil.Process(pid)
        current_nice = proc.nice()
        return PriorityContext(proc, pid, proc_name, current_nice), None
    except Exception as error:
        return None, OperationResult(
            "error", "Error", f"Cannot get current priority: {str(error)}"
        )


def priority_prompt(context: PriorityContext) -> str:
    return (
        f"Current nice value for {context.process_name} (PID: {context.pid}): "
        f"{context.current_nice}\n\n"
        "Enter new nice value (-20 to 19, lower = higher priority):"
    )


def change_priority(context: PriorityContext, new_nice: int) -> OperationResult:
    pid = context.pid
    proc_name = context.process_name

    try:
        context.process.nice(new_nice)
        return OperationResult(
            "success",
            "Success",
            f"Changed priority of {proc_name} (PID: {pid}) to {new_nice}",
            f"Changed priority of {proc_name} (PID: {pid}) to {new_nice}",
            refresh=True,
        )
    except PermissionError:
        return OperationResult(
            "error",
            "Permission Denied",
            "Cannot change process priority. Try running as root or with sudo.",
            f"Failed to change priority of {proc_name} (PID: {pid}): Permission denied",
            history_success=False,
        )
    except Exception as error:
        return OperationResult(
            "error",
            "Error",
            f"Failed to change priority: {str(error)}",
            f"Failed to change priority of {proc_name} (PID: {pid}): {str(error)}",
            history_success=False,
        )


def export_processes_csv(processes, filename: str) -> OperationResult:
    try:
        with open(filename, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "PID",
                    "User",
                    "CPU%",
                    "MEM%",
                    "VSZ",
                    "RSS",
                    "Status",
                    "Threads",
                    "Priority",
                    "Command",
                ]
            )

            for process in processes:
                writer.writerow(
                    [
                        process.pid,
                        process.user,
                        f"{process.cpu:.1f}",
                        f"{process.mem:.1f}",
                        format_bytes(process.vsz),
                        format_bytes(process.rss),
                        process.status,
                        process.threads,
                        process.priority,
                        process.command,
                    ]
                )

        return OperationResult(
            "success",
            "Success",
            f"Exported {len(processes)} processes to:\n{filename}",
        )
    except Exception as error:
        return OperationResult("error", "Error", f"Failed to export: {str(error)}")
