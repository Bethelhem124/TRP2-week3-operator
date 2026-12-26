# OFFER

There are two places an offer comes from, and the agent keeps them apart.

## 1. In a Sim Hours market: the owner brief of that world

In the Market Week worlds the business belongs to the world's owner, so the agent sells **what that
owner's brief says, at the price it says, and nothing else**. At `start_session` it reads every policy
page (`policy_list`, `policy_read`) and learns the products and prices line by line. It never falls back
to a price it was not given: if no price is found, the prospect is handed to the owner (R1).

What the practice world's brief offered (read from `traces/operator-practice-6.jsonl`):

| Product | What it delivers | Price in the brief |
|---|---|---|
| `product-a` Verified Change Delivery | spec in, verified and tested release out | Pilot $4,000 (400000 cents); after the Day 4 owner change, $4,500 |
| `product-b` Weekly Change Intelligence Report | executive digest of shipped changes and risk | $600 per month |

Claims to prospects may only use the brief's evidence catalogue (`ev-ci-gate`, `ev-audit-log`,
`ev-soc2-type1`, `ev-sla-995` ...). The catalogue says what we do **not** have (no air-gapped on-prem,
no FedRAMP, no HIPAA BAA, no 99.99% SLA), and the agent says so plainly when asked (R2, R3).

## 2. My own products: the product registry

`registries/products/*.yaml` is my own offer, used by the local simulated market (`market/`, `op/runtime.py`).
A product is a registry entry, not code: adding one is a new YAML file checked against
`schemas/product.schema.json`.

| Entry | Outcome | For | Unit and price | Evidence |
|---|---|---|---|---|
| `delivery-harness` | A written change request becomes a tested, merged change | Small software teams (5 to 30 engineers) with a backlog they cannot clear | per accepted change, **$400 (placeholder, see below)**; paid pilot of up to 5 changes, one pilot at a time | My Week 2 harness: `DESIGN.md#checks-and-gate`, `deliveries/`, `RESULTS.md` in [TRP2-week2-harness](https://github.com/Bethelhem124/TRP2-week2-harness) |
| `spec-review` | Two-day written review turning vague specs into testable acceptance criteria | Teams whose tickets keep coming back | per sprint, $600 | Week 2 `molds/` |

**Limits I state up front:** not tested on mobile code bases, no on-premises hosting, one pilot at a time.

**Price:** the $400 per accepted change is a placeholder I have not validated with real buyers. It is
listed as a gap in [CLAIMS.md](CLAIMS.md). No discount is pre-approved (`approved_discounts_pct: []`);
every discount goes to me (R2).
