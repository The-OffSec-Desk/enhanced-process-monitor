"""Installed command entry point for ELPM."""

import os
from pathlib import Path

from elpm_main import main as app_main


def main():
    os.chdir(Path(__file__).resolve().parents[1])
    return app_main()
