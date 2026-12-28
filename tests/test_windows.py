"""Integration fixture: only operate on a private short-lived test window."""
from pathlib import Path
import subprocess, uuid, time
import jarvis.tools.windows as w
from jarvis.runtime.session import Harness


def test_native(goal=False,follow=False):
    title = "JTest"+uuid.uuid4().hex[:10]
    code = """
Add-Type -AssemblyName System.Windows.Forms
$f = New-Object Windows.Forms.Form
$f.Text = 'TITLE'
$f.Width = 350
$f.Height = 165
$b = New-Object Windows.Forms.Button
$b.Text = 'Check'
$b.Top = 55
$t = New-Object Windows.Forms.TextBox
$t.AccessibleName = 'Draft'
$f.Controls.Add($b)
$f.Controls.Add($t)
$b.Add_Click({if ($t.Text.Length -gt 0) { $f.Text = 'TITLE_OK' }})
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 35000
$timer.Add_Tick({$f.Close()})
$timer.Start()
[Windows.Forms.Application]::Run($f)
""".replace("TITLE",title)
    proc = subprocess.Popen([str(w.SHELL),"-NoProfile","-Command",code],
                            creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        window = w.select(title,True)
        assert window["pid"]==proc.pid
        time.sleep(.5)
        app = Harness("","","")
        controls = app.turn("查看"+title+"的控件")
        print(controls,flush=True)
        assert "Check" in controls.text and "输入框" in controls.text
        assert not app.history
        command="在"+title+"里输入测试文字，然后在"+title+"里点击Check按钮"
        if follow:
            from unittest.mock import patch
            # Force the foreground selector to the test process even if the user changes apps.
            with patch.object(w.gui,"GetForegroundWindow",return_value=window["handle"]):
                app.context.focus.enabled=True
                assert title in app.turn("查看当前窗口").text
                assert "Check" in app.turn("查看当前窗口的控件").text
                reply=app.turn("在当前窗口里输入测试文字",automatic=True)
                assert "核对" in reply.text,reply
                reply=app.turn("在当前窗口里点击Check按钮",automatic=True)
                assert "已向按钮" in reply.text,reply
                assert not app.history and title not in str(app.context.public(app,"刚才"))
                print("Bound foreground window input, readback and named button click passed")
        elif goal:
            from unittest.mock import patch
            app.key="fake"
            def decide(url,model,key,payload):
                events=payload["events"]
                if not events:
                    args=dict(window=title,operation="输入",control="",text="测试文字")
                elif len(events)==1:
                    assert events[0]["status"]=="已核对"
                    args=dict(window=title,operation="点击",control="Check",text="")
                else:
                    assert events[-1]["status"]=="已请求"
                    return dict(state="done")
                return dict(state="next",tool="jarvis_window",args=args)
            with patch("jarvis.engines.planning.decide",side_effect=decide):
                assert app.turn("自主执行："+command).pending==title
                assert app.turn("/yes").pending==title
                result=app.turn("/yes")
                assert "仍需核对" in result.text and not result.pending,result
        else:
            reply=app.turn(command)
            print(reply,flush=True)
            assert reply.pending
            reply=app.turn("/yes")
            print(reply,flush=True)
            assert reply.pending and "核对" in reply.text
            assert not app.turn("/yes").pending
        time.sleep(.3)
        assert w.select(title+"_OK")["pid"]==proc.pid
        assert app.turn("在"+title+"里输入第二次").pending
        assert "已有内容" in app.turn("/yes").text
        print("UI Automation passed")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)


if __name__=="__main__":
    test_native()
    test_native(goal=True)
