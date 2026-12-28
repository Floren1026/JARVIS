"""Run with the installed Python. Optionally exercise a disposable real 0.1.0 profile."""
from contextlib import closing
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path.cwd()
assert Path(sys.executable).resolve() == root / ".runtime/python/python.exe"
mode = sys.argv[2] if len(sys.argv) == 4 else "check"
assert mode in ("seed", "upgrade", "check", "restart")
scratch = TemporaryDirectory() if mode == "check" else None
folder = Path(scratch.name if scratch else sys.argv[3]).resolve()
if mode == "seed":
    folder.mkdir(exist_ok=False)
    (folder / "test-only").touch()
elif mode == "upgrade":
    assert (folder / "test-only").is_file()
os.environ["LOCALAPPDATA"] = str(folder)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from jarvis.paths import DATA, INSTALLED
from jarvis.core import identity, reminders, inbox
from jarvis.core.profile import Profile
from jarvis.core.saved_connection import SavedConnection

original = folder / "JARVIS/UserData"
assert INSTALLED and DATA.is_relative_to(folder)
key = ("https://example.invalid", "legacy", "test-key-only")
if mode == "restart":
    assert DATA.parent == original / "profiles"
    profile = Profile(DATA)
    assert profile.healthy() and profile.confirm_actions
    assert not inbox.load(profile).enabled and not SavedConnection(DATA).load()
    assert profile.sql("SELECT human FROM turns") == [("你好",)]
    assert profile.jobs()[0][3] == "cancelled"
    assert identity.Identity().display == "星云" and reminders.entries()[0][2] == "例会"
    assert SavedConnection(original).load() == key
    assert not Profile(original).sql("SELECT human FROM turns")
    print("Restored profile startup and original data isolation passed")
    sys.exit(0)

assert DATA == original
profile = Profile(DATA)
saved = SavedConnection(DATA)
if mode in ("seed", "check"):
    identity.Identity().save("星云")
    profile.add_turn("legacy", "你好", "收到")
    profile.sql("INSERT INTO jobs(due,prompt,state) VALUES(1,'test','queued')")
    inbox.save(profile, inbox.Options(enabled=True, speak=True))
    profile.sql("INSERT OR REPLACE INTO settings VALUES(1,?)", json.dumps({"confirm_actions": False}))
    due = (datetime.now() + timedelta(days=2)).strftime(reminders.STAMP)
    if mode == "seed":
        saved.save(*key)
        reminders.save_alert(due, "例会", "weekly")
    else:
        import win32crypt
        saved.path.write_bytes(win32crypt.CryptProtectData(json.dumps(key).encode(), "JARVIS", None, None, None, 1))
        with closing(sqlite3.connect(reminders.DB)) as db, db:
            db.executescript("""
                CREATE TABLE alerts(id INTEGER PRIMARY KEY AUTOINCREMENT, due TEXT, title TEXT,
                    done INTEGER DEFAULT 0, rule TEXT NOT NULL DEFAULT 'once');
                CREATE UNIQUE INDEX pending ON alerts(due,title,rule) WHERE done=0;
                PRAGMA user_version=1;
            """)
            db.execute("INSERT INTO alerts(due,title,rule) VALUES(?,?,'weekly')", (due, "例会"))
with closing(sqlite3.connect(reminders.DB)) as db:
    assert db.execute("PRAGMA user_version").fetchone()[0] == 1
if mode == "seed":
    print("Created synthetic profile using old release")
    sys.exit(0)

from jarvis.core import backup
assert saved.load() == key and saved.automatic() is None
assert inbox.load(profile).enabled
assert identity.Identity().display == "星云"
assert reminders.entries()[0][2:] == ("例会", "weekly")
with closing(reminders.db()) as db:
    assert db.execute("PRAGMA user_version").fetchone()[0] == 2
assert not reminders.receipts()
print("Migrated v1 reminders and preserved manual-only credential", flush=True)
file = folder / "内测.jbak"
backup.export(DATA, file)
profile.sql("DELETE FROM turns")
backup.prepare_restore(DATA, file)
child = subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8", "-c",
                "import sys; exec(compile(open(sys.argv[1], encoding='utf8').read(), sys.argv[1], 'exec'))",
                sys.argv[1], "restart", str(folder)], check=True, creationflags=subprocess.CREATE_NO_WINDOW,
               capture_output=True, encoding='utf8', timeout=45)
assert 'Restored profile startup' in child.stdout
print(child.stdout.strip())
if scratch:
    scratch.cleanup()
