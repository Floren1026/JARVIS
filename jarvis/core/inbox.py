"""Read-only, in-memory processing of newly posted Windows toast previews."""
import asyncio
import json
import re
from collections import defaultdict
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Options:
    enabled: bool = False
    sources: str = "微信，WeChat，Weixin，QQ，飞书，钉钉，Microsoft Teams，Outlook，Microsoft Outlook，Outlook (new)，邮件"
    speak: bool = False

    def names(self):
        return {s.strip().casefold() for s in re.split(r"[,，;；\n、]", self.sources) if s.strip()}


def load(profile):
    rows = profile.sql("SELECT data FROM settings WHERE id=20")
    return Options(**json.loads(rows[0][0])) if rows else Options()


def save(profile, options):
    if options.enabled and not options.names():
        raise ValueError("请填写需要提醒的应用名称。")
    profile.sql("INSERT OR REPLACE INTO settings(id,data) VALUES(20,?)", json.dumps(asdict(options)))


@dataclass(frozen=True)
class Preview:
    app: str
    title: str
    body: str


SECRET = re.compile(r"验证码|动态码|口令|密码|校验码|授权码|安全码|一次性代码|登录码|取件码|"
                    r"\b(?:OTP|password|passcode|PIN|(?:security|verification|login|sign-in|access|one[- ]time) code)\b|"
                    r"(?<!\d)\d{5,}(?!\d)|^\s*\d{4}\s*$", re.I | re.M)
ACTION = re.compile(r"请|需要|确认|截止|提交|取消|改到|改为|提前|推迟|延期|回复|尽快|重要|紧急|"
                    r"deadline|please|urgent|rescheduled|cancelled", re.I)
DATE = re.compile(r"今天|明天|后天|[周星期][一二三四五六日天]|[上下]午|晚上|"
                  r"[一二三四五六七八九十\d](?:点|时|月|日|:\d\d)|tomorrow|today", re.I)


def preview(app, lines):
    lines = [s.strip() for s in lines if s and s.strip()]
    if not lines or SECRET.search("\n".join(lines)):
        return Preview(app, "", "有一条通知，详情请在原应用查看")
    # Treat content as plain data. Never pass it to a model or action parser.
    def clean(value):
        return " ".join(re.sub(r"(?i)(?:https?://|www\.)[^\s，。！？]+", "网页链接", value).split())[:500]
    title = clean(lines[0])[:24] if len(lines)>1 else ""
    return Preview(app, title, clean("。".join(lines[1:] if title else lines)))


def digest(items):
    """Group bursts by sender and favor recent changes, actions and deadlines."""
    groups = defaultdict(list)
    for item in items:
        groups[item.app, item.title].append(item.body)
    parts = []
    def score(line):
        return 2 * bool(ACTION.search(line)) + bool(DATE.search(line))
    for (app, title), bodies in groups.items():
        sentences = list(dict.fromkeys(s.strip() for body in bodies
                         for s in re.split(r"[。！!？?；;\n]+", body) if s.strip()))
        chosen = sorted(range(len(sentences)), key=lambda i:(score(sentences[i]),i), reverse=True)[:2]
        best = [sentences[i] for i in sorted(chosen) if score(sentences[i]) or i == chosen[0]]
        text = "。".join(best) or "有新消息"
        count = f"（{len(bodies)}条）" if len(bodies)>1 else ""
        label = app + (" · "+title if title else "") + count
        parts.append((max(map(score,best), default=0), label+"："+text[:72]+("…" if len(text)>72 else "")))
    parts.sort(key=lambda p:p[0], reverse=True)
    lines = [part for _,part in parts[:3]]
    if len(parts)>3:
        lines.append(f"另有 {len(parts)-3} 组消息，请在原应用查看。")
    return "\n".join(lines)


def collect(items, names, since, seen, binding, cancelled):
    found, keys = [], set()
    for item in items:
        if cancelled():
            break
        try:
            created = item.creation_time.timestamp()
            if created <= since:
                continue
            info = item.app_info
            app = info.display_info.display_name.strip()
            key = info.app_user_model_id, item.id, created
            if app.casefold() not in names or key in seen or key in keys:
                continue
            view = item.notification.visual.get_binding(binding)
            if view:
                found.append((created, preview(app, [el.text for el in view.get_text_elements()])))
                keys.add(key)
        except (AttributeError, OSError, RuntimeError, ValueError):
            continue  # A notification can disappear while enumerating it.
    return [p for _,p in sorted(found,key=lambda pair:pair[0])], keys


def listener():
    from winrt.windows.ui.notifications.management import UserNotificationListener
    return UserNotificationListener.current


def poll(names, since, seen, cancelled):
    from winrt.runtime import init_apartment, uninit_apartment, ApartmentType
    from winrt.windows.ui.notifications import NotificationKinds, KnownNotificationBindings
    async def read():
        source = listener()
        if source.get_access_status().name != "ALLOWED":
            raise PermissionError
        items = await source.get_notifications_async(NotificationKinds.TOAST)
        return collect(items, names, since, seen, KnownNotificationBindings.toast_generic, cancelled)
    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        return asyncio.run(asyncio.wait_for(read(), timeout=8))
    finally:
        uninit_apartment()

