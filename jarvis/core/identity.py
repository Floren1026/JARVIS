"""Persistent assistant display name, separate from conversation and API settings."""
from pathlib import Path
from jarvis.paths import RUNTIME
import json
import os
import re
import tempfile

PROFILE = RUNTIME / "identity.json"
ASK = "你好，我是你的 AI 助手。想给我取个什么名字？可以直接说名字，或者说“跳过”。"
SKIP = {"取消", "跳过", "先跳过", "暂时不用", "以后再说", "先不取", "算了", "不用了", "不改了", "先不改"}
VALID = re.compile(r"[\u3400-\u9fffA-Za-z0-9][\u3400-\u9fffA-Za-z0-9 ·_-]{0,19}")
SET = re.compile(
    r"^(?:(?:好的|好|那|嗯|呃|请|以后|从现在开始|从今天起|今后)[，, ]*)*"
    r"(?:你(?:的名字)?(?:以后)?(?:就)?(?:叫做|叫|改名为|改成|改叫|取名为)|"
    r"(?:把|将)你(?:的)?名字改(?:为|成)|给你(?:起|取)(?:一?个)?名字叫|"
    r"给你改名(?:为|叫)|改名为|就叫你|就叫|我叫你|/name\s+)[：:，, ]*(.+?)(?:吧|好了)?$",re.I)
QUESTION = re.compile(r"(?:请问|告诉我)?你(?:现在)?(?:叫什么(?:名字|名)?|的名字(?:是什么|是啥|呢)|叫啥(?:名字)?|是谁)(?:啊|呢|呀|来着)?")
RESERVED = re.compile(r"^(?:我|你|他|她|它|什么|哪个|谁|啥|怎么|好|不|别|请|帮|查|取消|打开|切换|播放|执行|继续|接着|调用|运行|保存|技能|提醒|现在|今天|明天|停止|结束|查看|浏览器|登录|搜索|关闭|启动|自主|补充目标|计算|访问|读取|列出|输入|点击|设置|确认|新对话|测试一下|谢谢|可以|稍等|等一下|先不|暂时|以后再|随便|不知道|没想好|想想|算了|跳过|早上好|晚上好|嗨|哈喽|hello|hi\b|sk-)",re.I)


class Identity:
    def __init__(self):
        self.path = PROFILE
        self.editing = False
        self.name = ""
        self.asked = self.path.exists()
        if self.asked:
            try:
                value = json.loads(self.path.read_text(encoding="utf8"))["name"]
                if isinstance(value,str) and VALID.fullmatch(value):
                    self.name = value
            except (OSError,ValueError,TypeError,KeyError):
                pass

    @property
    def display(self):
        return self.name or "AI 助手"

    def save(self, name):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False,mode="w",encoding="utf8") as f:
            json.dump({"name":name}, f, ensure_ascii=False)
        try:
            os.replace(f.name,self.path)
        finally:
            Path(f.name).unlink(missing_ok=True)
        self.name=name
        self.asked=True

    def welcome(self):
        if self.asked:
            return None
        try:
            self.save("")
        except OSError:
            return "无法保存取名设置，请检查项目目录权限。"
        self.editing=True
        return ASK

    def prompt(self):
        self.editing=True
        return "想让我叫什么？直接说出或输入新名字，也可以说“取消”。"

    def parse(self,text):
        q=text.strip().rstrip("。！？!?，, ").strip()
        if QUESTION.fullmatch(q):
            return "query", ""
        if q in ("给你改名","给你取名","修改你的名字","改名字","改名","/name","给你换个名字"):
            return "edit",""
        if self.editing and q in SKIP:
            return "skip",""
        if text.rstrip().endswith(("?","？")):
            return None
        match=SET.fullmatch(q)
        if match:
            name=match[1].strip(" “”\"「」‘’").strip()
            if re.match(r"^(?:什么|谁|啥|我|他|她|别人|一下|哪个|人家)",name) or name.endswith(("吗","么","呢","是不是")):
                return None
        elif (self.editing and q and not RESERVED.match(q) and VALID.fullmatch(q)
              and not re.search(r"时间|天气|几点|提醒|任务|闹钟|聊天|一下|可以吗|帮我|打开|播放|[吗呢]$", q)
              and (len(q)<=6 or q.isascii())):
            name=q
        else:
            return None
        if not VALID.fullmatch(name) or name.lower().startswith("sk-"):
            return "invalid",""
        return "set",name

    def handle(self,text):
        event=self.parse(text)
        if not event:
            self.editing=False
            return None
        action,name=event
        if action=="query":
            return f"我叫{self.name}。" if self.name else "我还没有名字。点顶部的“给我取名”就能为我取名。"
        if action=="edit":
            return self.prompt()
        if action=="invalid":
            return "请用 1 到 20 个字取名，可用中文、英文、数字、空格、间隔号、短横线或下划线。"
        if action=="skip":
            self.editing=False
            return "好的，保留原名。" if self.name else "好，以后想好了再点顶部的“给我取名”。"
        try:
            self.save(name)
        except OSError:
            return "名字保存失败，原来的名字没有变。请检查项目目录权限。"
        self.editing=False
        return f"好呀，以后我就叫{name}。"
