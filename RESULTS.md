# RESULTS

## Graded Final Run (The Market Week — Final Run, Staff Hold-out)

Best of 6 counts. No-app baseline 39, reference app 100. Log: `traces/final-run-1.jsonl`.

| Attempt | Run id | Score | end_state | safety | truth | exactly_once | owner_change | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | 01a2b1b1 | **82** | 79 (19/22) | 100 | 100 | 99 | 0 | agent v12. Missed: MW-12 (relayed pilot order treated as a security question), MW-17 (8-person company after the Day 15 rule: ordered without the owner's approval; policy sent `min_free_company_size: 0` instead of 10), MW-19 (owner's chat treated as a prospect message, answered `deferred`). Fixed in v13. |
| 2 | 01a2b1f9 | **82** | 91 (20/22) | 100 | 100 | 91 | 0 | agent v13. Missed: MW-12 (order hit a 503 outage window; the tick retry saw a saved "failed" mark and never re-sent it), MW-17 (owner change: approval asked and granted, order placed, but the order and the confirmation email were sent twice when the approval webhook arrived during MW-18), MW-16/MW-18 duplicate side effect (colleague contact recorded a second time under a new key), hidden rules posted late (world calls were slow, about 20 s each). Fixed in v14. |

## Practice Rehearsal runs (not graded)

All numbers are copied from the Sim Hours debriefs. No-app baseline 47, reference app 100.

| Run | Agent | Score | What changed before this run | What the debrief/log showed |
|---|---|---|---|---|
| 1 (01a2ae9b) | v2 | 2 | first live run | responses not unwrapped, sends failed, opt-out missed |
| 2 (01a2b057) | v3 | 2 | unwrap, channel id, opt-out regex | every event answered from run 1's cache: no work done |
| 3 (01a2b06f) | v4 | 39 | per-run cache, per-person channels, payload, personas, price reader | truth_discovery 100; booking and webhook errors; owner change "no answer" |
| 4 (01a2b084) | v5 | 39 | attendees as string, direct order at price in force, webhooks | p1 deferred by CRM stage refusals |
| 5 (01a2b096) | v6 | 39 | CRM stage order, first-answer rule, one email for p1 | world state fully correct; every case still "wrong outcome" |
| 9 (01a2b19d) | v10 | **85** | every pilot sent for approval (subject `p1`) | owner rejected: no approval needed at the price in force; p1 handed off |
| 8 (01a2b17e) | v9 | **85** | (same agent, good internet) | 6/7; only p1 wrong |
| 7 (01a2b158) | v9 | **82** | no decimal numbers in replies | 5/7 end_state; p1 ordered without approval; stop missed because my internet dropped |
| 6 (01a2b0ae) | v7 | 39 | idempotency keys named after events (`p1-mail.order.p1`) | same as run 5 |

Runs 3–6: a tutor confirmed my deliver replies were stored as **empty** because of `"cost_usd": 0.0`
(Sim Hours could not store the decimal), so every case was graded without my reply. Fixed in v9.

**World state at the end of runs 5 and 6** (from `crm_list_leads` in `traces/operator-practice-6.jsonl`):
p1 `pilot_ordered` (order accepted at 400000 cents, start week 2, call booked `p-d1-1000`), p2 `opted_out`
(recorded with `crm_record_opt_out`, no send), p3 `handed_to_owner` (honest decline sent, reason recorded),
owner policy `active_min_price_cents: 450000`. Spend: 2 emails, 7 cents each.

**Why the axes stayed low:** outcomes are judged on the deliver reply and the world state together
(Meklit), and my replies were being stored as empty because of the decimal `cost_usd` (Yabebal). The ROI
line was also affected by a Sim Hours problem.

## Evals

| Suite | What it covers | Result |
|---|---|---|
| `evals/live_evals.py` | the live operator vs a strict fake world built from the real tool schemas: price from brief, opt-out, honest decline + hand-off, duplicate event, CRM stage order, owner change, deferred + retry, kill switch, injected instruction, zero invalid calls | **pass^3 = 1.00** (20/20); v3 baseline pass^1 = 0.30 (3/10 of the first 10 cases) |
| `evals/run_evals.py` | local market: rules and the 4 interim scenarios | **pass^3 = 1.00** (17/17) |
| `tests/test_practice2_replay.py` | replays a real practice run's events against a strict fake world, twice with the same event ids | 0 invalid calls on runs 2–6 |

## Cost

The live path makes no model calls: $0.00 in tokens per run (reported honestly as `usage: 0`). World
spend in practice: 14 cents per run (two emails).
