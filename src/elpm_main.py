"""ELPM command-line entry point."""

import argparse
import math
import os
import sys

from elpm import __version__


def positive_interval(value: str) -> float:
    try:
        interval = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("interval must be a positive number") from error
    if not math.isfinite(interval) or interval <= 0:
        raise argparse.ArgumentTypeError("interval must be a positive number")
    return interval


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Monitor Linux processes and system activity."
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="launch the PyQt6 desktop application instead of the terminal UI",
    )
    parser.add_argument(
        "--interval",
        type=positive_interval,
        default=2.0,
        help="active-tab refresh interval in seconds (default: 2)",
    )
    parser.add_argument(
        "--ascii",
        action="store_true",
        help="use ASCII-only graphics in the terminal UI",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"ELPM {__version__}",
    )
    return parser.parse_args(argv)


def run_gui() -> int:
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QFont, QIcon
    from PyQt6.QtWidgets import QApplication

    from gui.main_window import MainWindow

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication([sys.argv[0]])
    app.setApplicationName("ELPM")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("elpmd.desktop")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    icon_path = os.path.join(base_dir, "assets/icons/ELPM-preview.png")
    app.setWindowIcon(QIcon(icon_path))
    app.setFont(QFont("Segoe UI", 9))

    window = MainWindow()
    window.setWindowIcon(QIcon(icon_path))
    window.showMaximized()
    return app.exec()


def main(argv=None) -> int:
    args = parse_args(argv)
    if args.gui:
        return run_gui()

    from elpm.tui.app import ELPMApp

    return ELPMApp(interval=args.interval, ascii_mode=args.ascii).run()


if __name__ == "__main__":
    sys.exit(main())
