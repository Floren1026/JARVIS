"""Verify the source, dependency payload and exclusions in a fresh installation."""
from pathlib import Path
import sys
from hashlib import sha256

project=Path(__file__).resolve().parents[1]
installed=Path(sys.argv[1]).resolve()
stage=Path(sys.argv[2]).resolve()
assert installed!=project and installed!=stage
assert (stage.parent/"ready").is_file()
expected={}
for path in (stage/".runtime").rglob("*"):
    if path.is_file():
        expected[path.relative_to(stage)]=path
for path in (project/"jarvis").rglob("*"):
    if path.is_file() and path.suffix in (".py",".ps1",".svg",".txt"):
        expected[path.relative_to(project)]=path
expected[Path("JARVIS.exe")]=project/"JARVIS.exe"
expected[Path("使用说明.txt")]=project/"packaging/使用说明.txt"

def digest(path):
    h=sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.digest()

checked=0
for actual in installed.rglob("*"):
    if not actual.is_file() or actual.suffix==".pyc" or actual.name in {"unins000.exe","unins000.dat"}:
        continue
    name=actual.relative_to(installed)
    if actual.name in {"identity.json","connection.dpapi","window-sizes.ini",".env"} or actual.suffix in {".sqlite3",".log",".wav"} or "standalone-hermes" in name.parts:
        raise ValueError(f"Unexpected data file {name}")
    original=expected.pop(name)
    assert digest(actual)==digest(original),name
    checked+=1
assert not expected, list(expected)[:5]
print("All installed source and dependency files matched SHA256:",checked)
