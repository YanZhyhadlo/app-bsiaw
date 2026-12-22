import sys
import importlib.util
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent

# Umożliwia importowanie pakietu app.routes
sys.path.insert(0, str(APP_DIR))

# Ładujemy app.py pod unikalną nazwą modułu,
# aby uniknąć konfliktu z katalogiem app/.
spec = importlib.util.spec_from_file_location(
    "forum_entry",
    APP_DIR / "app.py"
)

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

app = module.app
