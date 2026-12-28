"""Verify the actual Windows GUI launcher without starting another user session."""
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from jarvis.paths import ROOT,RUNTIME

launcher=ROOT/"JARVIS.exe"
data=launcher.read_bytes()
pe=struct.unpack_from("<I",data,0x3c)[0]
assert data[pe:pe+4]==b"PE\0\0"
assert struct.unpack_from("<H",data,pe+24+68)[0]==2, "Expected Windows GUI subsystem"

# Use the same virtual environment redirector with a disposable desktop module.
# No extra flags on its child: this is how Hermes reads its Git version.
probe=r"""
import ctypes, json, os
from ctypes import wintypes
native=ctypes.WinDLL("kernel32")
native.GetConsoleWindow.restype=wintypes.HWND
window=native.GetConsoleWindow()
attached=(wintypes.DWORD*32)()
count=native.GetConsoleProcessList(attached,len(attached))
info=dict(pid=os.getpid(),visible=bool(window and ctypes.windll.user32.IsWindowVisible(wintypes.HWND(window))),
          attached=list(attached[:count]))
"""
with TemporaryDirectory(prefix="launcher test 中文 ",dir=RUNTIME) as folder:
    temp=Path(folder)
    shutil.copyfile(launcher,temp/"JARVIS.exe")
    venv=temp/".runtime/hermes-runtime"
    (venv/"Scripts").mkdir(parents=True)
    shutil.copyfile(RUNTIME/"hermes-runtime/Scripts/python.exe",venv/"Scripts/python.exe")
    shutil.copyfile(RUNTIME/"hermes-runtime/pyvenv.cfg",venv/"pyvenv.cfg")
    (temp/".runtime/client-libs/PySide6").mkdir(parents=True)
    (temp/"jarvis/ui").mkdir(parents=True)
    (temp/"jarvis/__init__.py").touch()
    (temp/"jarvis/ui/__init__.py").touch()
    (temp/"probe.py").write_text(probe+"\nprint(json.dumps(info))\n",encoding="utf8")
    (temp/"jarvis/ui/desktop.py").write_text(probe+r"""
import subprocess, sys
from pathlib import Path
child=json.loads(subprocess.check_output([sys.executable,"probe.py"],timeout=5))
Path("result.json").write_text(json.dumps([info,child]),encoding="utf8")
""",encoding="utf8")
    subprocess.run([str(temp/"JARVIS.exe")],cwd=RUNTIME,check=True,timeout=18)
    host,child=json.loads((temp/"result.json").read_text(encoding="utf8"))
    assert not host["visible"] and not child["visible"],(host,child)
    assert host["pid"] in child["attached"] and child["pid"] in child["attached"],(host,child)
    print("GUI launcher passed: correct working directory, no visible console, ordinary child inherited its parent's console")

