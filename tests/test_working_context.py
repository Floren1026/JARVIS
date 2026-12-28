"""Cross-turn context, with a local model double and no real browser or applications."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch,Mock
from datetime import date
import json
from jarvis.runtime.session import Harness
from jarvis.core import identity
from jarvis.core.profile import Profile
from jarvis.tools import actions,bilibili as bili
from jarvis.engines import planning

with TemporaryDirectory() as d,patch.object(identity,"PROFILE",Path(d)/"identity.json"), \
        patch("jarvis.runtime.answers.complete",return_value="仅供本地测试的研究概述") as model, \
        patch.object(actions,"open_web",return_value=None) as web:
    h=Harness("","","test",Mock())
    h.attach(Profile(Path(d)))
    h.desktop_web=True
    def send(text):
        return h.turn(text,automatic=True)
    send("帮我调研一下多模态大模型的发展现状")
    assert "多模态大模型" in send("查看当前上下文").text
    assert "多模态大模型" in h.context.public(h,"刚才的主题")["topic"]
    assert not h.context.public(h,"打开画图")
    def prepare(a):
        req=a["_video"]
        if a["operation"]=="视频搜索":
            return bili.search_url(req.query),"搜索"+req.query,lambda:"页面已加载。"
        vid=next(v for v in ("BV1234567891","BV1234567892") if v not in req.exclude)
        return "https://www.bilibili.com/video/"+vid+"/","视频标题不上传",lambda:"不上传私人回执。"
    with patch.object(h.browser,"prepare",side_effect=prepare):
        send("在B站找一个教程播放")
        assert h.context.watched==("BV1234567891",)
        result=send("换一个最近7天的")
        assert not result.pending and h.context.video.days==7 and h.context.watched==("BV1234567891","BV1234567892"),result
        rows=[dict(title="多模态大模型教程",date="昨天",views="500",href="https://www.bilibili.com/video/"+v+"/") for v in (*h.context.watched,"BV1234567893")]
        assert [v.id for v in bili.choices(rows,h.context.next_video("换一个"),date.today())]==["BV1234567893"]
    assert "已请求" in send("/context").text
    assert "播放" in send("刚才做了什么？").text
    send("详细介绍刚才的主题")
    messages=model.call_args.args[3]
    assert "多模态大模型" in messages[0]["content"] and "选片播放" in messages[0]["content"]
    with patch.object(planning,"decide",return_value={"state":"blocked"}) as choose:
        send("自主执行：在浏览器搜索刚才的主题")
        payload=choose.call_args.args[-1]
        assert payload["context"]["topic"]=="多模态大模型" and payload["context"]["recent_actions"][-1][1]=="已请求"
        for raw in ("不上传私人回执","视频标题不上传","BV1234567891","仅供本地测试"):
            assert raw not in json.dumps(payload,ensure_ascii=False)
    send("什么是强化学习")
    assert h.context.subject=="强化学习" and not h.context.watched and not h.context.next_video("换一个")
    papers=[dict(id=i,url=f"https://arxiv.org/abs/2601.0000{i}",title="模拟论文",date="2026-01-01",abstract=f"模拟摘要{i}") for i in (1,2)]
    with patch("jarvis.runtime.answers.sources",return_value=papers):
        send("帮我调研一下强化学习的研究现状")
    send("打开刚才的第二篇论文")
    web.assert_called_once_with("默认浏览器",papers[-1]["url"])
    assert h.context.selected_paper==2
    with patch("jarvis.runtime.answers.sources",side_effect=AssertionError("unexpected lookup")):
        assert "引用前文" in send("这篇文章讲了什么？").text
        assert "模拟摘要2" in model.call_args.args[3][0]["content"]
        assert "模拟摘要1" not in model.call_args.args[3][0]["content"]
        assert "引用前文" in send("比较第一篇和第二篇").text and len(h.context.papers)==2
    assert "编号" in send("打开第3篇论文").text and web.call_count==1
    assert "论文列表" in send("查看上下文").text
    h.reset()
    assert not h.history and not h.context.actions and not h.context.subject
    assert "编号" in send("打开第2篇论文").text and web.call_count==1
    send("给我介绍一下强化学习")
    send("搜索刚才的主题")
    assert web.call_args.args[1].endswith("q=%E5%BC%BA%E5%8C%96%E5%AD%A6%E4%B9%A0")
    print("Context handoff, selective model evidence, video exclusions, indexed papers and reset passed")

