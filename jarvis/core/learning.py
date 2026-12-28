"""Opt-in local preference suggestions. No chat messages or destinations are stored."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
import re
import sqlite3
from .memory import FIELDS, SENSITIVE, BROWSERS

OPTIONS = {
    "style": ("简洁","详细","直接","分点回答","先说结论"),
    "language": ("中文","英文","日语","法语","简体中文","繁体中文"),
    "browser": BROWSERS,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS learning_hits(
    category TEXT, choice TEXT, day TEXT, visit TEXT, hits INTEGER,
    PRIMARY KEY(category,choice,day,visit));
CREATE TABLE IF NOT EXISTS learning_proposals(
    id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT, choice TEXT,
    dismissed INTEGER DEFAULT 0, UNIQUE(category,choice));
CREATE TRIGGER IF NOT EXISTS learning_explicit AFTER INSERT ON memory
WHEN NEW.category != 'note' BEGIN
    DELETE FROM learning_hits WHERE category=NEW.category;
    DELETE FROM learning_proposals WHERE category=NEW.category AND dismissed=0;
END;
CREATE TRIGGER IF NOT EXISTS learning_edit AFTER UPDATE ON memory
WHEN NEW.category != 'note' BEGIN
    DELETE FROM learning_hits WHERE category=NEW.category;
    DELETE FROM learning_proposals WHERE category=NEW.category AND dismissed=0;
END;
"""


def preference(text):
    """Learn only short, direct requests about the assistant's own answers."""
    if len(text)>60 or SENSITIVE.search(text):
        return
    q=re.sub(r"\s+","",text).rstrip("。！!")
    q=re.sub(r"^(?:请|麻烦你|帮我|能不能|可以)(?:你)?","",q)
    q=re.sub(r"(?:一下|吧|好吗|可以吗)[？?]?$","",q)
    m=re.fullmatch(r"(?:用|使用|改用)(中文|英文|英语|日语|法语|简体中文|繁体中文)(?:来)?(?:回答|回复|解释|说)(?:我)?",q)
    if m:
        return "language","英文" if m[1]=="英语" else m[1]
    m=re.fullmatch(r"(?:回答|回复|解释|说得|讲得)?(?:再|更|尽量)?(简短|简洁|精简|简练|详细|具体|直接)(?:一些|一点|点|些|地)?(?:说|讲|回答|回复|解释)?",q)
    if m:
        value=m[1]
        return "style", ("详细" if value in ("详细","具体") else "直接" if value=="直接" else "简洁")
    if q in ("说重点","直接说重点","直接说结论","先说结论","先给结论","先说结论再解释","先说结论，再解释原因"):
        return "style","先说结论"
    if q in ("分点回答","分条回答","分点说","列成要点","分点讲"):
        return "style","分点回答"


@dataclass(frozen=True)
class Proposal:
    number: int
    category: str
    value: str
    count: int
    total: int

    @property
    def label(self):
        return f"{FIELDS[self.category]} · {self.value}"

    def prompt(self):
        return (f"最近 {self.total} 次相关选择中，有 {self.count} 次是「{self.value}」。"
                f"要把它存为{FIELDS[self.category]}吗？说“采纳建议{self.number}”或“忽略建议{self.number}”。")


class Learner:
    def __init__(self,path):
        self.path=path

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path,timeout=1)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def active(db):
        return bool(db.execute("SELECT 1 FROM settings WHERE id=3 AND data='1'").fetchone())

    def enabled(self):
        with closing(sqlite3.connect(self.path)) as db:
            return self.active(db)

    def configure(self,on):
        with self.transaction() as db:
            db.execute("INSERT OR REPLACE INTO settings(id,data) VALUES(3,?)",("1" if on else "0",))
            if not on:
                self._clear(db)

    @staticmethod
    def _clear(db):
        db.execute("DELETE FROM learning_hits")
        db.execute("DELETE FROM learning_proposals")

    def clear(self):
        with self.transaction() as db:
            self._clear(db)

    def _update(self,db,today):
        cutoff=(today-timedelta(days=29)).isoformat()
        db.execute("DELETE FROM learning_hits WHERE day<?",(cutoff,))
        rows=db.execute("""SELECT category,choice,sum(hits),count(DISTINCT visit),count(DISTINCT day)
                         FROM learning_hits WHERE day<=? GROUP BY category,choice""",(today.isoformat(),)).fetchall()
        ready={}
        for category,value,count,visits,days in rows:
            total=sum(r[2] for r in rows if r[0]==category)
            if count>=3 and count*4>=total*3 and max(visits,days)>=2:
                ready[category,value]=(count,total)
        for i,key,value in db.execute("SELECT id,category,choice FROM learning_proposals WHERE dismissed=0").fetchall():
            if (key,value) not in ready:
                db.execute("DELETE FROM learning_proposals WHERE id=?",(i,))
        return ready

    def observe(self,signal,visit,today=None):
        if not signal:
            return
        category,value=signal
        if value not in OPTIONS.get(category,()):
            return
        today=today or date.today()
        with self.transaction() as db:
            if not self.active(db):
                return
            if db.execute("SELECT 1 FROM memory WHERE category=?",(category,)).fetchone():
                return
            db.execute("""INSERT INTO learning_hits VALUES(?,?,?,?,1)
                          ON CONFLICT(category,choice,day,visit) DO UPDATE SET hits=min(2,hits+1)""",
                       (category,value,today.isoformat(),visit))
            ready=self._update(db,today)
            if signal not in ready:
                return
            if db.execute("SELECT 1 FROM learning_proposals WHERE category=? AND choice=?",signal).fetchone():
                return
            cur=db.execute("INSERT INTO learning_proposals(category,choice) VALUES(?,?)",signal)
            return Proposal(cur.lastrowid,category,value,*ready[signal])

    def review(self,today=None):
        with self.transaction() as db:
            if not self.active(db):
                return [],[]
            ready=self._update(db,today or date.today())
            pending=[Proposal(i,c,v,*ready[c,v]) for i,c,v in db.execute(
                "SELECT id,category,choice FROM learning_proposals WHERE dismissed=0 ORDER BY id DESC")]
            stats=db.execute("""SELECT category,choice,sum(hits) FROM learning_hits
                                GROUP BY category,choice ORDER BY category,sum(hits) DESC""").fetchall()
            return pending,stats

    def decide(self,number,accept,today=None):
        with self.transaction() as db:
            if not self.active(db):
                return "自主学习已关闭。"
            self._update(db,today or date.today())
            row=db.execute("SELECT category,choice FROM learning_proposals WHERE id=? AND dismissed=0",
                           (number,)).fetchone()
            if not row:
                return "这条建议已处理或已失效。"
            category,value=row
            if not accept:
                db.execute("UPDATE learning_proposals SET dismissed=1 WHERE id=?",(number,))
                return f"已忽略，以后不会再建议「{value}」。"
            if value not in OPTIONS.get(category,()):
                return "建议内容无效。"
            # Never overwrite an explicit preference. The memory trigger also
            # clears pending candidates for this field in the same transaction.
            if not db.execute("INSERT OR IGNORE INTO memory(category,note) VALUES(?,?)",row).rowcount:
                return "已有相同记忆或手动偏好，请在记忆页核对。"
            tip="仅在 JARVIS 打开普通网页时使用。" if category=="browser" else "模型需开启记忆召回才能使用。"
            return f"已记住，{FIELDS[category]}为「{value}」。"+tip

    def command(self,text):
        q=text.rstrip("。！! ")
        if q in ("采纳这条建议","接受这条建议","忽略这条建议","拒绝这条建议"):
            pending,_=self.review()
            if not pending:
                return "暂无待确认的学习建议。"
            if len(pending)!=1:
                return "有多条建议，请先说“查看学习建议”，再指定编号。"
            return self.decide(pending[0].number,q.startswith(("采纳","接受")))
        if q.rstrip("？?") in ("查看学习建议","查看记忆建议","有哪些学习建议"):
            if not self.enabled():
                return "自主学习默认关闭，可在管理里的学习页开启。"
            pending,_=self.review()
            return "\n".join(f"建议{p.number} · {p.label}（{p.count}/{p.total} 次）" for p in pending) or "暂无待确认的学习建议。"
        m=re.fullmatch(r"(?:请|帮我)?(采纳|接受|忽略|拒绝)(?:学习|记忆)?建议\s*([0-9]{1,9}|[一二三四五六七八九十])",q)
        if m:
            number=int(m[2]) if m[2].isdigit() else "零一二三四五六七八九十".index(m[2])
            return self.decide(number,m[1] in ("采纳","接受"))

