"""Runtime resources are read-only for installed copies. Never import a developer's data."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / ".runtime"
INSTALLED = (RUNTIME / "python" / "python.exe").is_file()
PROFILE_ROOT = (Path(os.environ["LOCALAPPDATA"]) / "JARVIS" / "UserData") if INSTALLED else RUNTIME
def active_profile(root):
    pointer=root/"active-profile"
    if pointer.is_file():
        name=pointer.read_text(encoding="ascii").strip()
        if len(name)==32 and all(c in "0123456789abcdef" for c in name):
            directory=root/"profiles"/name
            if (directory/"assistant.sqlite3").is_file():
                return directory
    return root


DATA = active_profile(PROFILE_ROOT)
MODELS = RUNTIME / "speech"


def speech_path(path):
    """Kaldi's Windows FST reader cannot open UTF-8 absolute filenames."""
    if Path.cwd() == ROOT:
        return str(path.relative_to(ROOT))
    return str(path)
