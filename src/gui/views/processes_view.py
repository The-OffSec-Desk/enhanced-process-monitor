"""
Processes view with process table and details panel - with real process monitoring
"""

import signal as sig_module
from datetime import datetime

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame,
                             QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                             QProgressBar, QPushButton, QScrollArea,
                             QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from elpm.core.process_actions import (
    change_priority as change_priority_core,
    export_processes_csv,
    get_priority_context,
    priority_prompt,
    send_signal as send_signal_core,
    send_signal_with_sudo,
    signal_confirmation,
)
from elpm.core.process_details import (
    DetailProgress,
    DetailRow,
    DetailText,
    build_process_details,
    get_cpu_color,
    get_status_color,
)
from models.process_model import format_bytes, get_real_processes


class ProcessesView(QWidget):
    """Main processes view with table and details panel"""

    def __init__(self, history_callback=None):
        super().__init__()
        self.processes = []
        self.filtered_processes = []
        self.selected_process = None
        self.search_text = ""
        self.history_callback = history_callback
        self.init_ui()

        # Start refresh timer
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh_processes)
        self.refresh_timer.start(2000)  # Refresh every 2 seconds

    def init_ui(self):
        """Initialize UI components"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Left panel - Process table (70%)
        left_panel = QWidget()
        left_panel.setMinimumWidth(700)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        # Control bar
        control_bar = self.create_control_bar()
        left_layout.addWidget(control_bar)

        # Process table
        self.process_table = self.create_process_table()
        left_layout.addWidget(self.process_table)

        layout.addWidget(left_panel, 7)

        # Right panel - Details (30%)
        right_panel = self.create_details_panel()
        layout.addWidget(right_panel, 3)

        # Load initial data
        self.refresh_processes()

    def create_control_bar(self):
        """Create control bar with filters and options"""
        control_bar = QFrame()
        control_bar.setStyleSheet(
            "background-color: #2d2d2d; border-bottom: 1px solid #3a3a3a;"
        )
        control_bar.setFixedHeight(40)

        layout = QHBoxLayout(control_bar)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)

        # Sort by
        sort_label = QLabel("Sort by:")
        sort_label.setStyleSheet("color: #a0a0a0; font-size: 11px;")
        layout.addWidget(sort_label)

        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["CPU%", "Memory%", "PID", "Name"])
        self.sort_combo.currentTextChanged.connect(self.apply_filters)
        layout.addWidget(self.sort_combo)

        # Checkboxes
        self.root_only_cb = QCheckBox("Root only")
        self.root_only_cb.stateChanged.connect(self.apply_filters)
        layout.addWidget(self.root_only_cb)

        self.hide_kernel_cb = QCheckBox("Hide kernel threads")
        self.hide_kernel_cb.stateChanged.connect(self.apply_filters)
        layout.addWidget(self.hide_kernel_cb)

        self.auto_refresh_cb = QCheckBox("Auto-refresh (2s)")
        self.auto_refresh_cb.setChecked(True)
        self.auto_refresh_cb.stateChanged.connect(self.toggle_auto_refresh)
        layout.addWidget(self.auto_refresh_cb)

        layout.addStretch()

        # Export button
        export_btn = QPushButton("📥 Export CSV")
        export_btn.setStyleSheet("font-size: 11px;")
        export_btn.clicked.connect(self.export_csv)
        layout.addWidget(export_btn)

        return control_bar

    def create_process_table(self):
        """Create the process table"""
        table = QTableWidget()
        table.setColumnCount(10)
        table.setHorizontalHeaderLabels(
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

        # Set column widths
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(0, 70)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(1, 100)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(2, 80)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(3, 80)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(4, 90)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(5, 90)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(6, 90)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(7, 70)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(8, 70)
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.Stretch)

        # Enable alternating row colors
        table.setAlternatingRowColors(True)

        # Connect selection
        table.itemSelectionChanged.connect(self.on_process_selected)

        return table

    def refresh_processes(self):
        """Refresh process list from system"""
        # Get real processes
        self.processes = get_real_processes()
        self.apply_filters()

    def apply_filters(self):
        """Apply filters and sorting to process list"""
        filtered = self.processes.copy()

        # Apply root only filter
        if self.root_only_cb.isChecked():
            filtered = [p for p in filtered if p.user == "root"]

        # Apply hide kernel threads filter
        if self.hide_kernel_cb.isChecked():
            filtered = [p for p in filtered if not p.command.startswith("[")]

        # Apply search filter
        if self.search_text:
            search_lower = self.search_text.lower()
            filtered = [
                p
                for p in filtered
                if search_lower in p.command.lower()
                or search_lower in str(p.pid)
                or search_lower in p.user.lower()
            ]

        # Apply sorting
        sort_by = self.sort_combo.currentText()
        if sort_by == "CPU%":
            filtered.sort(key=lambda x: x.cpu, reverse=True)
        elif sort_by == "Memory%":
            filtered.sort(key=lambda x: x.mem, reverse=True)
        elif sort_by == "PID":
            filtered.sort(key=lambda x: x.pid)
        elif sort_by == "Name":
            filtered.sort(key=lambda x: x.command.lower())

        self.filtered_processes = filtered
        self.populate_table()

    def populate_table(self):
        """Populate the process table with data"""
        self.process_table.setRowCount(len(self.filtered_processes))

        mono_font = QFont("Consolas", 9)

        for row, process in enumerate(self.filtered_processes):
            # PID
            pid_item = QTableWidgetItem(str(process.pid))
            pid_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            pid_item.setFont(mono_font)
            self.process_table.setItem(row, 0, pid_item)

            # User
            user_item = QTableWidgetItem(process.user[:15])
            if process.user == "root":
                user_item.setForeground(QBrush(QColor("#ff6347")))
            self.process_table.setItem(row, 1, user_item)

            # CPU%
            cpu_item = QTableWidgetItem(f"{process.cpu:.1f}")
            cpu_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            cpu_item.setFont(mono_font)
            cpu_color = get_cpu_color(process.cpu)
            cpu_item.setForeground(QBrush(QColor(cpu_color)))
            if process.cpu > 70:
                cpu_item.setBackground(QBrush(QColor("#ff6b6b").darker(300)))
            self.process_table.setItem(row, 2, cpu_item)

            # MEM%
            mem_item = QTableWidgetItem(f"{process.mem:.1f}")
            mem_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            mem_item.setFont(mono_font)
            if process.mem > 10:
                mem_item.setBackground(QBrush(QColor("#ff6b6b").darker(300)))
            self.process_table.setItem(row, 3, mem_item)

            # VSZ
            vsz_item = QTableWidgetItem(format_bytes(process.vsz))
            vsz_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            vsz_item.setFont(mono_font)
            vsz_item.setForeground(QBrush(QColor("#a0a0a0")))
            self.process_table.setItem(row, 4, vsz_item)

            # RSS
            rss_item = QTableWidgetItem(format_bytes(process.rss))
            rss_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            rss_item.setFont(mono_font)
            rss_item.setForeground(QBrush(QColor("#a0a0a0")))
            self.process_table.setItem(row, 5, rss_item)

            # Status
            status_item = QTableWidgetItem(process.status)
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_color = get_status_color(process.status)
            status_item.setForeground(QBrush(QColor(status_color)))
            self.process_table.setItem(row, 6, status_item)

            # Threads
            threads_item = QTableWidgetItem(str(process.threads))
            threads_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            threads_item.setFont(mono_font)
            self.process_table.setItem(row, 7, threads_item)

            # Priority
            priority_item = QTableWidgetItem(str(process.priority))
            priority_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            priority_item.setFont(mono_font)
            priority_color = "#51cf66" if process.priority < 0 else "#a0a0a0" if process.priority == 0 else "#ff6b6b"
            priority_item.setForeground(QBrush(QColor(priority_color)))
            self.process_table.setItem(row, 8, priority_item)

            # Command
            cmd_item = QTableWidgetItem(process.command[:80])
            self.process_table.setItem(row, 9, cmd_item)

    def create_details_panel(self):
        """Create the right details panel"""
        panel = QFrame()
        panel.setObjectName("detailsPanel")
        panel.setMinimumWidth(300)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header
        header = QFrame()
        header.setStyleSheet(
            "background-color: #2d2d2d; border-bottom: 1px solid #3a3a3a; padding: 12px;"
        )
        header_layout = QVBoxLayout(header)
        title = QLabel("Process Details")
        title.setStyleSheet("font-weight: bold; font-size: 13px;")
        header_layout.addWidget(title)
        layout.addWidget(header)

        # Scrollable details area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        self.details_widget = QWidget()
        self.details_layout = QVBoxLayout(self.details_widget)
        self.details_layout.setContentsMargins(16, 16, 16, 16)
        self.details_layout.setSpacing(16)

        scroll.setWidget(self.details_widget)
        layout.addWidget(scroll)

        # Action buttons with colors
        actions_frame = QFrame()
        actions_frame.setStyleSheet(
            "background-color: #2d2d2d; border-top: 1px solid #3a3a3a; padding: 16px;"
        )
        actions_layout = QVBoxLayout(actions_frame)
        actions_layout.setSpacing(8)

        # SIGTERM button (Green)
        self.sigterm_btn = QPushButton("✓ SIGTERM (15)")
        self.sigterm_btn.setFixedHeight(40)
        self.sigterm_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #283618;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #344a1f;
            }
            QPushButton:pressed {
                background-color: #1f2914;
            }
        """
        )
        self.sigterm_btn.clicked.connect(
            lambda: self.send_signal(sig_module.SIGTERM, "SIGTERM")
        )
        actions_layout.addWidget(self.sigterm_btn)

        # SIGKILL button (Red)
        self.sigkill_btn = QPushButton("⚡ SIGKILL (9)")
        self.sigkill_btn.setFixedHeight(40)
        self.sigkill_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #F71735;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #ff2547;
            }
            QPushButton:pressed {
                background-color: #d10f28;
            }
        """
        )
        self.sigkill_btn.clicked.connect(
            lambda: self.send_signal(sig_module.SIGKILL, "SIGKILL")
        )
        actions_layout.addWidget(self.sigkill_btn)

        # SIGSTOP button (Orange/Yellow)
        self.sigstop_btn = QPushButton("⏸ SIGSTOP (19)")
        self.sigstop_btn.setFixedHeight(40)
        self.sigstop_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #F3CA40;
                color: #1a1a1a;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #ffd954;
            }
            QPushButton:pressed {
                background-color: #d9b52c;
            }
        """
        )
        self.sigstop_btn.clicked.connect(
            lambda: self.send_signal(sig_module.SIGSTOP, "SIGSTOP")
        )
        actions_layout.addWidget(self.sigstop_btn)

        # SIGCONT button (Blue)
        self.sigcont_btn = QPushButton("▶ SIGCONT (18)")
        self.sigcont_btn.setFixedHeight(40)
        self.sigcont_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #090446;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0d0662;
            }
            QPushButton:pressed {
                background-color: #060330;
            }
        """
        )
        self.sigcont_btn.clicked.connect(
            lambda: self.send_signal(sig_module.SIGCONT, "SIGCONT")
        )
        actions_layout.addWidget(self.sigcont_btn)

        # Priority/Nice button
        self.priority_btn = QPushButton("⚖ Priority")
        self.priority_btn.setFixedHeight(40)
        self.priority_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #2d5016;
                color: white;
                border: none;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #3d6820;
            }
            QPushButton:pressed {
                background-color: #1f3412;
            }
        """
        )
        self.priority_btn.clicked.connect(self.change_priority)
        actions_layout.addWidget(self.priority_btn)

        layout.addWidget(actions_frame)

        return panel

    def send_signal(self, signal, signal_name):
        """Send signal to selected process"""
        process = self.selected_process
        title, message = signal_confirmation(process, signal_name)
        if not process:
            QMessageBox.warning(self, title, message)
            return

        reply = QMessageBox.question(
            self,
            title,
            message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            return

        result = send_signal_core(process, signal, signal_name)
        if result.status == "permission":
            reply = QMessageBox.question(
                self,
                result.title,
                result.message,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )

            if reply != QMessageBox.StandardButton.Yes:
                return
            result = send_signal_with_sudo(
                process, signal, signal_name
            )

        if result.status == "success":
            QMessageBox.information(self, result.title, result.message)
        else:
            QMessageBox.critical(self, result.title, result.message)
        if self.history_callback and result.history_message:
            self.history_callback.add_action_entry(
                result.history_message, result.history_success
            )
        if result.refresh:
            QTimer.singleShot(500, self.refresh_processes)

    def change_priority(self):
        """Change the priority (nice value) of selected process"""
        context, result = get_priority_context(self.selected_process)
        if result is not None:
            if result.status == "warning":
                QMessageBox.warning(self, result.title, result.message)
            else:
                QMessageBox.critical(self, result.title, result.message)
            return

        from PyQt6.QtWidgets import QInputDialog
        new_nice, ok = QInputDialog.getInt(
            self,
            "Change Priority",
            priority_prompt(context),
            context.current_nice,
            -20,
            19,
            1
        )

        if not ok:
            return

        result = change_priority_core(context, new_nice)
        if result.status == "success":
            QMessageBox.information(self, result.title, result.message)
        else:
            QMessageBox.critical(self, result.title, result.message)
        if self.history_callback and result.history_message:
            self.history_callback.add_action_entry(
                result.history_message, result.history_success
            )
        if result.refresh:
            QTimer.singleShot(500, self.refresh_processes)

    def export_csv(self):
        """Export current process list to CSV"""
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Process List",
            f"processes_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV Files (*.csv)",
        )

        if not filename:
            return

        result = export_processes_csv(self.filtered_processes, filename)
        if result.status == "success":
            QMessageBox.information(self, result.title, result.message)
        else:
            QMessageBox.critical(self, result.title, result.message)

    def toggle_auto_refresh(self):
        """Toggle auto refresh on/off"""
        if self.auto_refresh_cb.isChecked():
            self.refresh_timer.start(2000)
        else:
            self.refresh_timer.stop()

    def set_search_text(self, text):
        """Set search text from main window"""
        self.search_text = text
        self.apply_filters()

    def on_process_selected(self):
        """Handle process selection"""
        selection = self.process_table.selectedItems()
        if not selection:
            return

        row = selection[0].row()
        if row < len(self.filtered_processes):
            self.selected_process = self.filtered_processes[row]
            self.update_details_panel()

    def update_details_panel(self):
        """Update the details panel with selected process info"""
        # Clear existing widgets
        while self.details_layout.count():
            child = self.details_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        if not self.selected_process:
            return

        mono_font = QFont("Consolas", 9)
        for section in build_process_details(self.selected_process):
            self.add_section_header(section.title, section.color)
            for item in section.items:
                if isinstance(item, DetailRow):
                    self.add_detail_row(
                        item.label, item.value, mono_font, item.color
                    )
                elif isinstance(item, DetailProgress):
                    self.add_progress_bar(item.value, item.color)
                elif item.kind == "command":
                    label = QLabel(item.value)
                    label.setWordWrap(True)
                    label.setStyleSheet(
                        "background-color: #1a1a1a; padding: 8px; border-radius: 4px; "
                        f"color: {item.color}; font-family: monospace; font-size: 10px;"
                    )
                    self.details_layout.addWidget(label)
                else:
                    label = QLabel(item.value)
                    label.setWordWrap(True)
                    label.setStyleSheet(
                        f"color: {item.color}; font-family: monospace; font-size: 10px;"
                    )
                    self.details_layout.addWidget(label)

        self.details_layout.addStretch()

    def add_section_header(self, text, color):
        """Add a colored section header"""
        label = QLabel(f"=== {text} ===")
        label.setStyleSheet(f"color: {color}; font-size: 11px; margin-top: 4px;")
        self.details_layout.addWidget(label)

    def add_detail_row(self, label_text, value_text, font=None, value_color="#e0e0e0"):
        """Add a detail row with label and value"""
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 2, 0, 2)

        label = QLabel(label_text)
        label.setStyleSheet("color: #a0a0a0; font-size: 11px;")
        if font:
            label.setFont(font)
        row_layout.addWidget(label)

        value = QLabel(value_text)
        value.setStyleSheet(f"color: {value_color}; font-size: 11px;")
        if font:
            value.setFont(font)
        value.setAlignment(Qt.AlignmentFlag.AlignRight)
        row_layout.addWidget(value, 1)

        self.details_layout.addWidget(row_widget)

    def add_progress_bar(self, value, color):
        """Add a progress bar"""
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(min(int(value), 100))
        bar.setFixedHeight(8)
        bar.setTextVisible(False)
        bar.setStyleSheet(
            f"""
            QProgressBar {{
                border: 1px solid #3a3a3a;
                border-radius: 4px;
                background-color: #1a1a1a;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 3px;
            }}
        """
        )
        self.details_layout.addWidget(bar)
