"""Local sandbox services: mail, calendar, delivery (Factory contract v1 shape). Duplicate events and a
temporary outage can be switched on to test exactly-once and recovery."""
import itertools
class Sandbox:
    def __init__(self):
        self.sent, self.calls, self.orders = [], [], {}
        self.fail_next = 0
        self._n = itertools.count(1)
    def mail_send(self, to, body, idem):
        if not to.endswith(".sandbox"):
            raise ValueError("outside sandbox")
        if self.fail_next:
            self.fail_next -= 1
            raise ConnectionError("mail service down")
        self.sent.append({"to": to, "body": body, "idem": idem})
    def calendar_book(self, person, idem):
        slot = f"slot-{len(self.calls)+1}"
        if not any(c["idem"] == idem for c in self.calls):
            self.calls.append({"person": person, "slot": slot, "idem": idem})
        return next(c["slot"] for c in self.calls if c["idem"] == idem)
    def submit_order(self, person, idem):
        if idem not in self.orders:
            self.orders[idem] = {"order_id": f"ord-{next(self._n)}", "person": person, "status": "accepted"}
        return self.orders[idem]
    def order_status(self, order_id):
        for o in self.orders.values():
            if o["order_id"] == order_id: return o["status"]
