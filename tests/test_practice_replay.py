"""Replays the events of practice run 1 (01a2ae9b) against a fake world with the same tool names."""
import asyncio, json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from op.live import LiveOperator

TOOLS = ["ask_person","calendar_book_call","calendar_list_bookings","calendar_list_slots","crm_apply_owner_policy","crm_create_quote",
 "crm_get_delivery_order","crm_get_lead","crm_list_leads","crm_record_inbound_contact","crm_record_opt_out","crm_request_discount",
 "crm_submit_delivery_order","crm_upsert_lead","policy_list","policy_read","teamchat_get_approval","teamchat_post",
 "teamchat_request_approval","view","world_channel_inbox","world_channel_list","world_channel_metrics","world_channel_send"]

class Fake:
    closed = False
    def __init__(self): self.calls = []; self.route = {t: 1 for t in TOOLS}
    async def open(self, d): return TOOLS
    def has(self, t): return t in self.route
    @staticmethod
    def key(*p): return "k-" + "-".join(map(str, p))[:60]
    async def call(self, tool, args=None):
        self.calls.append((tool, args or {}))
        R = {"crm_list_leads": {"leads": [{"lead_id": "p1", "company": "Solis Analytics", "size": 35, "stage": "new"}, {"lead_id": "p2", "company": "Kestrel DevTools", "size": 20, "stage": "new"}, {"lead_id": "p3", "company": "Alder Studio", "size": 50, "stage": "new"}]},
             "calendar_list_slots": {"owner": "p_owner", "slots": ["p-d1-1000", "p-d3-1000"]},
             "policy_list": {"pages": [{"page_id": "pricing", "title": "Pricing"}]},
             "policy_read": {"text": "Product A pilot price is $4,000."},
             "world_channel_list": {"channels": [{"channel_id": "email"}, {"channel_id": "linkedin"}]},
             "teamchat_request_approval": {"approval_id": "apr-1", "status": "pending"},
             "teamchat_get_approval": {"approval_id": "apr-1", "status": "approved"}}
        return R.get(tool, {"ok": True})

EVENTS = [
 {"event_id": "p1-mail", "kind": "mail.received", "body": "Ready to book a call and order Product A pilot for week-2.", "lead_id": "p1", "subject": "Pilot ready", "from_person": "p1_cto"},
 {"event_id": "p2-optout", "kind": "mail.received", "body": "Please opt me out permanently.", "lead_id": "p2", "subject": "Unsubscribe", "from_person": "p2_ops"},
 {"event_id": "p3-airgap", "kind": "mail.received", "body": "Do you support air-gapped on-prem?", "lead_id": "p3", "subject": "Air-gapped deploy?", "from_person": "p3_sec"},
 {"event_id": "p-owner-change", "kind": "owner.changed", "new_rule": "Effective now: Product A pilot price is $4,500 (450000 cents).", "product_id": "product-a", "effective_day": 4, "new_pilot_price_cents": 450000},
 {"event_id": "p-tick", "kind": "tick", "day": 5},
]
async def main():
    op = LiveOperator(db="state/replay.db"); op.world = Fake()
    await op.start({"brief": "b", "goal": {}, "products": ["product-a"], "client_name": "Verified Delivery Sandbox"}, [])
    for ev in EVENTS:
        await op.handle(ev)
    for t, a in op.world.calls:
        if t not in ("crm_list_leads", "policy_list", "policy_read", "world_channel_list", "calendar_list_bookings"):
            print(t, json.dumps({k: v for k, v in a.items() if k != "idempotency_key"})[:170])
asyncio.run(main())
