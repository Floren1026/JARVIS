"""Opt-in Windows per-user storage. The endpoint and key are one protected record."""
from pathlib import Path
import tempfile
import os
import json


class SavedConnection:
    def __init__(self, directory):
        self.path = Path(directory) / "connection.dpapi"

    def save(self, url, model, key, *, reconnect=False):
        import win32crypt
        data = json.dumps([url, model, key, bool(reconnect)]).encode()
        payload = win32crypt.CryptProtectData(data, "JARVIS", None, None, None, 1)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(payload)
        try:
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def load(self):
        record=self._record()
        return record[:3] if record else None

    def automatic(self):
        record=self._record()
        return record[:3] if record and len(record)==4 and record[3] is True else None

    def _record(self):
        if not self.path.exists():
            return None
        try:
            import win32crypt
            _, data = win32crypt.CryptUnprotectData(self.path.read_bytes(), None, None, None, 1)
            values = json.loads(data)
            if isinstance(values, list) and len(values) in (3,4) and all(isinstance(s,str) for s in values[:3]):
                return tuple(values)
        except Exception:
            pass
        raise ValueError("无法读取已保存的连接，请重新输入密钥或清除旧连接。")

    def forget(self):
        self.path.unlink(missing_ok=True)

