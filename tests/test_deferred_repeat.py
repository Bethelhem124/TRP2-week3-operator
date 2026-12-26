"""Graded runs 2 and 4 (MW-12): an order lost in a 503 window is answered "deferred"; when Sim Hours re-sends the
event after the outage, the agent finishes it (once), with start_week "week-2" as owner_ops requires."""
import asyncio, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "evals")]
sys.argv = ["x"]
import live_evals as L                     # noqa: E402  (reads the trace schemas relative to ROOT)
os.chdir(tempfile.mkdtemp()); os.makedirs("state"); os.makedirs("logs")
import frontdoor as F                      # noqa: E402

async def main():
    w = L.FakeWorld(fail_orders=50); op = await L.agent(w)
    F.SESSIONS["r"] = op; F.CURRENT["run"] = "r"
    ev = {"event_id": "MW-12", "kind": "mail.received", "payload": {"lead_id": "p1", "from_person": "p1_cto",
          "body": "Owen is ready to submit our Product A pilot order for week-2 start at $4,000."}}
    a1 = await F.deliver(ev, {})
    w.fail_orders = 0
    a2 = await F.deliver(ev, {})
    a3 = await F.deliver(ev, {})
    orders = w.ok("crm_submit_delivery_order")
    ok = (a1["status"] == "deferred" and a2["status"] == "handled" and a3["status"] == "handled"
          and len(orders) == 1 and orders[0]["start_week"] == "week-2" and len(w.sends_to("p1_cto")) == 1)
    print("PASS" if ok else "FAIL", a1["status"], a2["status"], a3["status"], [o["start_week"] for o in orders])
    return ok

if __name__ == "__main__":
    sys.exit(0 if asyncio.run(main()) else 1)
