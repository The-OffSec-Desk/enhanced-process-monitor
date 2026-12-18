import asyncio
import copy
import signal
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from elpm.tui.app import ELPMApp
from elpm.core.process_actions import OperationResult
from elpm.tui.widgets.confirm import ConfirmScreen
from elpm.tui.widgets.help import HelpScreen
from models.process_model import ProcessModel


def process(pid, user, cpu, command):
    return ProcessModel(
        pid=pid,
        user=user,
        cpu=cpu,
        mem=3.0,
        vsz=4096,
        rss=2048,
        status="running",
        threads=2,
        command=command,
        ppid=1,
        created="2026-03-01 10:00:00",
        cpu_time_user=1.0,
        cpu_time_sys=0.5,
        cwd="/tmp",
        open_files=3,
        network_conns=1,
        priority=0,
    )


async def wait_for(pilot, predicate):
    for _ in range(40):
        if predicate():
            return
        await pilot.pause(0.05)
    raise AssertionError("TUI did not reach the expected state")


class TuiPilotTests(unittest.IsolatedAsyncioTestCase):
    async def test_process_rows_tabs_and_cancelled_signal(self):
        processes = [
            process(123, "alice", 42.0, "alpha --worker"),
            process(124, "root", 10.0, "[kernel]"),
        ]
        tree = [
            {
                "pid": 1,
                "ppid": 0,
                "name": "init",
                "cpu": 0.1,
                "mem": 1.0,
                "status": "sleeping",
                "user": "root",
                "children": [
                    {
                        "pid": 2,
                        "ppid": 1,
                        "name": "worker",
                        "cpu": 22.0,
                        "mem": 2.0,
                        "status": "running",
                        "user": "alice",
                        "children": [],
                    }
                ],
            }
        ]
        collection_thread_ids = []

        def collect_processes():
            collection_thread_ids.append(threading.get_ident())
            return processes

        with (
            patch("elpm.tui.app.get_real_processes", side_effect=collect_processes),
            patch("elpm.tui.app.collect_process_tree", return_value=tree),
            patch(
                "elpm.tui.app.get_network_interfaces",
                return_value=[("lo", "1.0 KB", "2.0 KB", "3/4")],
            ),
            patch(
                "elpm.tui.app.get_network_connections",
                return_value=[("123", "alpha", "TCP", "127.0.0.1:1", "N/A", "LISTEN")],
            ),
        ):
            app = ELPMApp(sensor_enabled=False)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause(0.2)
                table = app.query_one("#process-table")
                view = app.query_one("#processes-view")
                controls = app.query_one("#process-controls")
                self.assertEqual(table.row_count, 2)
                self.assertEqual(view.selected_pid(), 123)
                self.assertEqual(controls.size.height, 3)
                self.assertTrue(
                    all(
                        child.region.right <= controls.region.right
                        for child in controls.children
                    )
                )
                self.assertTrue(collection_thread_ids)
                self.assertNotEqual(collection_thread_ids[0], threading.get_ident())

                table.move_cursor(row=1)
                await pilot.pause()
                self.assertEqual(view.selected_pid(), 124)

                updated = [
                    process(123, "alice", 12.0, "alpha --worker"),
                    process(124, "root", 60.0, "[kernel]"),
                ]
                view.set_processes(updated)
                self.assertEqual(view.selected_pid(), 124)
                self.assertEqual(table.get_row_at(0)[2].plain, "60.0")

                sort_select = app.query_one("#process-sort")
                sort_select.value = "PID"
                await pilot.pause(0.1)
                self.assertEqual(view.selected_pid(), 124)
                sort_select.value = "CPU%"
                await pilot.pause(0.1)

                app.query_one("#process-filter").value = "alpha"
                view.refresh_filter()
                self.assertEqual(table.row_count, 1)
                self.assertEqual(view.selected_pid(), 123)
                app.query_one("#process-filter").value = ""
                view.refresh_filter()

                root_only = app.query_one("#root-only")
                root_only.value = True
                await pilot.pause(0.1)
                self.assertEqual(table.row_count, 1)
                self.assertEqual(view.selected_pid(), 124)
                root_only.value = False
                await pilot.pause(0.1)
                self.assertEqual(table.row_count, 2)

                await pilot.press("2")
                await wait_for(
                    pilot,
                    lambda: app.query_one("#main-tabs").active == "tree-tab"
                    and len(app.query_one("#process-tree").root.children) == 1,
                )
                tree_controls = app.query_one("#tree-controls")
                self.assertEqual(tree_controls.size.height, 3)
                self.assertTrue(
                    all(
                        child.region.right <= tree_controls.region.right
                        for child in tree_controls.children
                    )
                )
                self.assertEqual(app.query_one("#main-tabs").active, "tree-tab")
                tree_root = app.query_one("#process-tree").root.children[0]
                self.assertEqual(len(tree_root.children), 1)
                await pilot.click("#tree-collapse")
                self.assertFalse(tree_root.is_expanded)
                tree_view = app.query_one("#tree-view")
                tree_view.set_tree(tree)
                self.assertFalse(tree_root.is_expanded)
                expanded_tree = copy.deepcopy(tree)
                expanded_tree[0]["children"][0]["children"].append(
                    {
                        "pid": 3,
                        "ppid": 2,
                        "name": "worker-child",
                        "cpu": 1.0,
                        "mem": 0.5,
                        "status": "sleeping",
                        "user": "alice",
                        "children": [],
                    }
                )
                tree_view.set_tree(expanded_tree)
                self.assertFalse(tree_view.nodes[1].is_expanded)
                await pilot.click("#tree-expand")
                self.assertTrue(tree_view.nodes[1].is_expanded)
                tree_view.set_tree(expanded_tree)
                self.assertTrue(tree_view.nodes[1].is_expanded)

                app._activate_tab("network-tab")
                await app.refresh_active(force=True)
                self.assertEqual(app.query_one("#interfaces-table").row_count, 1)
                self.assertEqual(app.query_one("#connections-table").row_count, 1)

                app._activate_tab("system-tab")
                await app.refresh_active(force=True)
                self.assertIn("CPU", str(app.query_one("#system-cpu").render()))

                app._activate_tab("covert-tab")
                await wait_for(
                    pilot,
                    lambda: app.query_one("#main-tabs").active == "covert-tab",
                )
                self.assertEqual(app.query_one("#covert-table").row_count, 0)
                self.assertTrue(app.query_one("#covert-empty").display)
                self.assertIn("Sensor: off", app.query_one("#covert-empty").render().plain)
                app.query_one("#covert-view").add_flagged_cluster(
                    {
                        "path": "/tmp/test",
                        "event_count": 2,
                        "exec_bit_oscillations": 1,
                        "distinct_pids": 2,
                    }
                )
                self.assertFalse(app.query_one("#covert-empty").display)

                app._activate_tab("processes-tab")
                await app.refresh_active(force=True)
                await wait_for(
                    pilot,
                    lambda: app.query_one("#main-tabs").active == "processes-tab"
                    and app.query_one("#process-table").row_count > 0,
                )
                self.assertIsNotNone(view.selected_process())
                await pilot.press("shift+k")
                await wait_for(pilot, lambda: isinstance(app.screen, ConfirmScreen))
                self.assertIsInstance(app.screen, ConfirmScreen)
                await pilot.click("#cancel")
                await wait_for(
                    pilot, lambda: not isinstance(app.screen, ConfirmScreen)
                )
                self.assertNotIsInstance(app.screen, ConfirmScreen)

                action_thread_ids = []

                def send_signal_worker(*args):
                    action_thread_ids.append(threading.get_ident())
                    return OperationResult(
                        "success", "Success", "SIGTERM sent to PID 123"
                    )

                with patch(
                    "elpm.tui.app.send_signal",
                    side_effect=send_signal_worker,
                ) as send_signal_mock:
                    table.focus()
                    await pilot.press("k")
                    await wait_for(
                        pilot, lambda: isinstance(app.screen, ConfirmScreen)
                    )
                    await pilot.click("#confirm")
                    await wait_for(pilot, lambda: send_signal_mock.called)
                    send_signal_mock.assert_called_once_with(
                        view.selected_process(), signal.SIGTERM, "SIGTERM"
                    )
                    self.assertNotEqual(action_thread_ids[0], threading.get_ident())

    async def test_narrow_terminal_and_details_modal(self):
        with patch(
            "elpm.tui.app.get_real_processes",
            return_value=[process(321, "user", 35.0, "demo")],
        ):
            app = ELPMApp(sensor_enabled=False, ascii_mode=True)
            async with app.run_test(size=(60, 20)) as pilot:
                await pilot.pause(0.2)
                await pilot.press("enter")
                await pilot.pause(0.1)
                self.assertEqual(app.screen.__class__.__name__, "DetailsScreen")
                dialog = app.screen.query_one("#details-dialog")
                self.assertLessEqual(dialog.size.width, 60)
                self.assertLessEqual(dialog.size.height, 20)
                self.assertIn(
                    "#",
                    str(app.screen.query_one("#details-modal-content").render()),
                )
                await pilot.press("escape")
                await pilot.pause(0.1)
                self.assertEqual(app.screen.__class__.__name__, "Screen")
                await pilot.press("?")
                await pilot.pause(0.1)
                self.assertIsInstance(app.screen, HelpScreen)

    async def test_process_cursor_scroll_and_responsive_details(self):
        processes = [
            process(1000 + index, "user", float(index), f"process-{index:03}")
            for index in range(80)
        ]
        with patch("elpm.tui.app.get_real_processes", return_value=processes):
            app = ELPMApp(sensor_enabled=False)
            async with app.run_test(size=(120, 30)) as pilot:
                await pilot.pause(0.2)
                view = app.query_one("#processes-view")
                table = app.query_one("#process-table")
                self.assertTrue(view.wide_layout)
                self.assertGreater(app.query_one("#details-pane").region.width, 0)
                controls = app.query_one("#process-controls")
                self.assertEqual(controls.size.height, 3)
                self.assertTrue(
                    all(
                        child.region.right <= controls.region.right
                        for child in controls.children
                    )
                )
                self.assertEqual(
                    table.region.height,
                    app.query_one("#process-layout").region.height,
                )

                app.query_one("#process-sort").value = "PID"
                await pilot.pause(0.1)
                table.move_cursor(row=30)
                await pilot.pause(0.1)
                selected_pid = view.selected_pid()
                screen_row = table.cursor_row - int(table.scroll_y)
                self.assertGreater(table.scroll_y, 0)

                app.query_one("#process-sort").value = "CPU%"
                await pilot.pause(0.1)
                self.assertEqual(view.selected_pid(), selected_pid)
                self.assertEqual(
                    table.cursor_row - int(table.scroll_y),
                    screen_row,
                )

                updated = [
                    process(
                        1000 + index,
                        "user",
                        -1.0 if index in {50, 51, 52} else float(index),
                        f"process-{index:03}",
                    )
                    for index in range(80)
                ]
                view.set_processes(updated)
                self.assertEqual(view.selected_pid(), selected_pid)
                self.assertEqual(
                    table.cursor_row - int(table.scroll_y),
                    screen_row,
                )

                await pilot.press("enter")
                await pilot.pause(0.1)
                self.assertEqual(app.screen.__class__.__name__, "Screen")
                details = app.query_one("#detail-content").render().plain
                self.assertIn("Process Information", details)

    async def test_search_history_debounce_and_header_sparklines(self):
        with patch("elpm.tui.app.get_real_processes", return_value=[]):
            app = ELPMApp(sensor_enabled=False)
            async with app.run_test(size=(100, 30)) as pilot:
                await pilot.pause(0.1)
                activity = app.query_one("#activity-view")
                search = app.query_one("#process-filter")
                search.value = "idle search"
                await pilot.pause(0.5)
                self.assertEqual(activity.search_history, [])
                await pilot.pause(0.4)
                self.assertEqual(len(activity.search_history), 1)

                search.focus()
                search.value = "submitted search"
                await pilot.press("enter")
                await pilot.pause(0.1)
                self.assertEqual(len(activity.search_history), 2)
                await pilot.pause(0.9)
                self.assertEqual(len(activity.search_history), 2)

                header = app.query_one("HeaderStrip")
                for sample in range(65):
                    header.update_metrics(float(sample), float(sample) / 2, "--", "--")
                self.assertEqual(len(header.cpu_samples), 60)
                self.assertEqual(len(header.memory_samples), 60)
                self.assertEqual(len(app.query_one("#cpu-sparkline").data), 60)
                self.assertEqual(len(app.query_one("#memory-sparkline").data), 60)

                self.assertIn("Sensor: off", app.query_one("#covert-empty").render().plain)
                self.assertTrue(app.query_one("#covert-empty").display)


if __name__ == "__main__":
    unittest.main()
