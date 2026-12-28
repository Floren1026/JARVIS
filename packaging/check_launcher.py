"""End-to-end launch activation and real Hermes round using a synthetic local server."""
import os
import sys
import tempfile
import subprocess
import time
from pathlib import Path

root=Path.cwd()
assert Path(sys.executable)==root/".runtime/python/python.exe"
assert (root/"JARVIS.exe").exists()
with tempfile.TemporaryDirectory() as tmp:
    os.environ["LOCALAPPDATA"]=tmp
    os.environ["QT_QPA_PLATFORM"]="offscreen"
    from jarvis.ui.desktop import QApplication
    from jarvis.ui.startup import Instance
    from jarvis.paths import DATA
    assert DATA.is_relative_to(tmp)
    app=QApplication([])
    lock=Instance(DATA)
    assert lock.claim()
    received=[]
    lock.activate(lambda:received.append(1))
    launcher=subprocess.Popen([str(root/"JARVIS.exe")],cwd=tmp,creationflags=subprocess.CREATE_NO_WINDOW)
    deadline=time.monotonic()+40
    while not received and time.monotonic()<deadline:
        app.processEvents()
        time.sleep(.02)
    assert received and launcher.wait(timeout=15)==0
    lock.server.close()
    lock.lock.unlock()
    print("Installed launcher activated existing profile from unrelated working directory",flush=True)
    code="import sys; path=sys.argv.pop(1); exec(compile(open(path,encoding='utf8').read(),path,'exec'))"
    result=subprocess.run([sys.executable,"-E","-s","-B","-X","utf8","-c",code,sys.argv[2],tmp],
                   capture_output=True,encoding="utf-8",errors="replace",timeout=120,creationflags=subprocess.CREATE_NO_WINDOW)
    print(result.stdout,flush=True)
    if result.returncode:
        raise AssertionError(result.stderr[-1100:])
    print("Packaged Hermes loopback and streaming response passed")
