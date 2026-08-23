import sys
from pathlib import Path

# Añade la raíz del proyecto al path para que pytest encuentre tools/, agents/, etc.
sys.path.insert(0, str(Path(__file__).parent))
