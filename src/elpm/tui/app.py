import asyncio
import queue
import signal
import threading
import time
from datetime import datetime
from pathlib import Path

import psutil
from rich.text import Text
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Input, Static, TabbedContent, TabPane

from elpm.core.network import get_network_connections, get_network_interfaces
from elpm.core.process_actions import (
    change_priority,
    export_processes_csv,
    get_priority_context,
    priority_prompt,
    send_signal,
    send_signal_with_sudo,
    signal_confirmation,
)
from elpm.core.process_tree import collect_process_tree
from elpm.core.sensor import AGENT_AVAILABLE, SensorCore
from elpm.tui.views.activity import ActivityView
from elpm.tui.views.covert import CovertView
from elpm.tui.views.network import NetworkView
from elpm.tui.views.processes import ProcessesView
from elpm.tui.views.system import SystemView
from elpm.tui.views.tree import ProcessTreeView
from elpm.tui.widgets.confirm import ConfirmScreen
from elpm.tui.widgets.details import DetailsScreen
from elpm.tui.widgets.header import HeaderStrip
from elpm.tui.widgets.help import HelpScreen
from elpm.tui.widgets.nice_prompt import NicePromptScreen
from elpm.tui.widgets.save_path import SavePathScreen
from elpm.tui.widgets.statusbar import StatusBar
from models.process_model import get_real_processes


class ELPMApp(App):
    TITLE = "ELPM - Enhanced Linux Process Monitor"
    CSS_PATH = Path(__file__).with_name("elpm.tcss")
    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("p", "toggle_pause", "Pause"),
        Binding("1", "tab_processes", "Processes", show=False),
        Binding("2", "tab_tree", "Process tree", show=False),
        Binding("3", "tab_network", "Network", show=False),
        Binding("4", "tab_system", "System", show=False),
        Binding("5", "tab_activity", "Activity", show=False),
        Binding("6", "tab_covert", "Covert", show=False),
        Binding("k", "signal_term", "SIGTERM", show=False),
        Binding("shift+k", "signal_kill", "SIGKILL", show=False),
        Binding("K", "signal_kill", "SIGKILL", show=False),
        Binding("s", "signal_stop", "SIGSTOP", show=False),
        Binding("c", "signal_continue", "SIGCONT", show=False),
        Binding("n", "change_priority", "Priority"),
        Binding("e", "export_csv", "Export CSV"),
        Binding("x", "clear_history", "Clear history"),
        Binding("enter", "show_details", "Details", show=False),
        Binding("d", "show_details", "Details"),
        Binding("question_mark", "help", "Help"),
    ]

    def __init__(
        self,
        *,
        interval: float = 2.0,
        ascii_mode: bool = False,
        sensor_enabled: bool = True,
    ):
        super().__init__()
        self.interval = interval
        self.ascii_mode = ascii_mode
        self.sensor_enabled = sensor_enabled
        self.paused = False
        self.process_count = 0
        self._refreshing = False
        self._last_disk_io = None
        self._last_net_io = None
        self._last_metric_time = None
        self._last_metrics = None
        self.sensor = None
        self.sensor_thread = None
        self.sensor_events = queue.Queue()
        self._search_history_timer = None
        self._current_search_value = ""
        self._search_value_recorded = False

    def compose(self) -> ComposeResult:
        yield HeaderStrip()
        with TabbedContent(id="main-tabs", initial="processes-tab"):
            yield TabPane(
                "Processes",
                ProcessesView(ascii_mode=self.ascii_mode),
                id="processes-tab",
            )
            yield TabPane("Process Tree", ProcessTreeView(), id="tree-tab")
            yield TabPane("Network", NetworkView(), id="network-tab")
            yield TabPane("System", SystemView(), id="system-tab")
            yield TabPane("Activity", ActivityView(), id="activity-tab")
            yield TabPane("Covert Channel", CovertView(), id="covert-tab")
        yield StatusBar(id="status-bar")
        yield Static(
            Text.assemble(
                (" k SIGTERM ", "white on #283618"),
                (" K SIGKILL ", "white on #F71735"),
                (" s SIGSTOP ", "#1a1a1a on #F3CA40"),
                (" c SIGCONT ", "white on #090446"),
            ),
            id="signal-hints",
        )
        yield Footer()

    def on_mount(self):
        self.query_one(HeaderStrip).set_agent_available(AGENT_AVAILABLE)
        self._poll_timer = self.set_interval(
            self.interval,
            self._tick,
        )
        self.set_interval(0.1, self._drain_sensor_events)
        if self.sensor_enabled:
            self._start_sensor()
        else:
            self._set_sensor_state("off")
        asyncio.create_task(self.refresh_active(force=True))

    def _start_sensor(self):
        self._set_sensor_state("starting")
        self.sensor = SensorCore(
            raw_event_callback=lambda event: None,
            cluster_flagged_callback=self.sensor_events.put,
        )
        self.sensor_thread = threading.Thread(
            target=self._run_sensor,
            name="elpm-sensor",
            daemon=True,
        )
        self.sensor_thread.start()
        self.query_one(HeaderStrip).set_sensor_state("running")

    def _run_sensor(self):
        try:
            self.sensor.run()
        except Exception as error:
            self.sensor_events.put(("error", str(error)))
        else:
            self.sensor_events.put(("stopped", None))

    def _drain_sensor_events(self):
        while True:
            try:
                event = self.sensor_events.get_nowait()
            except queue.Empty:
                break
            if isinstance(event, tuple) and event[0] == "error":
                self._set_sensor_state("error")
                self.notify(f"Sensor failed: {event[1]}", severity="error")
            elif isinstance(event, tuple) and event[0] == "stopped":
                self._set_sensor_state("stopped")
            else:
                self.query_one(CovertView).add_flagged_cluster(event)

    def _set_sensor_state(self, state: str):
        self.query_one(HeaderStrip).set_sensor_state(state)
        self.query_one(CovertView).set_sensor_state(state)

    def _tick(self):
        if not self.paused:
            asyncio.create_task(self.refresh_active())

    async def refresh_active(self, force: bool = False):
        if self._refreshing or (self.paused and not force):
            return
        self._refreshing = True
        try:
            active = self.query_one("#main-tabs", TabbedContent).active
            if (
                active == "processes-tab"
                and not self.query_one(ProcessesView).auto_refresh
                and not force
            ):
                return
            search_text = ""
            if active == "tree-tab":
                tree_view = self.query_one(ProcessTreeView)
                search_text = tree_view.search_value
            result = await asyncio.to_thread(self._collect, active, search_text)
            if active != self.query_one("#main-tabs", TabbedContent).active:
                asyncio.create_task(self.refresh_active(force=True))
                return
            self._apply_collection(active, result)
        except Exception as error:
            self.notify(f"Refresh failed: {error}", severity="error")
        finally:
            self._refreshing = False

    def _collect(self, active, search_text):
        result = {"metrics": self._collect_metrics()}
        if active == "processes-tab":
            result["processes"] = get_real_processes()
        elif active == "tree-tab":
            result["tree"] = collect_process_tree(search_text)
        elif active == "network-tab":
            result["interfaces"] = get_network_interfaces()
            result["connections"] = get_network_connections()
        return result

    def _collect_metrics(self):
        now = time.monotonic()
        disk = psutil.disk_io_counters()
        network = psutil.net_io_counters()
        memory = psutil.virtual_memory()
        cpu = psutil.cpu_percent(interval=None)

        disk_io = "--"
        network_io = "--"
        elapsed = (
            now - self._last_metric_time
            if self._last_metric_time is not None
            else None
        )
        if elapsed and elapsed > 0 and disk and self._last_disk_io:
            delta = (
                disk.read_bytes
                + disk.write_bytes
                - self._last_disk_io.read_bytes
                - self._last_disk_io.write_bytes
            )
            disk_io = f"{max(0, delta) / 1024 / elapsed:.1f} KB/s"
        if elapsed and elapsed > 0 and network and self._last_net_io:
            delta = (
                network.bytes_sent
                + network.bytes_recv
                - self._last_net_io.bytes_sent
                - self._last_net_io.bytes_recv
            )
            network_io = f"{max(0, delta) / 1024 / elapsed:.1f} KB/s"

        self._last_disk_io = disk
        self._last_net_io = network
        self._last_metric_time = now
        return {
            "cpu": cpu,
            "memory": memory.percent,
            "memory_used": memory.used,
            "memory_total": memory.total,
            "disk": psutil.disk_usage("/").percent,
            "disk_io": disk_io,
            "network_io": network_io,
        }

    def _apply_collection(self, active, result):
        metrics = result["metrics"]
        if active == "processes-tab":
            self.process_count = len(result["processes"])
        self._last_metrics = metrics
        self.query_one(HeaderStrip).update_metrics(
            metrics["cpu"],
            metrics["memory"],
            metrics["disk_io"],
            metrics["network_io"],
        )
        self._update_status_bar(metrics)

        if active == "processes-tab":
            processes = result["processes"]
            self.query_one(ProcessesView).set_processes(processes)
        elif active == "tree-tab":
            self.query_one(ProcessTreeView).set_tree(result["tree"])
        elif active == "network-tab":
            self.query_one(NetworkView).update_data(
                result["interfaces"], result["connections"]
            )
        elif active == "system-tab":
            self.query_one(SystemView).update_metrics(metrics)

    def _update_status_bar(self, metrics):
        self.query_one(StatusBar).update_status(
            metrics["cpu"],
            metrics["memory"],
            metrics["memory_used"],
            metrics["memory_total"],
            metrics["disk"],
            self.process_count,
            self.paused,
            self.interval,
        )

    def on_input_changed(self, event):
        input_id = event.input.id
        if input_id == "process-filter":
            view = self.query_one(ProcessesView)
            view.refresh_filter()
            if event.value != self._current_search_value:
                self._current_search_value = event.value
                self._search_value_recorded = False
            if self._search_history_timer is not None:
                self._search_history_timer.stop()
                self._search_history_timer = None
            if event.value.strip() and not self._search_value_recorded:
                self._search_history_timer = self.set_timer(
                    0.8,
                    lambda query=event.value: self._record_search_history(query),
                )
        elif input_id == "tree-filter":
            asyncio.create_task(self.refresh_active(force=True))

    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id == "process-filter":
            if self._search_history_timer is not None:
                self._search_history_timer.stop()
                self._search_history_timer = None
            self._record_search_history(event.value)

    def _record_search_history(self, query: str):
        self._search_history_timer = None
        if query != self._current_search_value or self._search_value_recorded:
            return
        self.query_one(ActivityView).add_search_entry(query)
        self._search_value_recorded = True

    def on_checkbox_changed(self, event):
        if event.checkbox.id == "auto-refresh" and event.value:
            asyncio.create_task(self.refresh_active(force=True))
        elif event.checkbox.id == "show-threads":
            asyncio.create_task(self.refresh_active(force=True))

    def on_tabbed_content_tab_activated(self, event):
        if event.tabbed_content.id == "main-tabs":
            asyncio.create_task(self.refresh_active(force=True))

    def on_button_pressed(self, event):
        actions = {
            "tree-expand": self.query_one(ProcessTreeView).expand_all,
            "tree-collapse": self.query_one(ProcessTreeView).collapse_all,
            "clear-history": self.action_clear_history,
        }
        action = actions.get(event.button.id)
        if action is not None:
            action()

    def action_refresh(self):
        asyncio.create_task(self.refresh_active(force=True))

    def action_toggle_pause(self):
        self.paused = not self.paused
        if self._last_metrics is not None:
            self._update_status_bar(self._last_metrics)
        self.notify("Refresh paused" if self.paused else "Refresh resumed")

    def action_tab_processes(self):
        self._activate_tab("processes-tab")

    def action_tab_tree(self):
        self._activate_tab("tree-tab")

    def action_tab_network(self):
        self._activate_tab("network-tab")

    def action_tab_system(self):
        self._activate_tab("system-tab")

    def action_tab_activity(self):
        self._activate_tab("activity-tab")

    def action_tab_covert(self):
        self._activate_tab("covert-tab")

    def _activate_tab(self, tab_id):
        self.query_one("#main-tabs", TabbedContent).active = tab_id

    def action_signal_term(self):
        self._confirm_signal(signal.SIGTERM, "SIGTERM")

    def action_signal_kill(self):
        self._confirm_signal(signal.SIGKILL, "SIGKILL")

    def action_signal_stop(self):
        self._confirm_signal(signal.SIGSTOP, "SIGSTOP")

    def action_signal_continue(self):
        self._confirm_signal(signal.SIGCONT, "SIGCONT")

    def _confirm_signal(self, signal_number, signal_name):
        process = self.query_one(ProcessesView).selected_process()
        title, message = signal_confirmation(process, signal_name)
        if process is None:
            self.notify(f"{title}: {message}", severity="warning")
            return

        self.push_screen(
            ConfirmScreen(title, message, command=f"PID {process.pid}"),
            lambda confirmed: self._execute_signal(
                confirmed, process, signal_number, signal_name
            ),
        )

    def _execute_signal(self, confirmed, process, signal_number, signal_name):
        if confirmed:
            asyncio.create_task(
                self._perform_signal(process, signal_number, signal_name)
            )

    async def _perform_signal(self, process, signal_number, signal_name, use_sudo=False):
        operation = send_signal_with_sudo if use_sudo else send_signal
        result = await asyncio.to_thread(
            operation, process, signal_number, signal_name
        )
        if result.status == "permission" and not use_sudo:
            self.push_screen(
                ConfirmScreen(result.title, result.message, command="sudo"),
                lambda confirmed: self._execute_sudo_signal(
                    confirmed, process, signal_number, signal_name
                ),
            )
            return
        self._show_operation_result(result)

    def _execute_sudo_signal(self, confirmed, process, signal_number, signal_name):
        if confirmed:
            asyncio.create_task(
                self._perform_signal(
                    process, signal_number, signal_name, use_sudo=True
                )
            )

    def action_change_priority(self):
        asyncio.create_task(self._begin_priority_change())

    async def _begin_priority_change(self):
        process = self.query_one(ProcessesView).selected_process()
        context, result = await asyncio.to_thread(get_priority_context, process)
        if result is not None:
            self._show_operation_result(result)
            return
        self.push_screen(
            NicePromptScreen(
                "Change Priority",
                priority_prompt(context),
                context.current_nice,
            ),
            lambda value: self._apply_priority(context, value),
        )

    def _apply_priority(self, context, value):
        if value is not None:
            asyncio.create_task(self._perform_priority_change(context, value))

    async def _perform_priority_change(self, context, value):
        result = await asyncio.to_thread(change_priority, context, value)
        self._show_operation_result(result)

    def action_export_csv(self):
        filename = f"processes_{datetime.now():%Y%m%d_%H%M%S}.csv"
        self.push_screen(
            SavePathScreen(filename),
            lambda path: self._export_csv(path),
        )

    def _export_csv(self, path):
        if not path:
            return
        processes = list(self.query_one(ProcessesView).visible_processes.values())
        asyncio.create_task(self._perform_export(processes, path))

    async def _perform_export(self, processes, path):
        result = await asyncio.to_thread(export_processes_csv, processes, path)
        self._show_operation_result(result)

    def _show_operation_result(self, result):
        severity = {
            "success": "information",
            "warning": "warning",
            "permission": "warning",
            "error": "error",
        }.get(result.status, "information")
        self.notify(f"{result.title}: {result.message}", severity=severity)
        if result.history_message:
            self.query_one(ActivityView).add_action_entry(
                result.history_message,
                result.history_success,
            )
        if result.refresh:
            self.set_timer(0.5, self._refresh_processes_after_action)

    def _refresh_processes_after_action(self):
        if self.query_one("#main-tabs", TabbedContent).active == "processes-tab":
            asyncio.create_task(self.refresh_active(force=True))

    def action_show_details(self):
        view = self.query_one(ProcessesView)
        if view.wide_layout:
            return
        process = view.selected_process()
        if process is None:
            self.notify("Select a process to view details.", severity="warning")
            return
        self.push_screen(DetailsScreen(process, self.ascii_mode))

    def action_clear_history(self):
        self.query_one(ActivityView).clear_history()
        self.notify("Activity history cleared")

    def action_help(self):
        self.push_screen(HelpScreen())

    def on_unmount(self):
        if self.sensor is not None:
            self.sensor.stop()
        if self.sensor_thread is not None:
            self.sensor_thread.join(timeout=1.0)
