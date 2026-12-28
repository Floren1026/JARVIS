"""Local skill library. Never stores run arguments, browser handles or error text."""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
import re
import sqlite3
from .memory import SENSITIVE

SCHEMA = """
CREATE TABLE IF NOT EXISTS skills(
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE,
    recipe TEXT UNIQUE, runs INTEGER DEFAULT 0, failed_step INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS workflow_hits(
    recipe TEXT, day TEXT, visit TEXT, hits INTEGER,
    PRIMARY KEY(recipe, day, visit));
CREATE TABLE IF NOT EXISTS workflow_ignored(recipe TEXT PRIMARY KEY);
"""


@dataclass(frozen=True)
class Skill:
    id: int
    name: str
    recipe: str
    runs: int
    failed_step: int

    def warning(self):
        if self.failed_step:
            return f"上次在第 {self.failed_step} 步停止，请先核对目标和权限。"
        return ""


class Skills:
    def __init__(self,path):
        self.path=path

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path,timeout=2)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def active(db):
        return bool(db.execute("SELECT 1 FROM settings WHERE id=4 AND data='1'").fetchone())

    def enabled(self):
        with closing(sqlite3.connect(self.path)) as db:
            return self.active(db)

    def configure(self,on):
        with self.transaction() as db:
            db.execute("INSERT OR REPLACE INTO settings(id,data) VALUES(4,?)",("1" if on else "0",))
            if not on:
                db.execute("DELETE FROM workflow_hits")
                db.execute("DELETE FROM workflow_ignored")

    def saved(self):
        with closing(sqlite3.connect(self.path)) as db:
            return [Skill(*row) for row in db.execute("SELECT * FROM skills ORDER BY id DESC")]

    def get(self,name):
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute("SELECT * FROM skills WHERE name=?",(name,)).fetchone()
            if not row:
                raise ValueError("未找到该技能，请说“查看技能”核对名称。")
            return Skill(*row)

    def save(self,name,recipe):
        name=name.strip()
        if not re.fullmatch(r"[\w ·-]{1,24}",name) or SENSITIVE.search(name):
            raise ValueError("请用 1 至 24 个字为技能命名，不要包含敏感信息。")
        with self.transaction() as db:
            cur=db.execute("INSERT OR IGNORE INTO skills(name,recipe) VALUES(?,?)",(name,recipe))
            if not cur.rowcount:
                raise ValueError("名称或流程已存在，请检查已保存的技能。")
            db.execute("DELETE FROM workflow_hits WHERE recipe=?",(recipe,))
            db.execute("DELETE FROM workflow_ignored WHERE recipe=?",(recipe,))
            return cur.lastrowid

    def delete(self,skill_id):
        with self.transaction() as db:
            db.execute("DELETE FROM skills WHERE id=?",(skill_id,))

    def outcome(self,skill_id,failed_step=0):
        with self.transaction() as db:
            db.execute("UPDATE skills SET runs=runs+?,failed_step=? WHERE id=?",
                       (int(not failed_step),failed_step,skill_id))

    def ignored(self,recipe):
        with closing(sqlite3.connect(self.path)) as db:
            return bool(db.execute("SELECT 1 FROM workflow_ignored WHERE recipe=?",(recipe,)).fetchone())

    def dismiss(self,recipe):
        with self.transaction() as db:
            if self.active(db):
                db.execute("DELETE FROM workflow_hits WHERE recipe=?",(recipe,))
                db.execute("INSERT OR IGNORE INTO workflow_ignored VALUES(?)",(recipe,))

    @staticmethod
    def _eligible(db,today):
        db.execute("DELETE FROM workflow_hits WHERE day<?",((today-timedelta(days=29)).isoformat(),))
        return dict(db.execute("""SELECT recipe,sum(hits) FROM workflow_hits WHERE day<=?
                   GROUP BY recipe HAVING sum(hits)>=3 AND
                   (count(DISTINCT day)>=2 OR count(DISTINCT visit)>=2)
                   ORDER BY max(day) DESC""",(today.isoformat(),)))

    def suggestions(self,today=None):
        with self.transaction() as db:
            return self._eligible(db,today or date.today()) if self.active(db) else {}

    def observe(self,recipe,visit,today=None):
        today=today or date.today()
        with self.transaction() as db:
            if not self.active(db):
                return False
            if db.execute("SELECT 1 FROM skills WHERE recipe=? UNION ALL SELECT 1 FROM workflow_ignored WHERE recipe=?",
                          (recipe,recipe)).fetchone():
                return False
            before=self._eligible(db,today)
            db.execute("""INSERT INTO workflow_hits VALUES(?,?,?,1)
                          ON CONFLICT(recipe,day,visit) DO UPDATE SET hits=min(2,hits+1)""",
                       (recipe,today.isoformat(),visit))
            return recipe not in before and recipe in self._eligible(db,today)

