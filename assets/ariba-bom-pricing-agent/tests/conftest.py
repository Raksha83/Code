"""Test-level conftest: adds app/ to sys.path so tools and agent modules resolve."""
import sys
from pathlib import Path

# Add app/ to sys.path (same way the runtime does it)
app_dir = str(Path(__file__).parent.parent / "app")
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)
