"""
Covert Channel view - displays flagged file-permission covert channel candidates
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QLabel


class CovertChannelView(QWidget):
    """Displays live flagged covert-channel clusters with their agent-assigned tier"""

    def __init__(self):
        super().__init__()
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)

        self.header = QLabel("Flagged permission-bit clusters")
        layout.addWidget(self.header)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Path", "Event count", "Exec-bit oscillations", "Distinct PIDs", "Tier"]
        )
        layout.addWidget(self.table)

    def add_flagged_cluster(self, cluster: dict):
        """Called via signal from SensorWorker when a cluster is flagged"""
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(cluster["path"]))
        self.table.setItem(row, 1, QTableWidgetItem(str(cluster["event_count"])))
        self.table.setItem(row, 2, QTableWidgetItem(str(cluster["exec_bit_oscillations"])))
        self.table.setItem(row, 3, QTableWidgetItem(str(cluster["distinct_pids"])))
        self.table.setItem(row, 4, QTableWidgetItem(cluster.get("tier", {}).get("label", "?")))
