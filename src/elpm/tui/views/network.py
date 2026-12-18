from textual.app import ComposeResult
from textual.widgets import DataTable, TabPane, TabbedContent


class NetworkView(TabbedContent):
    def __init__(self):
        super().__init__(id="network-tabs")
        self._rows = {"interfaces-table": {}, "connections-table": {}}
        self._columns = {}

    def compose(self) -> ComposeResult:
        yield TabPane(
            "Interfaces",
            DataTable(id="interfaces-table", cursor_type="row"),
            id="network-interfaces",
        )
        yield TabPane(
            "Connections",
            DataTable(id="connections-table", cursor_type="row"),
            id="network-connections",
        )

    def on_mount(self):
        specs = {
            "interfaces-table": (
                ("Interface", 18),
                ("Bytes Sent", 18),
                ("Bytes Received", 18),
                ("Packets Sent/Recv", 22),
            ),
            "connections-table": (
                ("PID", 10),
                ("Process", 22),
                ("Protocol", 12),
                ("Local Address", 26),
                ("Remote Address", 26),
                ("Status", 18),
            ),
        }
        for table_id, columns in specs.items():
            table = self.query_one(f"#{table_id}", DataTable)
            self._columns[table_id] = [
                table.add_column(label, key=label, width=width)
                for label, width in columns
            ]

    def update_data(self, interfaces, connections):
        self._sync_table(
            "interfaces-table",
            interfaces,
            [row[0] for row in interfaces],
        )
        connection_keys = [
            f"{index}:{row[0]}:{row[3]}:{row[4]}"
            for index, row in enumerate(connections)
        ]
        self._sync_table("connections-table", connections, connection_keys)

    def _sync_table(self, table_id, rows, row_keys):
        table = self.query_one(f"#{table_id}", DataTable)
        existing = self._rows[table_id]
        desired = dict(zip(row_keys, rows))

        for key in existing.keys() - desired.keys():
            table.remove_row(key)
            existing.pop(key)

        for key, values in desired.items():
            rendered = tuple(str(value) for value in values)
            if key not in existing:
                table.add_row(*rendered, key=key)
            elif existing[key] != rendered:
                for column, value in zip(self._columns[table_id], rendered):
                    table.update_cell(key, column, value)
            existing[key] = rendered
