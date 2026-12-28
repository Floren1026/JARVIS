"""Run inside an installed copy with its own CPython and disposable user profile."""
import os, sys, time
from pathlib import Path
from datetime import datetime, timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

root=Path.cwd()
assert (root/"JARVIS.exe").is_file()
assert Path(sys.executable).resolve()==root/".runtime/python/python.exe"
assert not any((root/".runtime"/name).exists() for name in (
    "standalone-hermes","assistant.sqlite3","identity.json","reminders.sqlite3","cache","bin","hermes-runtime"))
os.environ["QT_QPA_PLATFORM"]="offscreen"
with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    os.environ["LOCALAPPDATA"]=folder
    from jarvis.ui.desktop import Panel, QApplication
    from jarvis.ui.startup import Instance, Welcome
    from jarvis.ui.pet import Pet
    from jarvis.paths import DATA,INSTALLED,MODELS
    from jarvis.core import reminders
    from jarvis.voice import local_tts, recognition
    from PySide6.QtCore import QSettings
    import soxr,numpy as np
    assert INSTALLED and DATA.is_relative_to(folder) and MODELS.is_relative_to(root)
    app=QApplication([])
    app.setQuitOnLastWindowClosed(False)
    lock=Instance(DATA)
    assert lock.claim()
    events=[]
    lock.activate(lambda:events.append(True))
    duplicate=Instance(DATA)
    assert not duplicate.claim()
    for _ in range(30):
        app.processEvents()
        if events:
            break
        time.sleep(.02)
    assert events==[True]
    lock.lock.unlock()
    print("Single instance and activation passed",flush=True)
    p=Panel()
    assert p.first_run and not p.inbox.timer.isActive() and p.profile.confirm_actions
    wizard=Welcome(p)
    wizard.show()
    app.processEvents()
    wizard.name.setText("小星")
    wizard.complete(False)
    assert wizard.result() and p.engine.identity.display=="小星"
    with patch("jarvis.ui.pet.QSettings",return_value=QSettings(folder+"/pet.ini",QSettings.IniFormat)):
        pet=Pet(p)
        pet.show()
        pet.reveal()
        app.processEvents()
    assert p.isVisible() and "点" in p.engine.turn("现在几点了").text
    saved=p.form.saved
    saved.save("https://example.invalid","alpha","test-placeholder-only")
    assert b"test-placeholder-only" not in saved.path.read_bytes()
    p.settings()
    assert p.key.text()=="test-placeholder-only"
    p.form.url.setText("https://other.invalid")
    assert not p.key.text()
    p.form.reject()
    due=datetime.now()+timedelta(minutes=5)
    reminders.save_alert(due.strftime(reminders.STAMP),"喝水")
    p.close()
    q=Panel()
    assert not q.first_run and q.engine.identity.display=="小星"
    assert q.form.saved.load()==("https://example.invalid","alpha","test-placeholder-only")
    q.form.clear_saved()
    assert not saved.path.exists()
    msg=[]
    reminders.deliver(due+timedelta(seconds=1),msg.append)
    assert len(msg)==1 and "喝水" in msg[0]
    print("Fresh setup, pet, encrypted credentials, endpoint isolation, restart and reminder passed",flush=True)
    q.close()
    recognition.Utterances(16000)
    recording=[]
    for samples,rate in local_tts.audio("今天下午三点开会。",0,lambda:False):
        recording.extend(samples)
    decoded=recognition.transcribe(soxr.resample(np.array(recording,dtype="float32"),rate,16000),16000)
    assert "开会" in decoded and local_tts.available(59)
    assert next(local_tts.audio('你好。',59,lambda:False))[1]>0
    print("Local TTS -> ASR",decoded,flush=True)
    from jarvis.engines.hermes import load_hermes
    load_hermes()
    import run_agent
    from winrt.windows.ui.notifications.management import UserNotificationListener
    assert Path(run_agent.__file__).is_relative_to(root)
    print("Hermes and Windows notifications loaded from release",flush=True)
