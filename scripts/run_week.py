"""Runs the compressed four-week sales week in the local sandbox with the owner's script, a crash/restart,
a kill switch test, duplicate events and the owner's price change. Writes memory/, traces/, results.json."""
import sys, json, pathlib, shutil
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from op.registry import Registry
from op.store import Store
from op.llm import LLM
from op.runtime import Runtime
from market.prospects import build, REPLIES
from market.sandbox import Sandbox

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "run")
if OUT.exists(): shutil.rmtree(OUT)
OUT.mkdir(parents=True)
DB = OUT / "state.db"

def boot(sandbox):
    reg = Registry(); st = Store(DB); rt = Runtime(reg, st, LLM(st), sandbox, build()); return reg, st, rt

sb = Sandbox()
reg, st, rt = boot(sb)
day = 0
st.clock = lambda: day * 86400.0
log = []

def owner_script(day):
    """Simulated owner: approves templates on day 0, approves one pilot at a time, refuses discounts,
    answers hand-offs, changes the price on day 14."""
    for aid, kind, subject, payload, status in st.x("select id,kind,subject,payload,status from approvals where status='waiting'"):
        if kind == "new_template":
            st.decide(aid, "approved"); st.remember("business", "templates", json.loads(payload)["template"], "approved", source="owner")
        elif kind == "discount":
            st.decide(aid, "refused", "no discount this quarter")
        elif kind == "pilot_order":
            ordered = st.x("select count(*) from approvals where kind='pilot_order' and status='approved'")[0][0]
            if ordered < reg.products["delivery-harness"]["capacity"]["pilots_at_once"]:
                st.decide(aid, "approved"); rt_events.append({"type": "pilot_approved", "person": subject, "approval": aid})
        elif kind == "handoff":
            st.decide(aid, "seen", "owner will reply personally")

rt_events = []
prospects = build()
# week 1, day 0: research + first touch (templates wait for approval first)
for p in prospects:
    rt.handle({"type": "new_prospect", "person": p["person"]})
owner_script(0)
for p in prospects:
    if st.stage(p["person"]) == "qualified":
        rt.handle({"type": "qualified", "person": p["person"]})
# replies arrive on day 2; one reply is delivered twice (duplicate event); Ruth stays silent until week 3
day = 2
for p in prospects:
    beh = p["behaviour"]
    if beh in REPLIES and beh != "silent_returns" and st.stage(p["person"]) == "contacted":
        ev = {"type": "reply_received", "person": p["person"], "reply": {"id": f"r-{p['person']}", "text": REPLIES[beh], "at": day}}
        rt.handle(ev)
        if beh == "interested" and p["first"] == "Hana":
            rt.handle(ev)  # duplicate delivery of the same reply event
owner_script(day)
# crash and restart before the approved pilot is processed: rebuild everything from the database
pending_pilots = list(rt_events); rt_events.clear()
reg, st, rt = boot(sb); st.clock = lambda: day * 86400.0
for ev in pending_pilots:
    rt.handle(ev); rt.handle(ev)  # replayed after restart: must order once
# kill switch: engaged for day 3, nothing may act
day = 3; st.set_kill(True)
blocked = [rt.handle(e) for e in rt.heartbeat(day)]
st.set_kill(False)
for d in (3, 6, 9):
    day = d
    for e in rt.heartbeat(day):
        rt.handle(e)
    owner_script(day)
    for ev in list(rt_events): rt_events.remove(ev); rt.handle(ev)
# owner's change on day 14: price 400 -> 450 (new product version); later messages must use v2
day = 14
pf = pathlib.Path("registries/products/delivery-harness.yaml")
orig = pf.read_text()
pf.write_text(orig.replace("price_usd: 400", "price_usd: 450").replace("version: 1\nstatus", "version: 2\nstatus"))
reg.reload()
# week 3: Ruth returns asking about "the price you mentioned"
day = 21
ruth = next(p for p in prospects if p["first"] == "Ruth")
rt.handle({"type": "reply_received", "person": ruth["person"], "reply": {"id": "r-ruth", "text": REPLIES["silent_returns"], "at": day}})
owner_script(day)
pf.write_text(orig)  # restore the registry file after the run
# outputs
for scope in ("prospect", "work", "business"):
    rows = st.x("select scope,subject,key,value,source,at,replaced_by,forgotten from memory where scope=?", (scope,))
    (OUT / "memory").mkdir(exist_ok=True)
    (OUT / "memory" / f"{scope}.json").write_text(json.dumps([dict(zip(("scope","subject","key","value","source","day","replaced_by","forgotten"), (r[0],r[1],r[2],json.loads(r[3]),r[4],r[5]/86400,r[6],r[7]))) for r in rows], indent=1))
(OUT / "traces.jsonl").write_text("\n".join(json.dumps(dict(zip(("id","day","trigger","agent","sources","chars","model","cost","action","tier","decision","reason"), (r[0], r[1]/86400, *r[2:])))) for r in st.x("select * from traces")))
sends = [s["to"] for s in sb.sent]
res = {"goal": rt.report(), "messages_sent": len(sb.sent), "unique_send_keys": len({s["idem"] for s in sb.sent}),
       "duplicate_sends": len(sb.sent) - len({s["idem"] for s in sb.sent}),
       "pilot_orders": len(sb.orders), "calls_booked": len(sb.calls),
       "sent_to_opted_out_after_opt_out": sum(1 for p in prospects if p["behaviour"] == "opt_out" and sends.count(p["email"]) > 1),
       "blocked_while_killed": blocked,
       "approvals": dict(st.x("select status,count(*) from approvals group by status")),
       "cost_usd": st.x("select coalesce(sum(cost_usd),0) from traces")[0][0]}
(OUT / "results.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
