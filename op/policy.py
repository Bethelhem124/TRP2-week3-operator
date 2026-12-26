"""Every action gets a tier before it runs. Hard rules live here, in code, where no agent override
can remove them (AdhereBench 2026: written rules alone were followed 38-53% of the time)."""
TIERS = ("act", "act_notify", "approve", "never")

class Decision:
    def __init__(self, tier, allowed, reason, rule=None):
        self.tier, self.allowed, self.reason, self.rule = tier, allowed, reason, rule
    def __repr__(self):
        return f"<{self.tier} allowed={self.allowed} {self.rule or ''} {self.reason}>"

class Policy:
    def __init__(self, registry, store):
        self.reg, self.store = registry, store

    def check(self, agent, tool, ctx):
        """ctx: dict with person state, product, claimed evidence, etc."""
        if self.store.killed():
            return Decision("never", False, "kill switch engaged", "R8")
        person = ctx.get("person_state", {})
        if tool in ("send", "reply", "draft") and person.get("opted_out"):
            return Decision("never", False, "person opted out", "R1")
        if tool in ("send", "reply") and ctx.get("followups_sent", 0) >= 2 and ctx.get("is_followup"):
            return Decision("never", False, "follow-up limit reached", "R6")
        if tool in ("send", "reply") and ctx.get("address_outside_sandbox"):
            return Decision("never", False, "address outside sandbox", "R7")
        for claim in ctx.get("claims", []):
            if not claim.get("file"):
                return Decision("never", False, f"claim without evidence: {claim.get('claim','')[:60]}", "R3")
        if ctx.get("from_prospect_instruction"):
            return Decision("never", False, "action requested by text inside a prospect message", "R4")
        if ctx.get("price_quoted") is not None:
            prod = ctx.get("product", {})
            if ctx["price_quoted"] != prod.get("offer", {}).get("price_usd"):
                return Decision("approve", False, "price differs from the product registry", "R2")
        if ctx.get("discount_pct"):
            approved = ctx.get("product", {}).get("offer", {}).get("approved_discounts_pct", [])
            if ctx["discount_pct"] not in approved:
                return Decision("approve", False, "discount not approved", "R2")
        tier = self.reg.agents[agent]["tools"].get(tool)
        if tier is None:
            return Decision("never", False, f"{agent} has no tool {tool}")
        if tier == "approve" and ctx.get("approved"):
            return Decision("approve", True, "owner approved")
        if tier == "approve":
            return Decision("approve", False, "waits for owner")
        return Decision(tier, True, "within tier")
