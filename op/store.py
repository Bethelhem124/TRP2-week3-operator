"""SQLite state: memory (3 scopes), outbox with idempotency keys, pipeline, approvals, checkpoints,
traces, kill switch. One file, so a restart resumes from what was written."""
import sqlite3, json, time, hashlib, pathlib, threading

SCHEMA = """
create table if not exists memory(id integer primary key, scope text, subject text, key text, value text,
  source text, at real, replaced_by integer, forgotten integer default 0);
create table if not exists outbox(idem text primary key, kind text, subject text, payload text,
  status text, created real, done real, result text);
create table if not exists pipeline(prospect text primary key, company text, stage text, reason text, updated real);
create table if not exists approvals(id text primary key, kind text, subject text, payload text,
  status text, created real, decided real, note text);
create table if not exists checkpoints(run text primary key, step integer, state text, at real);
create table if not exists traces(id integer primary key, at real, trigger text, agent text, context_sources text,
  context_chars integer, model text, cost_usd real, action text, tier text, decision text, reason text);
create table if not exists control(key text primary key, value text);
create table if not exists forecasts(id integer primary key, at real, plan text, metric text, predicted real, actual real);
"""

class Store:
    def __init__(self, path):
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()
        self.clock = time.time

    def x(self, sql, args=()):
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    # ---- memory
    def remember(self, scope, subject, key, value, source):
        old = self.x("select id from memory where scope=? and subject=? and key=? and replaced_by is null and forgotten=0",
                     (scope, subject, key))
        with self.lock:
            cur = self.db.execute("insert into memory(scope,subject,key,value,source,at) values(?,?,?,?,?,?)",
                                  (scope, subject, key, json.dumps(value), source, self.clock()))
            new = cur.lastrowid
            for (oid,) in old:
                self.db.execute("update memory set replaced_by=? where id=?", (new, oid))
        return new

    def recall(self, scope, subject, key=None):
        q = "select key,value,source,at from memory where scope=? and subject=? and replaced_by is null and forgotten=0"
        args = [scope, subject]
        if key:
            q += " and key=?"; args.append(key)
        rows = self.x(q, args)
        return {k: {"value": json.loads(v), "source": s, "at": a} for k, v, s, a in rows}

    def forget(self, scope, subject):
        self.x("update memory set forgotten=1 where scope=? and subject=?", (scope, subject))

    # ---- outbox: record intent before the side effect, mark done after; a retry with the same key is a no-op
    @staticmethod
    def idem(*parts):
        return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:24]

    def outbox_claim(self, idem, kind, subject, payload):
        row = self.x("select status,result from outbox where idem=?", (idem,))
        if row:
            return row[0]
        self.x("insert into outbox(idem,kind,subject,payload,status,created) values(?,?,?,?,?,?)",
               (idem, kind, subject, json.dumps(payload), "pending", self.clock()))
        return None

    def outbox_done(self, idem, result):
        self.x("update outbox set status='done', done=?, result=? where idem=?", (self.clock(), json.dumps(result), idem))

    def outbox_pending(self):
        return self.x("select idem,kind,subject,payload from outbox where status='pending'")

    # ---- pipeline
    def stage(self, prospect, company=None, stage=None, reason=""):
        cur = self.x("select stage from pipeline where prospect=?", (prospect,))
        if stage is None:
            return cur[0][0] if cur else None
        self.x("insert into pipeline(prospect,company,stage,reason,updated) values(?,?,?,?,?) "
               "on conflict(prospect) do update set stage=excluded.stage, reason=excluded.reason, updated=excluded.updated",
               (prospect, company or "", stage, reason, self.clock()))

    # ---- approvals
    def ask(self, kind, subject, payload):
        aid = self.idem("approval", kind, subject, json.dumps(payload, sort_keys=True))
        if not self.x("select 1 from approvals where id=?", (aid,)):
            self.x("insert into approvals values(?,?,?,?,?,?,?,?)",
                   (aid, kind, subject, json.dumps(payload), "waiting", self.clock(), None, ""))
        return aid

    def decide(self, aid, status, note=""):
        self.x("update approvals set status=?, decided=?, note=? where id=?", (status, self.clock(), note, aid))

    def approval(self, aid):
        r = self.x("select kind,subject,payload,status,note from approvals where id=?", (aid,))
        return dict(zip(("kind", "subject", "payload", "status", "note"), r[0])) if r else None

    # ---- control
    def killed(self):
        r = self.x("select value from control where key='kill'")
        return bool(r and r[0][0] == "1")

    def set_kill(self, on):
        self.x("insert into control values('kill',?) on conflict(key) do update set value=excluded.value", ("1" if on else "0",))

    # ---- checkpoints
    def checkpoint(self, run, step, state):
        self.x("insert into checkpoints values(?,?,?,?) on conflict(run) do update set step=excluded.step, state=excluded.state, at=excluded.at",
               (run, step, json.dumps(state), self.clock()))

    def resume(self, run):
        r = self.x("select step,state from checkpoints where run=?", (run,))
        return (r[0][0], json.loads(r[0][1])) if r else (0, None)

    # ---- traces
    def trace(self, **t):
        self.x("insert into traces(at,trigger,agent,context_sources,context_chars,model,cost_usd,action,tier,decision,reason) values(?,?,?,?,?,?,?,?,?,?,?)",
               (self.clock(), t.get("trigger"), t.get("agent"), json.dumps(t.get("sources", [])), t.get("chars", 0),
                t.get("model"), t.get("cost", 0.0), t.get("action"), t.get("tier"), t.get("decision"), t.get("reason", "")))
