"""Synthetic profiles only. Exercise encrypted backup, isolation and rejection paths."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import QApplication,Panel,Qt,Center
from jarvis.core import identity,reminders,inbox,backup
from jarvis.core.profile import Profile
from jarvis.paths import active_profile
from jarvis.ui.pages.data import report
from datetime import datetime,timedelta

app=QApplication([])
with TemporaryDirectory() as tmp,patch.object(identity,"PROFILE",Path(tmp)/"identity.json"),patch.object(reminders,"DB",Path(tmp)/"reminders.sqlite3"):
    root=Path(tmp)
    identity.Identity().save("星河")
    p=Panel()
    p.setAttribute(Qt.WA_DontShowOnScreen)
    db=p.profile
    p.form.saved.save("https://example.invalid","demo","NOT_A_REAL_CREDENTIAL",reconnect=True)
    inbox.save(db,inbox.Options(enabled=True,speak=True))
    db.sql("INSERT INTO jobs(due,prompt,state) VALUES(0,'private topic','queued')")
    db.add_turn("abc","private question","private reply")
    reminders.save_alert((datetime.now()+timedelta(hours=1)).strftime(reminders.STAMP),"准备晚饭")
    page=Center(p)
    page.tabs.setCurrentWidget(page.data_page)
    page.data_page.refresh()
    text=page.data_page.detail.text()
    assert all(s not in text for s in (str(root),"NOT_A_REAL","private","example.invalid","星河"))
    path=root/"test.jbak"
    backup.export(root,path)
    assert path.exists() and b"private question" not in path.read_bytes()
    other=root/"other.jbak"
    other.write_bytes(path.read_bytes()[:-8])
    try:
        backup.prepare_restore(root,other)
        raise AssertionError("corrupt restore")
    except ValueError:
        assert active_profile(root)==root
    db.sql("DELETE FROM turns")
    new=backup.prepare_restore(root,path)
    assert new==active_profile(root) and new!=root
    profile=Profile(new)
    assert not db.sql("SELECT * FROM turns") and profile.sql("SELECT human FROM turns")==[("private question",)]
    assert profile.jobs()[0][3]=="cancelled" and not inbox.load(profile).enabled and profile.confirm_actions
    assert not (new/"connection.dpapi").exists() and p.form.saved.automatic()
    assert json.loads((new/"identity.json").read_text(encoding="utf8"))["name"]=="星河"
    with patch.object(reminders,"DB",new/"reminders.sqlite3"):
        assert reminders.entries()[0][2]=="准备晚饭"
    assert p.form.saved.load() and db.healthy()
    page.close()
    p.close()
    print("Private diagnostic report and encrypted snapshot + restore into new profile passed")
