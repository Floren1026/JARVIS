from jarvis.runtime.session import Harness
from jarvis.core.profile import Profile
from jarvis.core.policy import Policy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import time

def test_core():
    with TemporaryDirectory() as temp:
        root=Path(temp)
        profile=Profile(root)
        launches=[]
        h=Harness("http://127.0.0.1:19997/v1","deepseek-flash","fake",launches.append)
        h.attach(profile)
        with patch("jarvis.tools.actions.media_key",return_value="ok") as key:
            assert h.turn("音量调低一点").pending
            key.assert_not_called()
            h.turn("/yes")
            key.assert_called_once_with("调低音量")
            assert h.turn("下一首").pending
            profile.save("agent",["media"],False,False)
            h.turn("/yes")
            assert key.call_count==1
            assert not h.turn("静音").pending
        assert h.turn("打开计算器").pending
        profile.save("chat",[],True,False)
        assert not h.turn("/yes").pending and not launches
        h.reconfigure()
        assert not h.turn("打开计算器").pending
        assert h._engine().valid_tool_names=={"jarvis_clock","jarvis_calculate"}
        profile.save("plan",[],True,False)
        h.reconfigure()
        assert "未执行" in h.turn("打开记事本").text
        profile.save("agent",["click","app"],True,True)
        h.reconfigure()
        assert not h.turn("打开计算器").pending
        assert "jarvis_open" not in h._engine().valid_tool_names
        assert "已存入" in h.turn("记住我喜欢蓝色").text
        assert "蓝色" in profile.context("我喜欢什么颜色")
        h.turn("现在几点了")
        h.attach(Profile(root))
        assert h.history[-2]["content"]=="现在几点了"
        assert "蓝色" in h.turn("查看记忆").text
        h.turn("忘记记忆1")
        assert not profile.notes()
        assert h.turn("5分钟后后台生成报告：学习计划").pending and not profile.jobs()
        h.turn("/yes")
        assert profile.claim(time.time()) is None
        assert profile.claim(time.time()+310)
        assert profile.claim(time.time()+310) is None
        print("Policy, memory, history passed")

if __name__=="__main__":
    test_core()
