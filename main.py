"""Einstiegspunkt: Aus Projektroot mit python main.py starten."""

import os
import sys
from pathlib import Path

# UTF-8-Ausgabe sicherstellen (Windows-Konsole nutzt sonst cp1252/cp850)
sys.stdout.reconfigure(encoding="utf-8")

# ANSI-Farbcodes in der Windows-Konsole aktivieren (cmd.exe / PowerShell)
if sys.platform == "win32":
    os.system("")

# Projektroot ins Suchpfad (nötig für relative Imports in src.ui)
_root = Path(__file__).resolve().parent
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))

from src.ui.cli_app import CliApp

if __name__ == "__main__":
    app = CliApp()
    app.run()
