"""Windows-account-encrypted backups. Restore into a new profile, never over live DBs."""
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from io import BytesIO
import json
import os
import sqlite3
import tempfile
import zipfile

FORMAT = b"JARVIS backup 1\n"
ENTROPY = b"JARVIS profile backup 1"
LIMIT = 64 * 1024 * 1024
TABLES = {"assistant.sqlite3":{"settings","jobs","turns","memory"}, "reminders.sqlite3":{"alerts"}}


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name)
    try:
        with temp.open("wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def check(db, name):
    db.execute("PRAGMA trusted_schema=OFF")
    if db.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:
        raise ValueError("数据完整性检查失败。")
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not TABLES[name]<=tables or db.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name NOT IN ('learning_edit','learning_explicit')").fetchone():
        raise ValueError("备份的数据结构不兼容。")


def export(directory, target):
    import win32crypt
    target=Path(target)
    if target.suffix.lower()!=".jbak":
        raise ValueError("请选择 .jbak 备份文件。")
    stream=BytesIO()
    with zipfile.ZipFile(stream,"w") as archive:
        for name in TABLES:
            path=directory/name
            if name=="reminders.sqlite3" and not path.exists():
                continue
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as source, \
                 closing(sqlite3.connect(":memory:")) as copy:
                if path.stat().st_size>LIMIT:
                    raise ValueError("数据过大，请退出后手动备份用户目录。")
                source.backup(copy)
                check(copy,name)
                archive.writestr(name,copy.serialize())
        identity=directory/"identity.json"
        if identity.exists():
            archive.writestr("identity.json",identity.read_bytes())
    if stream.tell()>LIMIT:
        raise ValueError("备份超过 64 MB，请退出后手动备份用户目录。")
    encrypted=win32crypt.CryptProtectData(stream.getvalue(),"JARVIS backup",ENTROPY,None,None,1)
    atomic(target,FORMAT+encrypted)


def prepare_restore(root, source):
    import win32crypt
    source=Path(source)
    if source.stat().st_size>LIMIT+65536:
        raise ValueError("备份文件过大。")
    encrypted=source.read_bytes()
    if not encrypted.startswith(FORMAT):
        raise ValueError("无法识别此备份。")
    try:
        _,data=win32crypt.CryptUnprotectData(encrypted[len(FORMAT):],ENTROPY,None,None,1)
    except Exception:
        raise ValueError("解密失败。请使用创建此备份的 Windows 账户并检查文件。") from None
    profiles=root/"profiles"
    profiles.mkdir(parents=True,exist_ok=True)
    token=uuid4().hex
    with tempfile.TemporaryDirectory(dir=profiles) as scratch:
        dest=Path(scratch)
        with zipfile.ZipFile(BytesIO(data)) as archive:
            names=archive.namelist()
            if (not set(names)<=set(TABLES)|{"identity.json"} or len(set(names))!=len(names)
                    or "assistant.sqlite3" not in names or sum(i.file_size for i in archive.infolist())>LIMIT):
                raise ValueError("备份清单不正确。")
            for name in names:
                payload=archive.read(name)
                if name=="identity.json":
                    if not isinstance(json.loads(payload).get("name"),str):
                        raise ValueError("无效的助手资料。")
                    (dest/name).write_bytes(payload)
                    continue
                (dest/name).write_bytes(payload)
                with closing(sqlite3.connect(dest/name)) as db,db:
                    check(db,name)
                    if name=="assistant.sqlite3":
                        # Old pending requests and consent must not silently re-activate.
                        db.execute("UPDATE jobs SET state='cancelled',token='' WHERE state IN ('running','queued')")
                        db.execute("DELETE FROM settings WHERE id=20")
                        row=db.execute("SELECT data FROM settings WHERE id=1").fetchone()
                        prefs=json.loads(row[0]) if row else {}
                        prefs["confirm_actions"]=True
                        db.execute("INSERT OR REPLACE INTO settings VALUES(1,?)",(json.dumps(prefs),))
                    elif db.execute("SELECT 1 FROM sqlite_master WHERE name='delivery'").fetchone():
                        db.execute("UPDATE delivery SET state='stopped' WHERE state IN ('queued','retry','playing')")
        dest.rename(profiles/token)
    atomic(root/"active-profile",token.encode("ascii"))
    return profiles/token
