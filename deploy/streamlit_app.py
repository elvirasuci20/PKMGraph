from pathlib import Path
from runpy import run_path
import sys

root = Path(__file__).resolve().parents[1]
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

run_path(str(root / "app.py"), run_name="__main__")
