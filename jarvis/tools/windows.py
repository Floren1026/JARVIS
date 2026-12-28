"""Local window discovery and narrowly targeted Windows UI Automation."""
import json
import os
from pathlib import Path
import re
import subprocess
import time
import win32gui as gui
import win32process
import pywintypes
from . import MissingTarget

SHELL = Path(os.environ["SystemRoot"])/r"System32\WindowsPowerShell\v1.0\powershell.exe"
SCRIPT = Path(__file__).with_name("window_controls.ps1")


def foreground():
    """Return None for JARVIS, {} for unavailable windows, or a local identity."""
    try:
        h=gui.GetForegroundWindow()
        if not h:
            return {}
        pid=win32process.GetWindowThreadProcessId(h)[1]
        if pid==os.getpid():
            return None
        if not gui.IsWindowVisible(h) or gui.IsIconic(h) or gui.GetWindow(h,4):
            return {}
        title=gui.GetWindowText(h).strip()
        if title and title!="Program Manager":
            return dict(handle=h,pid=pid,title=title)
    except pywintypes.error:
        pass
    return {}


def windows():
    result = []
    def visit(h, _):
        try:
            title = gui.GetWindowText(h).strip()
            pid = win32process.GetWindowThreadProcessId(h)[1]
            if (gui.IsWindowVisible(h) and title and title != "Program Manager"
                    and pid != os.getpid() and not gui.GetWindow(h, 4)):
                result.append(dict(handle=h, title=title, pid=pid))
        except pywintypes.error:
            pass
        return True
    gui.EnumWindows(visit, None)
    return result


def select(query, wait=False, exclude=None):
    q = query.strip().casefold()
    if not q:
        raise ValueError("请指定窗口。")
    end = time.monotonic() + (4 if wait else 0)
    while True:
        found = [w for w in windows() if q in w["title"].casefold()]
        if exclude is not None:
            found = [w for w in found if (w["handle"],w["pid"]) not in exclude]
        exact = [w for w in found if w["title"].casefold()==q]
        found = exact or found
        if found or time.monotonic() >= end:
            break
        time.sleep(.2)
    if not found:
        if exclude is not None:
            raise ValueError("没有找到新打开的匹配窗口，未操作已有窗口。请检查应用是否复用了旧窗口。")
        raise MissingTarget("没有找到目标窗口，请先打开它。")
    if len(found)!=1:
        raise ValueError("有多个匹配窗口，请用完整标题指定一个。")
    return found[0]


def native(window, mode, opts):
    """Legacy WinForms controls that UIA exposes only as panes."""
    import ctypes as c
    from ctypes import wintypes as wt
    send = c.WinDLL("user32",use_last_error=True).SendMessageTimeoutW
    send.argtypes=[wt.HWND,wt.UINT,wt.WPARAM,c.c_void_p,wt.UINT,wt.UINT,c.POINTER(c.c_size_t)]
    def message(handle,msg,n=0,buf=None):
        out=c.c_size_t()
        if not send(handle,msg,n,buf,2,1500,c.byref(out)):
            raise ValueError("控件没有响应，请检查窗口。")
        return out.value
    rows=[]
    def visit(h,_):
        if not gui.IsWindowVisible(h) or not gui.IsWindowEnabled(h):
            return True
        if win32process.GetWindowThreadProcessId(h)[1]!=window["pid"]:
            return True
        cls=gui.GetClassName(h).lower()
        style=gui.GetWindowLong(h,-16)
        if re.match(r"^(?:windowsforms\d+\.)?button(?:\.|$)",cls) and style&15 in (0,1,11):
            kind="click"
            caption=c.create_unicode_buffer(256)
            message(h,13,len(caption),caption)
            name=caption.value
            if not name:
                return True
        elif re.match(r"^(?:windowsforms\d+\.)?edit(?:\.|$)",cls) and not style&0x820:
            kind="fill"
            name=""
        else:
            return True
        rows.append(dict(id="hwnd:"+str(h),kind=kind,name=name))
        return True
    gui.EnumChildWindows(window["handle"],visit,None)
    if mode=="list":
        return rows
    selected=dict(id=opts["id"],kind=mode,name=opts["name"])
    if selected not in rows:
        raise ValueError("目标控件已变化。")
    h=int(opts["id"][5:])
    if mode=="click":
        message(h,0xF5)
    else:
        if message(h,14):
            raise ValueError("输入框已有内容，未覆盖。")
        buf=c.create_unicode_buffer(opts["text"])
        message(h,12,0,buf)
        check=c.create_unicode_buffer(len(buf)+1)
        message(h,13,len(check),check)
        if check.value!=opts["text"]:
            raise ValueError("不能确认输入结果，已停止。")
    return True


def automation(window, mode="list", **opts):
    if opts.get("id","").startswith("hwnd:"):
        return native(window,mode,opts)
    # Input is JSON over stdin. No model text is interpolated into PowerShell.
    payload = dict(window, mode=mode, editor="记事本" in window["title"] or
                   "notepad" in window["title"].lower(), **opts)
    try:
        run = subprocess.run([str(SHELL),"-NoProfile","-NonInteractive","-Command",
            SCRIPT.read_text(encoding="utf8")],input=(json.dumps(payload)+"\n").encode(),
            capture_output=True,timeout=8,creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise ValueError("控件请求超时，结果未知，请检查窗口后再试。") from None
    if run.returncode or not run.stdout.strip():
        raise ValueError("控件已变化、不支持操作或已有内容，请检查窗口。")
    output=json.loads(run.stdout.decode("utf-8-sig"))
    return native(window,mode,opts) if mode=="list" and not output else output


def inspect(text):
    if text in ("查看窗口","列出窗口","有哪些窗口","查看打开的窗口"):
        return "\n".join(w["title"] for w in windows()[:25]) or "没有找到可用窗口。"
    match = re.fullmatch(r"(?:查看|列出)(.+?)的(?:按钮|控件)",text)
    if match:
        rows = automation(select(match[1]))
        return "\n".join(("按钮 · " if row["kind"]=="click" else "输入框 · ")+
                         (row["name"] or "未命名") for row in rows[:35]) or "没有找到支持的可见控件。"


def local(text):
    text = re.sub(r"^(?:请|帮我|麻烦)+","",text.strip())
    m = re.fullmatch(r"(切换到|最小化|最大化|还原)(.+?)(?:窗口)?",text)
    if m:
        return "window",dict(window=m[2],operation=m[1],control="",text="")
    m = re.fullmatch(r"(?:在)?(.+?)(?:里|中|上)点击(.+?)(?:按钮)?",text)
    if m:
        return "window",dict(window=m[1],operation="点击",control=m[2],text="")
    m = re.fullmatch(r"(?:在|往)(.+?)(?:里|中)(?:的(.+?)输入框)?(?:输入|写入)[：:]?(.+)",text)
    if m:
        return "window",dict(window=m[1],operation="输入",control=m[2] or "",text=m[3])


def prepare(args,wait=False,exclude=None,*,bound=None):
    window = bound if bound is not None else select(args["window"],wait,exclude)
    if bound is not None and bound not in windows():
        raise ValueError("新窗口已变化，请重新核对。")
    title = window["title"]
    op = args["operation"]
    h = window["handle"]
    def check():
        if window not in windows():
            raise ValueError("窗口已变化，操作已停止。")
    if op in ("切换到","最大化","最小化","还原"):
        def change():
            check()
            try:
                if op!="切换到" or gui.IsIconic(h):
                    gui.ShowWindow(h, {"最大化":3,"最小化":6}.get(op,9))
                if op=="切换到":
                    gui.SetForegroundWindow(h)
                state=gui.GetWindowPlacement(h)[1]
                ok={"切换到":gui.GetForegroundWindow()==h,"最小化":bool(gui.IsIconic(h)),
                    "最大化":state==3,"还原":state==1}[op]
            except pywintypes.error:
                ok=False
            if not ok:
                raise ValueError("Windows 未确认窗口状态，已停止后续操作。")
            return f"已{op}「{title}」。"
        return title,f"{op}「{title}」",change

    if op not in ("点击","输入"):
        raise ValueError("不支持此操作。")
    mode = "click" if op=="点击" else "fill"
    name = args["control"].strip()
    content = args["text"]
    if mode=="fill" and (not content or len(content)>300 or not content.isprintable()):
        raise ValueError("仅支持一行、最多 300 字的普通文本。")
    names={name}
    if mode=="click" and args["window"]=="当前窗口" and name.endswith("按钮") and len(name)>2:
        names.add(name[:-2])
    rows = [row for row in automation(window) if row["kind"]==mode and
            (row["name"] in names or (not name and mode=="fill"))]
    if len(rows)!=1:
        raise ValueError("无法唯一定位控件，请先查看该窗口的控件并指定名称。")
    row=rows[0]
    action = f"点击按钮「{name}」" if mode=="click" else f"的「{row['name'] or '空输入框'}」中写入「{content}」"
    def apply():
        check()
        if not automation(window,mode,id=row["id"],name=row["name"],text=content):
            raise ValueError("无法核对控件操作结果。")
        return "已向按钮发送点击请求。" if mode=="click" else "已写入并核对文字，未按回车。"
    return title,f"在「{title}」{action}",apply
