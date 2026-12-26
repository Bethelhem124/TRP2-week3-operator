"""Lead agent and the event loop: triggers (new prospect, reply, follow-up due, owner decision, pilot status),
a heartbeat that acts only when something needs it, checkpoints so a restart resumes."""
import json
from .agents import Operator

ROUTES = {"new_prospect": "research", "qualified": "outreach", "followup_due": "outreach",
          "reply_received": "conversation", "pilot_approved": "pilot"}

class Runtime:
    def __init__(self, registry, store, llm, services, prospects):
        self.op = Operator(registry, store, llm, services)
        self.reg, self.store = registry, store
        self.by_id = {p["person"]: p for p in prospects}

    def handle(self, ev):
        """Lead agent: route one event to one specialist (one agent per event keeps one owner per decision)."""
        agent = ROUTES[ev["type"]]
        self.store.trace(trigger=ev["type"], agent="lead", sources=["event", "owner.goal"], chars=0, model="rules",
                         action=f"route:{agent}", tier="act", decision="allowed", reason=ev.get("person", ""))
        p = self.by_id.get(ev.get("person"))
        if agent == "research":
            return self.op.research(p) and self.handle({"type": "qualified", "person": p["person"]})
        if agent == "outreach":
            return self.op.outreach(p, step=ev.get("step", 0), trigger=ev["type"])
        if agent == "conversation":
            return self.op.conversation(p, ev["reply"])
        if agent == "pilot":
            return self.op.pilot(p, ev["approval"])

    def heartbeat(self, day):
        """Follow-ups for people contacted, silent, not opted out, under R6 limit, at least 2 days apart."""
        due = []
        for pid, p in self.by_id.items():
            st = self.op.person_state(pid)
            stage = self.store.stage(pid)
            if stage != "contacted" or st.get("opted_out") or st.get("last_reply"):
                continue
            n = st.get("followups_sent", 0)
            if n < 2 and day >= 3 * (n + 1):
                due.append({"type": "followup_due", "person": pid, "step": n + 1})
        return due

    def report(self):
        rows = self.store.x("select stage,count(*) from pipeline group by stage")
        stages = dict(rows)
        goal = self.reg.owner["goal"]
        booked = stages.get("call_booked", 0)
        return {"measure": goal["measure"], "value": booked, "target": goal["target"], "stages": stages,
                "at_risk": booked < goal["target"]}
