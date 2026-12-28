from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from jarvis.ui.desktop import QApplication, Panel, Qt, Center
from jarvis.core import identity, reminders
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

app=QApplication([])
with TemporaryDirectory() as root,patch.object(identity,"PROFILE",Path(root)/"identity.json"),patch.object(reminders,"DB",Path(root)/"alerts"):
    identity.Identity().save("JARVIS")
    p=Panel()
    p.profile.save("agent",[],False,False,confirm_actions=True)
    p.profile.set_video_browser("独立浏览器")
    p.setAttribute(Qt.WA_DontShowOnScreen)
    p.show()
    opened=[]
    h=p.engine
    h.launcher=opened.append
    c=Center(p)
    c.setAttribute(Qt.WA_DontShowOnScreen)
    c.show()
    page=c.skills
    c.tabs.setCurrentWidget(page)
    assert page.list.count()==0 and not page.primary.isVisible()
    page.switch.click()
    assert p.profile.skills.enabled()
    def finish(command):
        reply=h.turn(command)
        assert reply.pending,reply
        while reply.pending:
            reply=h.turn("/yes")
    finish("打开计算器，然后打开记事本")
    page.refresh()
    page.field.setText("开工")
    page.primary.click()
    assert p.profile.skills.get("开工").runs==0
    with patch("jarvis.tools.actions.open_web",side_effect=AssertionError("Unexpected browser launch")),patch.object(h.browser,"prepare",return_value=("test","模拟站内搜索",lambda:"已请求")):
        for query in ("测试一","测试二","测试三"):
            h.reset()
            finish("在B站搜索"+query)
    page.refresh()
    assert page.list.count()==2
    assert "建议保存" in page.list.item(0).text() and "测试三" not in page.list.item(0).text()
    page.field.setText("视频搜索")
    page.primary.click()
    assert page.field.isVisible()
    page.field.setText("人工智能基础")
    for _ in range(3):
        h.reset()
        finish("打开画图，然后打开计算器")
    page.refresh(p.profile.skills.get("视频搜索").id)
    page.field.setText("人工智能基础")
    QTest.qWait(150)
    c.grab().save(".runtime/skills-preview.png")
    page.list.setCurrentRow(0)
    page.secondary.click()
    assert not p.profile.skills.suggestions() and page.list.count()==2
    page.list.setCurrentRow(1)
    assert "开工" in page.detail.text()
    opened.clear()
    h.turn("执行技能 视频搜索")
    with patch("jarvis.core.proactive.next_notice") as notice:
        p.check_service()
        notice.assert_not_called()
    page.primary.click()
    assert not page.request and h.awaiting_skill_input
    h.turn("取消")
    page.primary.click()
    assert page.request=="执行技能 开工" and not opened
    def run_from_menu(dialog):
        assert dialog.tabs.currentWidget()==dialog.skills
        dialog.skills.list.setCurrentRow(1)
        dialog.skills.primary.click()
    p.open_skills.trigger()
    QTest.qWait(80)
    run_from_menu(p.center)
    for i in range(100):
        QTest.qWait(35)
        if h.pending and not p.busy:
            break
    assert h.pending=="计算器" and p.confirm.isVisible() and not opened
    p.stop()
    with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
        page.secondary.click()
        assert len(p.profile.skills.saved())==1
        page.switch.click()
    assert not p.profile.skills.enabled()
    p.close()
    print("Skills page, save, ignore, delete, menu and approval passed")
