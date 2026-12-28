"""Policy, local profile, conversation archive and durable report queue."""
import json
import sqlite3
from contextlib import closing
from uuid import uuid4

from jarvis.paths import INSTALLED
from .policy import Policy
from .skills import Skills, SCHEMA as SKILL_SCHEMA
from .learning import Learner, SCHEMA

from .memory import Memory, migrate


class Profile(Memory):
    def __init__(self,root):
        root.mkdir(parents=True,exist_ok=True)
        self.path=root/"assistant.sqlite3"
        with closing(sqlite3.connect(self.path)) as db,db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, data TEXT);
            CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT UNIQUE);
            CREATE TABLE IF NOT EXISTS notices(key TEXT PRIMARY KEY,created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY AUTOINCREMENT, session TEXT, human TEXT, reply TEXT);
            CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT, due REAL, prompt TEXT,
                state TEXT, report TEXT DEFAULT '', lease REAL DEFAULT 0, token TEXT);
            """)
            migrate(db)
            db.executescript(SCHEMA)
            db.executescript(SKILL_SCHEMA)
        self.skills=Skills(self.path)
        self.learner=Learner(self.path)
        self.reload()

    def voice_index(self, default):
        rows = self.sql("SELECT data FROM settings WHERE id=21")
        return int(rows[0][0]) if rows and rows[0][0] in ("0","1","2","3","4") else default

    def set_voice(self, index):
        self.sql("INSERT OR REPLACE INTO settings(id,data) VALUES(21,?)",str(index))

    def sql(self,query,*values):
        with closing(sqlite3.connect(self.path)) as db,db:
            return db.execute(query,values).fetchall()

    def healthy(self):
        return self.sql("PRAGMA quick_check")==[("ok",)]

    def reload(self):
        rows=self.sql("SELECT data FROM settings WHERE id=1")
        data=json.loads(rows[0][0]) if rows else {}
        self.policy=Policy(data.get("mode","agent"),data.get("disabled",[]))
        self.archive=data.get("archive",False)
        self.recall=data.get("recall",False)
        self.confirm_actions=data.get("confirm_actions",INSTALLED)
        self.paper_lookup=data.get("paper_lookup") is True

    def save(self,mode,disabled,archive,recall,confirm_actions=None,*,paper_lookup=None):
        if confirm_actions is None:
            confirm_actions=self.confirm_actions
        data=dict(mode=mode,disabled=sorted(disabled),archive=archive,recall=recall,
                  confirm_actions=bool(confirm_actions),
                  paper_lookup=self.paper_lookup if paper_lookup is None else bool(paper_lookup))
        self.sql("INSERT OR REPLACE INTO settings VALUES(1,?)",json.dumps(data))
        self.reload()

    def video_browser(self):
        rows=self.sql("SELECT data FROM settings WHERE id=5")
        return rows[0][0] if rows else "跟随常用浏览器"

    def set_video_browser(self,name):
        self.sql("INSERT OR REPLACE INTO settings(id,data) VALUES(5,?)",name)

    def sessions(self):
        return self.sql("SELECT session,human FROM turns WHERE id IN (SELECT min(id) FROM turns GROUP BY session) ORDER BY id DESC")

    def transcript(self,session):
        return self.sql("SELECT human,reply FROM turns WHERE session=? ORDER BY id",session)

    def delete_session(self,session):
        return self.sql("DELETE FROM turns WHERE session=?",session)

    def add_turn(self,session,human,reply):
        return self.sql("INSERT INTO turns(session,human,reply) VALUES(?,?,?)",session,human,reply)

    def report_by_id(self,number):
        return self.sql("SELECT report,state FROM jobs WHERE id=?",number)

    def last_session(self):
        rows=self.sql("SELECT session FROM turns ORDER BY id DESC LIMIT 1")
        return rows[0][0] if rows else uuid4().hex

    def history(self,session):
        rows=self.sql("SELECT human,reply FROM turns WHERE session=? ORDER BY id DESC LIMIT 6",session)
        return [dict(role=role,content=value) for a,b in reversed(rows) for role,value in (("user",a),("assistant",b))]

    def schedule(self, prompt, due):
        self.policy.require("job")
        if not 1<=len(prompt.strip())<=2000:
            raise ValueError("任务要求限 1 至 2000 字。")
        return self.sql("INSERT INTO jobs(due,prompt,state) VALUES(?,?,'queued') RETURNING id",due,prompt)[0][0]

    def jobs(self):
        return self.sql("SELECT id,due,prompt,state,report FROM jobs ORDER BY id DESC")

    def cancel(self,i):
        self.sql("UPDATE jobs SET state='cancelled' WHERE id=? AND state IN ('queued','running')",i)

    def claim(self,now):
        self.reload()
        if not self.policy.permits("job"):
            return None
        token=uuid4().hex
        rows=self.sql("""UPDATE jobs SET state='running',lease=?,token=? WHERE id=(
            SELECT id FROM jobs WHERE (state='queued' AND due<=?) OR (state='running' AND lease<?)
            ORDER BY due,id LIMIT 1) RETURNING id,prompt,token""",now+300,token,now,now)
        return rows[0] if rows else None

    def finish(self,i,token,report,ok):
        return bool(self.sql("""UPDATE jobs SET state=?,report=? WHERE id=? AND token=?
            AND state='running' RETURNING id""","done" if ok else "failed",report,i,token))
