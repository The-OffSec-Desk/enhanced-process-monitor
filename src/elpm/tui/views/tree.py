from rich.text import Text
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Checkbox, Input, Tree

from elpm.core.process_details import get_status_color


class ProcessTreeView(Vertical):
    def __init__(self):
        super().__init__(id="tree-view")
        self.nodes = {}
        self.parents = {}

    def compose(self):
        yield Horizontal(
            Input(placeholder="Search PID or process name...", id="tree-filter"),
            Checkbox("Show threads", id="show-threads"),
            Button("Expand all", id="tree-expand"),
            Button("Collapse all", id="tree-collapse"),
            id="tree-controls",
        )
        yield Tree("Process Tree", id="process-tree")

    @property
    def search_value(self):
        return self.query_one("#tree-filter", Input).value.lower()

    @property
    def show_threads(self):
        return self.query_one("#show-threads", Checkbox).value

    def selected_pid(self):
        node = self.query_one("#process-tree", Tree).cursor_node
        if node is None or node.data is None:
            return None
        return int(node.data)

    def expand_all(self):
        self.query_one("#process-tree", Tree).root.expand_all()

    def collapse_all(self):
        for node in self.query_one("#process-tree", Tree).root.children:
            node.collapse_all()

    def set_tree(self, roots):
        tree = self.query_one("#process-tree", Tree)
        desired = {}
        parents = {}

        def flatten(nodes, parent_pid=None):
            for data in nodes:
                pid = data["pid"]
                desired[pid] = data
                parents[pid] = parent_pid
                flatten(data["children"], pid)

        flatten(roots)
        selected_pid = self.selected_pid()
        expanded_pids = {
            pid for pid, node in self.nodes.items() if node.is_expanded
        }
        has_previous_tree = bool(self.nodes)

        rebuild = (
            set(desired) != set(self.nodes)
            or any(
                self.parents.get(pid) != parent
                for pid, parent in parents.items()
                if pid in self.parents
            )
        )

        if rebuild:
            tree.root.remove_children()
            self.nodes.clear()

            def add_nodes(nodes, parent_node, depth=0):
                for data in nodes:
                    pid = data["pid"]
                    node = parent_node.add(
                        self._label(data),
                        data=pid,
                        expand=(
                            pid in expanded_pids
                            if has_previous_tree
                            else bool(self.search_value) or depth <= 1
                        ),
                    )
                    self.nodes[pid] = node
                    add_nodes(data["children"], node, depth + 1)

            add_nodes(roots, tree.root)
            if selected_pid in self.nodes:
                tree.select_node(self.nodes[selected_pid])
        else:
            for pid, data in desired.items():
                self.nodes[pid].set_label(self._label(data))

        self.parents = parents

    @staticmethod
    def _label(data):
        cpu_color = (
            "#ff6b6b"
            if data["cpu"] > 50
            else "#ffd93d"
            if data["cpu"] > 20
            else "#51cf66"
        )
        label = Text(f"{data['pid']} {data['name']}  ")
        label.append(f"CPU {data['cpu']:.1f}%", style=cpu_color)
        label.append(f"  MEM {data['mem']:.1f}%  ")
        label.append(data["status"], style=get_status_color(data["status"]))
        label.append("  ")
        label.append(
            data["user"],
            style="#ff6347" if data["user"] == "root" else "#e0e0e0",
        )
        return label
