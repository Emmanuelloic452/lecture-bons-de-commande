# Permet à pytest de trouver le paquet arocr depuis n'importe où.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
