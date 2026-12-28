MODES = {"chat":"聊天", "plan":"计划", "agent":"执行"}
CAPS = {"app":"启动应用与目录", "web":"打开网址与搜索", "browser":"独立浏览器",
        "window":"管理窗口", "observe":"查看窗口与控件", "screen":"框选屏幕",
        "click":"点击控件", "type":"填写文字", "alert":"管理提醒", "job":"后台报告","media":"音量与媒体键"}
ACTIONS = {"jarvis_media":"media","jarvis_open":"app","jarvis_web":"web","jarvis_browser":"browser",
           "jarvis_window":"window","jarvis_remind":"alert"}


class Policy:
    def __init__(self, mode="agent", disabled=()):
        if mode not in MODES:
            raise ValueError("未知模式。")
        self.mode=mode
        self.disabled=set(disabled)

    def require(self,kind,args=None):
        if kind not in CAPS or kind in self.disabled:
            raise ValueError("该能力已关闭，请在控制中心检查权限。")
        if kind not in ("observe","screen") and self.mode!="agent":
            raise ValueError(f"当前是{MODES[self.mode]}模式，未执行操作。")
        if kind in ("browser","window"):
            self.require("observe")
            op=(args or {}).get("operation")
            if getattr((args or {}).get("_video"),"destination",""):
                self.require("web")
            if op in ("点击","视频搜索","选片播放"):
                self.require("click")
            if op in ("填写","输入","视频搜索"):
                self.require("type")

    def permits(self,kind):
        try:
            self.require(kind)
            return True
        except ValueError:
            return False

    def tools(self):
        names={"jarvis_clock","jarvis_calculate"}
        if self.permits("app"):
            names.add("jarvis_find_apps")
        return names|{name for name,kind in ACTIONS.items() if self.permits(kind)}

    def instruction(self):
        return {"chat":"仅交谈和回答问题，禁止操作电脑或创建任务。",
                "plan":"仅分析需求、给出按顺序的计划和验证方法，不执行计划。",
                "agent":"按用户明确要求调用已启用的工具，由本机检查权限和执行。"}[self.mode]
