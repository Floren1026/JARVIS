"""Local reminders. All timestamps use the Windows local clock."""
from datetime import datetime, timedelta
from contextlib import closing
import sqlite3
from jarvis.paths import RUNTIME

DB = RUNTIME / "reminders.sqlite3"
RULES = {"once":"仅一次", "daily":"每天", "weekdays":"周一至周五", "weekly":"每周"}
STAMP = "%Y-%m-%d %H:%M:%S"


def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=2)
    try:
        if con.execute("PRAGMA user_version").fetchone()[0] == 0:
            with con:
                con.execute("BEGIN IMMEDIATE")
                con.execute("CREATE TABLE IF NOT EXISTS alerts(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                            "due TEXT,title TEXT,done INTEGER DEFAULT 0)")
                columns = {r[1] for r in con.execute("PRAGMA table_info(alerts)")}
                if "rule" not in columns:
                    con.execute("ALTER TABLE alerts ADD COLUMN rule TEXT NOT NULL DEFAULT 'once'")
                    con.execute("DROP INDEX IF EXISTS pending")
                con.execute("CREATE UNIQUE INDEX IF NOT EXISTS pending ON alerts(due,title,rule) WHERE done=0")
                con.execute("PRAGMA user_version=1")
        return con
    except Exception:
        con.close()
        raise


def next_due(start, rule, now):
    """Advance to the next local slot, skipping missed intervals after sleep."""
    if rule not in RULES or rule == "once":
        raise ValueError("请选择有效的重复频率。")
    day = max(start.date(), now.date())
    candidate = datetime.combine(day, start.time())
    if candidate <= now:
        candidate += timedelta(days=1)
    if rule == "weekly":
        candidate += timedelta(days=(start.weekday()-candidate.weekday()) % 7)
    elif rule == "weekdays" and candidate.weekday() >= 5:
        candidate += timedelta(days=7-candidate.weekday())
    return candidate


def validate(due, title, rule):
    when = datetime.strptime(due, STAMP)
    if rule not in RULES or (rule == "weekdays" and when.weekday() >= 5):
        raise ValueError("请检查重复频率，周一至周五的提醒需从周一至周五开始。")
    if when <= datetime.now() or not title.strip() or len(title)>150 or not title.isprintable():
        raise ValueError("请提供未来的时间和简短的提醒内容。")
    if when.year > 9998:
        raise ValueError("提醒时间超出范围。")
    return when.strftime(STAMP)


def entries(state=0):
    with closing(db()) as con:
        order = "due,id" if state == 0 else "due DESC,id DESC LIMIT 100"
        return con.execute("SELECT id,due,title,rule FROM alerts WHERE done=? ORDER BY "+order,
                           (state,)).fetchall()


def reminders(command):
    if command == "查看提醒":
        rows = entries()
        return "\n".join(f"{i} · {d} · {RULES[r]} · {t}" for i,d,t,r in rows[:30]) or "目前没有待提醒的事项。"
    with closing(db()) as con, con:
        changed = con.execute("UPDATE alerts SET done=2 WHERE id=? AND done=0",(command[4:],)).rowcount
        return "已取消提醒。" if changed else "没有找到这个提醒。"


def deliver(now, notify):
    if not DB.exists():
        return
    with closing(db()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT id,due,title,rule FROM alerts WHERE done=0 AND due<=? ORDER BY due,id LIMIT 1",
                          (now.strftime(STAMP),)).fetchone()
        if not row:
            return
        alert_id, due, title, rule = row
        if rule == "once":
            con.execute("UPDATE alerts SET done=1 WHERE id=?", (alert_id,))
        else:
            following = next_due(datetime.fromisoformat(due), rule, now).strftime(STAMP)
            con.execute("INSERT INTO alerts(due,title,rule,done) VALUES(?,?,?,1)", (due,title,rule))
            # Keep the series ID stable for voice cancellation.
            con.execute("UPDATE alerts SET due=? WHERE id=?", (following,alert_id))
        notify("时间到了，该"+title+"了。")
        return title


def save_alert(due, title, rule="once"):
    title = title.strip()
    due = validate(due, title, rule)
    with closing(db()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        if rule != "once":
            existing = con.execute("SELECT due FROM alerts WHERE done=0 AND rule=? AND title=? "
                                   "AND substr(due,12)=?",(rule,title,due[11:]))
            for (other,) in existing:
                if rule != "weekly" or datetime.fromisoformat(other).weekday() == datetime.fromisoformat(due).weekday():
                    return f"已有相同提醒，下一次是 {other}。"
        added = con.execute("INSERT OR IGNORE INTO alerts(due,title,rule) VALUES(?,?,?)",(due,title,rule)).rowcount
    if not added:
        return f"已有相同提醒，下一次是 {due}。"
    when = due[:-3] if due.endswith(":00") else due
    if rule == "once":
        return f"已安排「{title}」，我会在 {when} 提醒你。"
    return f"已安排「{title}」，从 {when} 开始，{RULES[rule]}提醒你。"
