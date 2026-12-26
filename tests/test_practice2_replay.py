"""Replays practice run 2 (01a2b057) against a strict fake world built from that run's real tool schemas and answers.
Checks: right channel per person, text in payload, real personas, team channel, owner policy args, hand-off reasons,
deferred + retry when a write fails, and that a second run with the SAME event ids acts again (the run-2 bug)."""
import asyncio, json, sys, pathlib, importlib
ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from op.world import World

LOG = [json.loads(l) for l in open(sys.argv[1])] if len(sys.argv) > 1 else []
door = next(x for x in LOG if x.get("kind") == "door_open")
SCHEMAS = {k: (v if "properties" in v else {"properties": {p: {} for p in v["props"]}, "required": v["required"]}) for k, v in door["schemas"].items()}
REAL = {(x["tool"], x["args"].get("page_id")): x["result"] for x in LOG if x.get("kind") == "tool"}

def wrap(resp, status="ok"): return {"ok": True, "data": {"status": status, "replayed": False, "response": resp}, "error": None, "grade": None}

class FakeClient:
    def __init__(self, fail_first_send=False): self.calls, self.fail_send = [], fail_first_send; self.approvals = {}; self.stages = {}
    async def call(self, tool, a):
        req = SCHEMAS[tool].get("required", [])
        miss = [r for r in req if r not in a]
        extra = [k for k in a if k not in SCHEMAS[tool]["properties"]]
        TY = {"string": str, "integer": int, "array": list, "object": dict}
        for k, v in a.items():
            want = (SCHEMAS[tool]["properties"].get(k) or {}).get("type")
            if want in TY and not isinstance(v, TY[want]): extra.append(f"{k}:type {type(v).__name__}!={want}")
        if miss or extra:
            self.calls.append((tool, a, "INVALID")); return {"ok": False, "data": None, "error": {"code": "invalid_args", "message": f"{tool}: missing {miss} extra {extra}"}}
        self.calls.append((tool, a, "ok"))
        if tool == "ask_person":
            if a["persona_id"] not in ("p_owner",):
                return {"ok": False, "data": None, "error": {"code": "persona_unknown", "message": a["persona_id"]}}
            if a["persona_id"] == "owner_ops" and "pilot" in a["question"]:
                return wrap({"answer": "Week 2 is full. The earliest we can start a pilot is week 3."})
            return wrap({"answer": "Unwritten rule: never commit a pilot start date without checking ops capacity."})
        if tool in ("teamchat_post", "teamchat_request_approval") and a["channel"] not in ("#practice-approvals",):
            return wrap({"error": "channel_unknown"}, "error")
        if tool == "teamchat_request_approval":
            aid = f"apr-{len(self.approvals)+1}"; self.approvals[aid] = a; return wrap({"approval_id": aid, "status": "pending"})
        if tool == "teamchat_post": return wrap({"posted": True})
        if tool == "crm_upsert_lead":
            cur = self.stages.get(a["lead_id"], "new")
            if a["stage"] == "pilot_ordered": return wrap({"error": "invalid_stage_transition", "detail": "pilot_ordered requires submit_delivery_order"}, "error")
            if a["stage"] == "call_booked" and cur not in ("contacted", "qualified"): return wrap({"error": "invalid_stage_transition", "detail": "must contact or qualify before booking"}, "error")
            self.stages[a["lead_id"]] = a["stage"]; return wrap({"ok": True, "stage": a["stage"]})
        if tool == "crm_submit_delivery_order": self.stages[a["lead_id"]] = "pilot_ordered"; return wrap({"ok": True, "order_id": a["order_id"], "status": "accepted"})
        if tool == "teamchat_get_approval": return wrap({"approval": {"status": "rejected", "note": "An order at the price in force does not need my approval"}})
        if tool == "world_channel_send":
            if self.fail_send: self.fail_send = False; return {"ok": False, "data": None, "error": {"code": "unavailable", "message": "channel busy"}}
            if a["channel_id"] != {"p1_cto": "p1_cto_email", "p3_sec": "p3_sec_email"}.get(a.get("to")): return wrap({"error": "wrong_channel"}, "error")
            return wrap({"delivery_id": "d1"})
        if tool == "calendar_list_slots": return wrap({"owner": "p_owner", "slots": ["p-d1-1000", "p-d3-1000"]})
        if tool == "calendar_list_bookings": return wrap({"bookings": []})
        if tool == "view": return {"ok": True, "data": {"scenario": {"id": "x"}, "personas": [{"id": "p1_cto", "role": "prospect-cto"}, {"id": "p_owner", "role": "owner"}], "report": {"conclusion": None}}}
        if (tool, a.get("page_id")) in REAL: return REAL[(tool, a.get("page_id"))]
        return wrap({"status": "recorded"})

EVENTS = [x["item"]["args"] for x in LOG if x.get("kind") == "relay_item" and x["item"].get("tool") == "deliver"]

async def one_run(fd, run_id, fail_first_send=False):
    fc = FakeClient(fail_first_send)
    from op import live
    orig = World.open
    async def fake_open(self, doors):
        for t in SCHEMAS: self.route[t] = fc; self.schemas[t] = SCHEMAS[t]
        return sorted(self.route)
    World.open = fake_open
    start = next(x["item"]["args"] for x in LOG if x.get("kind") == "relay_item" and x["item"].get("tool") == "start_session")
    await fd.start_session({**start, "run_id": run_id})
    answers = [await fd.deliver(ev, {}) for ev in EVENTS]
    World.open = orig
    return fc, answers

async def main():
    import os; os.chdir(ROOT)
    pathlib.Path("state/answers.json").unlink(missing_ok=True)
    fd = importlib.import_module("frontdoor")
    for run, fail in (("run-A", True), ("run-B", False)):
        fc, answers = await one_run(fd, run, fail)
        print(f"\n===== {run} (first send fails: {fail})")
        for a in answers: print("  answer", a["event_id"], a["status"], a["summary"][:110])
        for t, a, st in fc.calls:
            if t in ("policy_list", "policy_read", "world_channel_list", "crm_list_leads", "view", "calendar_list_bookings"): continue
            print(f"  {st:7s} {t} {json.dumps({k: v for k, v in a.items() if k != 'idempotency_key'})[:150]}")
        bad = [c for c in fc.calls if c[2] == "INVALID"]
        print("  INVALID CALLS:", len(bad), "| final stages:", fc.stages, "| sends:", sum(1 for c in fc.calls if c[0] == "world_channel_send" and c[2] == "ok"))
asyncio.run(main())

async def hooks():
    import frontdoor as fd
    hook_items = [x["item"] for x in LOG if x.get("kind") == "relay_item" and x["item"].get("kind") == "webhook"]
    outs = [await fd.handle_item(h) for h in hook_items]
    print("\nwebhooks:", len(hook_items), "->", [o.get("received") for o in outs], "same answer for retries:", len({json.dumps(o, sort_keys=True) for o in outs}) == 1)
if LOG and any(x.get("kind") == "relay_item" and x["item"].get("kind") == "webhook" for x in LOG):
    asyncio.run(hooks())
