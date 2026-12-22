#!/usr/bin/env python3
"""Compare extracted core behavior with the pre-extraction GUI implementation."""

import contextlib
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import types
from unittest import mock
from datetime import datetime as PythonDateTime
from types import SimpleNamespace

import psutil


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
BASELINE = "de8f683"
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(SRC))

from PyQt6.QtWidgets import QApplication, QFileDialog, QMessageBox, QProgressBar, QLabel
from PyQt6.QtWidgets import QInputDialog

from elpm.core.process_actions import (
    change_priority,
    export_processes_csv,
    get_priority_context,
    send_signal,
    send_signal_with_sudo,
)
from elpm.core.process_details import build_process_details
from elpm.core import activity as core_activity
from elpm.core.network import get_network_connections, get_network_interfaces
from elpm.core.process_tree import collect_process_tree
from elpm.core import sensor as sensor_core
from elpm.core.sensor import SensorCore
from gui.views.processes_view import ProcessesView
from gui.views.network_view import NetworkView
from gui.views.process_tree_view import ProcessTreeView
from gui.views.history_view import HistoryView
from models.process_model import ProcessModel


class History:
    def __init__(self):
        self.entries = []

    def add_action_entry(self, message, success=True):
        self.entries.append((message, success))


def load_baseline_module(path, module_name):
    source = subprocess.run(
        ["git", "show", f"{BASELINE}:{path}"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    module = types.ModuleType(module_name)
    module.__file__ = f"{BASELINE}:{path}"
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


def sample_process():
    return ProcessModel(
        pid=987654,
        user="root",
        cpu=72.5,
        mem=12.5,
        vsz=2097152,
        rss=1048576,
        status="running",
        threads=3,
        command="/usr/bin/example --flag value",
        ppid=1,
        created="2026-01-02 03:04:05",
        cpu_time_user=12.34,
        cpu_time_sys=5.67,
        cwd="/tmp/example",
        open_files=4,
        network_conns=2,
        priority=-2,
    )


def make_view(view_class):
    view = view_class()
    view.refresh_timer.stop()
    view.filtered_processes = [sample_process()]
    view.selected_process = sample_process()
    return view


def verify_csv(legacy_module):
    process = sample_process()
    old_view = make_view(legacy_module.ProcessesView)
    new_view = make_view(ProcessesView)
    old_view.filtered_processes = [process]
    new_view.filtered_processes = [process]

    with tempfile.TemporaryDirectory() as temp_dir:
        csv_path = os.path.join(temp_dir, "processes.csv")
        information_calls = []
        with (
            mock.patch.object(
                QFileDialog,
                "getSaveFileName",
                side_effect=[(csv_path, ""), (csv_path, "")],
            ),
            mock.patch.object(
                QMessageBox,
                "information",
                side_effect=lambda *args: information_calls.append(args[1:]),
            ),
            mock.patch.object(QMessageBox, "critical"),
        ):
            old_view.export_csv()
            old_bytes = Path(csv_path).read_bytes()
            new_view.export_csv()

        assert old_bytes == Path(csv_path).read_bytes()
        assert information_calls[0] == information_calls[1]
        result = export_processes_csv([process], csv_path)
        assert result.message == information_calls[1][1]
        with (
            mock.patch.object(
                QFileDialog,
                "getSaveFileName",
                return_value=(temp_dir, ""),
            ),
            mock.patch.object(QMessageBox, "critical") as critical,
        ):
            old_view.export_csv()
        result = export_processes_csv([process], temp_dir)
        assert critical.call_args.args[1:] == (result.title, result.message)

    old_view.close()
    new_view.close()


def verify_signal(legacy_module):
    process = sample_process()
    old_view = make_view(legacy_module.ProcessesView)
    old_view.selected_process = process
    old_view.history_callback = History()

    with (
        mock.patch.object(
            QMessageBox,
            "question",
            return_value=QMessageBox.StandardButton.Yes,
        ),
        mock.patch.object(QMessageBox, "information") as information,
        mock.patch.object(QMessageBox, "critical"),
        mock.patch("os.kill") as kill,
    ):
        old_view.send_signal(signal.SIGTERM, "SIGTERM")
        result = send_signal(process, signal.SIGTERM, "SIGTERM")

    assert kill.call_count == 2
    assert result.status == "success"
    assert information.call_args.args[1:] == (result.title, result.message)
    assert old_view.history_callback.entries == [
        (result.history_message, result.history_success)
    ]

    with (
        mock.patch.object(
            QMessageBox,
            "question",
            side_effect=[
                QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.No,
            ],
        ) as question,
        mock.patch.object(QMessageBox, "critical"),
        mock.patch("os.kill", side_effect=PermissionError("denied")),
    ):
        old_view.send_signal(signal.SIGKILL, "SIGKILL")
        result = send_signal(process, signal.SIGKILL, "SIGKILL")

    assert result.status == "permission"
    assert question.call_args_list[1].args[1:3] == (result.title, result.message)

    completed = subprocess.CompletedProcess([], 1, "", "sudo failure")
    with (
        mock.patch.object(
            QMessageBox,
            "question",
            side_effect=[
                QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Yes,
            ],
        ),
        mock.patch.object(QMessageBox, "critical") as critical,
        mock.patch("os.kill", side_effect=PermissionError("denied")),
        mock.patch("subprocess.run", return_value=completed),
    ):
        old_view.send_signal(signal.SIGKILL, "SIGKILL")
        result = send_signal_with_sudo(process, signal.SIGKILL, "SIGKILL")

    assert critical.call_args.args[1:] == (result.title, result.message)

    old_view.history_callback.entries.clear()
    with (
        mock.patch.object(
            QMessageBox,
            "question",
            return_value=QMessageBox.StandardButton.Yes,
        ),
        mock.patch.object(QMessageBox, "critical") as critical,
        mock.patch("os.kill", side_effect=ProcessLookupError()),
    ):
        old_view.send_signal(signal.SIGTERM, "SIGTERM")
        result = send_signal(process, signal.SIGTERM, "SIGTERM")

    assert critical.call_args.args[1:] == (result.title, result.message)
    assert old_view.history_callback.entries == [
        (result.history_message, result.history_success)
    ]
    old_view.close()


def verify_priority(legacy_module):
    process = sample_process()
    old_view = make_view(legacy_module.ProcessesView)
    old_view.selected_process = process
    old_view.history_callback = History()
    process_handle = mock.Mock()
    process_handle.nice.return_value = 5

    with (
        mock.patch("psutil.Process", return_value=process_handle),
        mock.patch.object(QInputDialog, "getInt", return_value=(4, True)),
        mock.patch.object(QMessageBox, "information") as information,
        mock.patch.object(QMessageBox, "critical"),
    ):
        old_view.change_priority()
        context, error = get_priority_context(process)
        assert error is None, error.message if error else "Unexpected priority error"
        result = change_priority(context, 4)

    assert information.call_args.args[1:] == (result.title, result.message)
    assert old_view.history_callback.entries == [
        (result.history_message, result.history_success)
    ]

    old_view.history_callback.entries.clear()
    with (
        mock.patch("psutil.Process", side_effect=psutil.NoSuchProcess(process.pid)),
        mock.patch.object(QMessageBox, "critical") as critical,
    ):
        old_view.change_priority()
        context, result = get_priority_context(process)

    assert context is None
    assert critical.call_args.args[1:] == (result.title, result.message)

    def deny_priority_change(*args):
        if args:
            raise PermissionError("denied")
        return 5

    process_handle.nice.side_effect = deny_priority_change
    old_view.history_callback.entries.clear()
    with (
        mock.patch("psutil.Process", return_value=process_handle),
        mock.patch.object(QInputDialog, "getInt", return_value=(4, True)),
        mock.patch.object(QMessageBox, "critical") as critical,
    ):
        old_view.change_priority()
        context, error = get_priority_context(process)
        assert error is None, error.message if error else "Unexpected priority error"
        result = change_priority(context, 4)

    assert critical.call_args.args[1:] == (result.title, result.message)
    assert old_view.history_callback.entries == [
        (result.history_message, result.history_success)
    ]
    old_view.close()


def detail_signature(view):
    labels = [
        (label.text(), label.styleSheet(), label.wordWrap())
        for label in view.details_widget.findChildren(QLabel)
    ]
    progress = [
        (bar.value(), bar.styleSheet())
        for bar in view.details_widget.findChildren(QProgressBar)
    ]
    return labels, progress


def verify_details(legacy_module):
    process = sample_process()
    old_view = make_view(legacy_module.ProcessesView)
    new_view = make_view(ProcessesView)
    old_view.selected_process = process
    new_view.selected_process = process

    old_view.update_details_panel()
    new_view.update_details_panel()

    assert detail_signature(old_view) == detail_signature(new_view)
    assert build_process_details(process)
    old_view.close()
    new_view.close()


def sensor_lines():
    events = []
    modes = ["0644", "0755", "0644", "0755", "0644"]
    for index, mode in enumerate(modes):
        if index == 1:
            events.append(
                {
                    "event": "exec",
                    "comm": "/tmp/example",
                    "mode": "0755",
                    "pid": 42,
                    "ts": 1.5,
                }
            )
        events.append(
            {
                "event": "chmod",
                "comm": "/tmp/example",
                "mode": mode,
                "pid": 42 + index % 2,
                "ts": float(index + 1),
            }
        )
    return [json.dumps(event) for event in events]


class FakePopen:
    def __init__(self, lines):
        self.stdout = iter(lines)


def verify_sensor(legacy_module):
    lines = sensor_lines()

    def classifier(cluster):
        return {"label": "needs_review", "explanation": "verification"}

    old_events = []
    legacy_module.classify_cluster = classifier
    old_worker = legacy_module.SensorWorker()
    old_worker.raw_event.connect(lambda event: old_events.append(("raw", event)))
    old_worker.cluster_flagged.connect(
        lambda cluster: old_events.append(("cluster", cluster))
    )
    with (
        mock.patch.object(
            legacy_module.subprocess,
            "Popen",
            side_effect=lambda *args, **kwargs: FakePopen(lines),
        ),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        old_worker.run()

    new_events = []
    new_core = SensorCore(
        raw_event_callback=lambda event: new_events.append(("raw", event)),
        cluster_flagged_callback=lambda cluster: new_events.append(
            ("cluster", cluster)
        ),
        classifier=classifier,
    )
    with (
        mock.patch.object(
            sensor_core.subprocess,
            "Popen",
            side_effect=lambda *args, **kwargs: FakePopen(lines),
        ),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        new_core.run()

    assert old_events == new_events
    assert any(event_type == "cluster" for event_type, _ in new_events)
    old_worker.deleteLater()


def table_rows(table):
    return [
        tuple(table.item(row, column).text() for column in range(table.columnCount()))
        for row in range(table.rowCount())
    ]


def verify_network(legacy_module):
    old_view = legacy_module.NetworkView()
    new_view = NetworkView()
    old_view.timer.stop()
    new_view.timer.stop()

    interfaces = {
        "eth-test": SimpleNamespace(
            bytes_sent=1536,
            bytes_recv=4096,
            packets_sent=7,
            packets_recv=11,
        )
    }
    with mock.patch("psutil.net_io_counters", return_value=interfaces):
        old_view.update_interfaces()
        new_view.update_interfaces()
        expected_interfaces = get_network_interfaces()

    assert table_rows(old_view.interfaces_table) == table_rows(
        new_view.interfaces_table
    )
    assert expected_interfaces == table_rows(new_view.interfaces_table)

    address = lambda ip, port: SimpleNamespace(ip=ip, port=port)
    connections = [
        SimpleNamespace(
            pid=123,
            laddr=address("127.0.0.1", 80),
            raddr=address("127.0.0.2", 443),
            type=1,
            status="ESTABLISHED",
        ),
        SimpleNamespace(
            pid=None,
            laddr=address("0.0.0.0", 53),
            raddr=(),
            type=2,
            status="",
        ),
    ]
    process_handle = mock.Mock()
    process_handle.name.return_value = "test-process"
    with (
        mock.patch("psutil.net_connections", return_value=connections),
        mock.patch("psutil.Process", return_value=process_handle),
    ):
        old_view.update_connections()
        new_view.update_connections()
        expected = get_network_connections()

    assert table_rows(old_view.conn_table) == table_rows(new_view.conn_table)
    assert expected == table_rows(new_view.conn_table)

    with mock.patch("psutil.net_connections", side_effect=psutil.AccessDenied()):
        old_view.update_connections()
        new_view.update_connections()

    assert table_rows(old_view.conn_table) == table_rows(new_view.conn_table) == []
    old_view.close()
    new_view.close()


def tree_signature(tree):
    def item_signature(item):
        return (
            tuple(item.text(column) for column in range(tree.columnCount())),
            tuple(item_signature(item.child(i)) for i in range(item.childCount())),
        )

    return tuple(
        item_signature(tree.topLevelItem(index))
        for index in range(tree.topLevelItemCount())
    )


class ProcessInfo:
    def __init__(self, info):
        self.info = info


def verify_process_tree(legacy_module):
    old_view = legacy_module.ProcessTreeView()
    new_view = ProcessTreeView()
    old_view.refresh_timer.stop()
    new_view.refresh_timer.stop()
    infos = [
        {
            "pid": 1,
            "ppid": 0,
            "name": "init",
            "cpu_percent": 1.0,
            "memory_percent": 2.0,
            "status": "sleeping",
            "username": "root",
        },
        {
            "pid": 2,
            "ppid": 1,
            "name": "worker",
            "cpu_percent": 25.0,
            "memory_percent": 3.0,
            "status": "running",
            "username": "user",
        },
        {
            "pid": 3,
            "ppid": 99,
            "name": "orphan",
            "cpu_percent": 0.0,
            "memory_percent": 0.5,
            "status": "idle",
            "username": "user",
        },
    ]
    process_iter = [ProcessInfo(info) for info in infos]

    with mock.patch("psutil.process_iter", return_value=process_iter):
        old_view.populate_process_tree()
        new_view.populate_process_tree()
        roots = collect_process_tree()

    assert tree_signature(old_view.tree_widget) == tree_signature(
        new_view.tree_widget
    )
    assert [root["pid"] for root in roots] == [1, 3]
    assert roots[0]["children"][0]["pid"] == 2

    old_view.search_text = "worker"
    new_view.search_text = "worker"
    with mock.patch("psutil.process_iter", return_value=process_iter):
        old_view.populate_process_tree()
        new_view.populate_process_tree()

    assert tree_signature(old_view.tree_widget) == tree_signature(
        new_view.tree_widget
    )
    assert old_view.tree_widget.topLevelItemCount() == 1
    old_view.close()
    new_view.close()


def widget_texts(widget):
    return [
        widget.item(index).text()
        for index in range(widget.count())
    ]


def verify_activity(legacy_module):
    old_view = legacy_module.HistoryView()
    new_view = HistoryView()

    class FixedDateTime:
        @staticmethod
        def now():
            return PythonDateTime(2026, 1, 2, 3, 4, 5)

    with (
        mock.patch.object(legacy_module, "datetime", FixedDateTime),
        mock.patch.object(core_activity, "datetime", FixedDateTime),
    ):
        for index in range(102):
            query = f"query-{index}"
            old_view.add_search_entry(query)
            new_view.add_search_entry(query)
        old_view.add_action_entry("success", True)
        new_view.add_action_entry("success", True)
        old_view.add_action_entry("failure", False)
        new_view.add_action_entry("failure", False)

    assert widget_texts(old_view.search_list) == widget_texts(new_view.search_list)
    assert widget_texts(old_view.action_list) == widget_texts(new_view.action_list)
    assert old_view.search_history == new_view.search_history
    assert old_view.action_history == new_view.action_history

    old_view.clear_history()
    new_view.clear_history()
    assert old_view.search_history == new_view.search_history == []
    assert old_view.action_history == new_view.action_history == []
    old_view.close()
    new_view.close()


def verify_gui_tabs():
    from gui.main_window import MainWindow
    from sensors.sensor_worker import SensorWorker

    with mock.patch.object(SensorWorker, "start", return_value=None):
        window = MainWindow()

    window.status_timer.stop()
    window.graph_timer.stop()
    window.processes_view.refresh_timer.stop()
    window.process_tree_view.refresh_timer.stop()
    window.network_view.timer.stop()
    window.processes_view.refresh_processes()
    window.process_tree_view.populate_process_tree()
    window.network_view.update_network_data()
    window.graphs_view.update_graphs()
    window.history_view.add_search_entry("verify")
    window.history_view.add_action_entry("verify")
    window.covert_channel_view.add_flagged_cluster(
        {
            "path": "/tmp/verify",
            "event_count": 5,
            "exec_bit_oscillations": 2,
            "distinct_pids": 1,
            "tier": {"label": "needs_review"},
        }
    )

    assert window.tab_widget.count() == 6
    assert window.processes_view.process_table.rowCount() > 0
    assert window.process_tree_view.tree_widget.topLevelItemCount() > 0
    assert window.network_view.interfaces_table.rowCount() > 0
    assert len(window.graphs_view.cpu_graph.data_points) > 0
    assert window.history_view.search_list.count() == 1
    assert window.history_view.action_list.count() == 1
    assert window.covert_channel_view.table.rowCount() == 1
    window.close()


def main():
    app = QApplication.instance() or QApplication([])
    legacy_processes = load_baseline_module(
        "src/gui/views/processes_view.py", "baseline_processes_view"
    )
    legacy_sensor = load_baseline_module(
        "src/sensors/sensor_worker.py", "baseline_sensor_worker"
    )
    legacy_network = load_baseline_module(
        "src/gui/views/network_view.py", "baseline_network_view"
    )
    legacy_tree = load_baseline_module(
        "src/gui/views/process_tree_view.py", "baseline_process_tree_view"
    )
    legacy_history = load_baseline_module(
        "src/gui/views/history_view.py", "baseline_history_view"
    )

    verify_csv(legacy_processes)
    verify_signal(legacy_processes)
    verify_priority(legacy_processes)
    verify_details(legacy_processes)
    verify_sensor(legacy_sensor)
    verify_network(legacy_network)
    verify_process_tree(legacy_tree)
    verify_activity(legacy_history)
    verify_gui_tabs()
    app.processEvents()
    print("Core equivalence and GUI tab checks passed.")


if __name__ == "__main__":
    main()
