from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from datetime import datetime,timedelta
from jarvis.runtime.session import Harness
import jarvis.tools.actions as a
from jarvis.core import reminders


def test_actions():
    app=Harness("","","")
    with patch.object(a,"open_web") as web:
        for request in ["用 Chrome 打开 B 站","呃，打开我电脑上google浏览器里面的B站。"]:
            assert app.turn(request).pending=="https://www.bilibili.com/"
            app.turn("/no")
        web.assert_not_called()
        app.turn("用Chrome打开B站")
        app.turn("/yes")
        app.turn("/yes")
        web.assert_called_once_with("Chrome","https://www.bilibili.com/")
        assert app.turn("打开下载文件夹").pending=="下载"
        assert not app.turn("不要打开微信").pending
        assert "bing.com" in app.turn("搜索多模态模型").pending
        assert not app.turn("打开https://github.com@bad.example").pending
        assert app.turn("访问example.org").pending=="https://example.org"
    with TemporaryDirectory() as folder, patch.object(reminders,"DB",Path(folder)/"test.sqlite3"):
        phrase="呃，帮我定一个呃，明早吧帮我提醒一下，我明早9点起床吧。"
        assert "09:00:00" in app.turn(phrase).text and not reminders.DB.exists()
        app.turn("/yes")
        assert "起床" in app.turn("查看提醒").text
        later=datetime.now()+timedelta(days=2)
        seen=[]
        reminders.deliver(later,seen.append)
        reminders.deliver(later,seen.append)
        assert seen==["时间到了，该起床了。"]
        app.turn("明早9点提醒我起床")
        app.turn("/yes")
        assert "已取消" in app.turn("取消提醒2").text
        assert "起床" not in app.turn("查看提醒").text
    launched=[]
    agent=Harness("","","",launched.append)
    assert agent.turn("打开记事本并输入你好").pending=="记事本"
    agent.turn("取消")
    assert not agent.turn("/yes").pending and not launched
    assert agent.turn("打开计算器，然后打开记事本").pending=="计算器"
    assert agent.turn("/yes").pending=="记事本"
    assert launched==["计算器"]
    agent.turn("/no")
    agent.turn("/yes")
    assert launched==["计算器"]
    assert a.browser_exe("Chrome").is_file()
    print("Local action tests passed")


if __name__=="__main__":
    test_actions()
