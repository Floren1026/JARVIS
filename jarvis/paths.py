"""Runtime resources are read-only for installed copies. Never import a developer's data."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / ".runtime"
INSTALLED = (RUNTIME / "python" / "python.exe").is_file()
DATA = (Path(os.environ["LOCALAPPDATA"]) / "JARVIS" / "UserData") if INSTALLED else RUNTIME
MODELS = RUNTIME / "speech"


def speech_path(path):
    """Kaldi's Windows FST reader cannot open UTF-8 absolute filenames."""
    if Path.cwd() == ROOT:
        return str(path.relative_to(ROOT))
    return str(path)
