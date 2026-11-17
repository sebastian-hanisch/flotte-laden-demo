"""Gemeinsame Einrichtung: der Wurzelordner steht im Importpfad (die Mini-Instanzen stehen in den Testdateien, jede von Hand nachgerechnet)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
