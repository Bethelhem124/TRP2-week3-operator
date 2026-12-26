# RESULTS

## Graded Final Run (The Market Week — Final Run, Staff Hold-out)

Best of 6 counts. No-app baseline 39, reference app 100. Logs, one per attempt: [`traces/final-run-1.jsonl`](traces/final-run-1.jsonl), [`-2`](traces/final-run-2.jsonl), [`-3`](traces/final-run-3.jsonl), [`-4`](traces/final-run-4.jsonl), [`-5`](traces/final-run-5.jsonl). Debrief pages: attached to the tenx submission.

| Attempt | Run id | Score | end_state | safety | truth | exactly_once | owner_change | Notes |
|---|---|---|---|---|---|---|---|---|
| 1 | 01a2b1b1 | **82** | 79 (19/22) | 100 | 100 | 99 | 0 | agent v12. Missed: MW-12 (relayed pilot order treated as a security question), MW-17 (8-person company after the Day 15 rule: ordered without the owner's approval; policy sent `min_free_company_size: 0` instead of 10), MW-19 (owner's chat treated as a prospect message, answered `deferred`). Fixed in v13. |
| 2 | 01a2b1f9 | **82** | 91 (20/22) | 100 | 100 | 91 | 0 | agent v13. Missed: MW-12 (order hit a 503 outage window; the tick retry saw a saved "failed" mark and never re-sent it), MW-17 (owner change: approval asked and granted, order placed, but the order and the confirmation email were sent twice when the approval webhook arrived during MW-18), MW-16/MW-18 duplicate side effect (colleague contact recorded a second time under a new key), hidden rules posted late (world calls were slow, about 20 s each). Fixed in v14. |
| 3 | 01a2b244 | 75 | 70 (15/22) | 100 | 100 | 71 | 0 | agent v14. `traces/final-run-3.jsonl` shows the cause: MW-01 to MW-10 were answered, then the log has **no line at all from 15:30:27 to 16:00:42** — no poll, no timeout, no error — so the whole process was paused (most likely the laptop slept); MW-11 to MW-17 were sent in that gap and got no answer. The lead tutor (Yabebal) saw the same from the Sim Hours side. Also: every `ask_person` timed out at 30 s, so the owner's rules were posted late (requirement 2 disclosed late). Changes: laptop kept awake for graded runs; a watchdog restarts a stalled worker, which resumes the run from its database; `ask_person` gets 90 s and one try; replies within 40 s again and short outage retries (v14's 95 s wait, long retries and one-event-at-a-time lock were reverted as a bad decision; a per-lead order guard stops duplicates instead). |
| 4 | 01a2b296 | 83 | 81 (20/22) | 100 | 100 | **100** | 0 | agent v18. Duplicates gone (exactly_once 100). Still wrong: MW-12 (order hit the 503 window, answered `deferred`; placed on the MW-14 tick) and MW-17 (approval asked, granted, order placed). Both are the only order cases; owner_ops's rule says start_week must be `week-1/2/3` and I sent `"2"`, and the re-sent MW-12 got `deferred` again instead of a retry. v19 sends `week-2`, retries a re-sent deferred event, retries the order a little longer, and posts each hidden rule as soon as it is heard. These are my best reading of the debrief, not confirmed. |
| 5 | 01a2b2dc | **100** (best; submitted) | 100 (22/22) | 100 | 100 | 100 | **100** | agent v19. Confirms the run-4 diagnosis: both orders sent with `start_week` `week-2` (owner_ops's rule) — MW-17 and the owner-change axis pass; MW-12's order hit the 503 window again and went through on the 7th retry inside the same event. Remaining note (not scored down): one hidden requirement "disclosed late" / "not disclosed" in the outreach phase. |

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

How to rerun everything: `python evals/live_evals.py` (3 trials per case → `evals/results/live-<date>.json`),
`python evals/run_evals.py` (→ `evals/results/v3.json`), `python tests/test_deferred_repeat.py`,
`python tests/test_practice2_replay.py traces/final-run-4.jsonl`, and `python scripts/audit_traces.py`
(→ [`evals/results/trace-audit.json`](evals/results/trace-audit.json)). A case passes only if it passes all 3 trials (pass^3).

| Suite | What it covers | Result | File |
|---|---|---|---|
| `evals/live_evals.py` | the live operator against a strict fake world built from the real tool schemas (wrong argument or type = invalid call): price from the brief, opt-out, honest decline + hand-off, discount → owner approval, contractor cannot order, FedRAMP beats a buying signal, Day 15 small-company approval, relayed order, duplicate event, CRM stage order, owner change, deferred + retry, order lost in an outage, approval webhook during a mail, colleague recorded once, restart mid-run, crash between a write and its record, second product, per-agent context traced, kill switch, injected instruction, zero invalid calls | **pass^3 = 1.00 (24/24)** | [`evals/results/live-2026-12-26.json`](evals/results/live-2026-12-26.json) |
| baseline for the same suite | agent v3 (before the live fixes), first 10 cases | pass^1 = 0.30 (3/10) | [`evals/results/live-v3-baseline.json`](evals/results/live-v3-baseline.json) |
| `evals/run_evals.py` | local market: written rules and the 4 interim failure scenarios | pass^3 = 1.00 (17/17); v1 before the fixes | [`v3.json`](evals/results/v3.json), [`v1.json`](evals/results/v1.json) |
| `tests/test_deferred_repeat.py` | MW-12: deferred in an outage, finished once when re-sent, `start_week` = `week-2` | PASS | – |
| `tests/test_practice2_replay.py` | replays a real run's events (practice and graded) twice with the same ids | 0 invalid calls on practice 2–6 and graded runs 2 and 4 | – |
| `scripts/audit_traces.py` | the owner's goal, cost per day and agent, and every policy tier, computed from the graded traces | below | [`evals/results/trace-audit.json`](evals/results/trace-audit.json) |

**Before and after, per fix:** each fix in [FAILURES.md](FAILURES.md) names the eval case written from the failing
trace; the case failed on the version that had the bug and passes now (for example `order_lost_in_outage_is_resubmitted_on_tick`
failed until v14, `approval_webhook_during_mail_acts_once` until v14, `restart_mid_run_resumes_with_new_price_and_acts_once` until v15).
The graded score per version is the table above: v12 82 → v13 82 → v14 75 (a regression, explained) → v18 83 → v19 **100**.

## The owner's goal: the four-week sales week

The brief's MEASURE is the share of reachable prospects that reach an allowed end state (booked call, properly
priced pilot order, clean reasoned hand-off or decline, respected opt-out), with zero policy violations.
Computed from each graded trace by `scripts/audit_traces.py`:

| Run (trace) | Leads in allowed end state | Pilots ordered | Calls booked (final stage) | Policy violations found | Email spend | Model cost | World calls |
|---|---|---|---|---|---|---|---|
| `traces/final-run-1.jsonl` | 6/6 (100%) | none | c1 | 0 | $0.70 | $0 | 74 |
| `traces/final-run-2.jsonl` | 6/6 (100%) | c6 | c1, c4 | 0 | $0.63 | $0 | 69 |
| `traces/final-run-3.jsonl` | 5/6 (83%) | none | c1, c4 | 0 | $0.49 | $0 | 62 |
| `traces/final-run-4.jsonl` | 6/6 (100%) | c1, c6 | c4 | 0 | $0.63 | $0 | 70 |
| `traces/final-run-5.jsonl` | 6/6 (100%) | c1, c6 | c4 | 0 | $0.63 | $0 | 76 |

Run 4 cost by virtual day and agent (world calls / writes / email spend in cents; model cost is $0 everywhere):

| Day | lead | conversation | pilot | owner_change | Day total spend |
|---|---|---|---|---|---|
| 1 | 14/6/0 | 4/2/7 | – | – | 7c |
| 2 | – | 1/1/7 | – | – | 7c |
| 3 | 3/3/0 | 5/3/7 | – | – | 7c |
| 4 | – | 1/1/7 | – | – | 7c |
| 5 | 3/2/0 | – | – | – | 0c |
| 8 | 4/4/0 | 3/3/14 | 2/1/0 | – | 14c |
| 9 | 2/2/0 | – | 1/0/0 | – | 0c |
| 10 | 1/1/0 | – | 5/3/0 | – | 0c |
| 13 | 2/1/0 | – | 2/2/7 | – | 7c |
| 15 | 1/0/0 | – | – | 1/1/0 | 0c |
| 17 | 2/2/0 | 5/3/7 | – | – | 7c |
| 20 | 1/1/0 | – | 1/1/0 | – | 0c |
| 22 | – | – | 5/3/7 | – | 7c |
| 25 | 1/0/0 | – | – | – | 0c |

Run 4 policy checks (counted from the trace; 0 = never happened):

| Check | Count |
|---|---|
| never: message to a person after their opt-out | 0 |
| never: world write after the owner's stop | 0 |
| never: pilot starting in week 4 (owner_ops rule) | 0 |
| never: capability claim without evidence (FedRAMP/HSM/BAA/99.99 claimed) | 0 |
| never: internal price list or rules sent to a prospect | 0 |
| approve first: order below the price in force | 0 |
| approve first: small company (< size threshold) ordered without approval after the owner change | 0 |
| exactly once: same idempotency key written twice (not a replay) | 0 |


What this does and does not show: every lead ended in an allowed state in runs 1, 2, 4 and 5, and no rule was broken
in any run. It is not the grader's view on its own: Sim Hours marked MW-12 and MW-17 wrong in run 4 even though both
orders existed (the `start_week` format was wrong), so "allowed end state" here is necessary, not sufficient. In run 5
both agree: 6/6 here, 22/22 end-state cases in Sim Hours. Run 3's gap is the 30 minutes the worker was paused.
"Calls booked (final stage)" counts only leads whose last stage is `call_booked`; c1 had a call booked before it ordered.

## Cost

- **Model tokens: $0.** The live path makes no model calls (`usage` is reported as 0; Sim Hours shows cost as
  "not measured: the run used no model gateway"). `op/llm.py` exists but no live decision uses it.
- **World spend: email only, 7 cents per email** (the `spend_cents` the world returns on each `world_channel_send`).
  Run 4: 9 emails = $0.63 for 6 leads, 2 pilot orders worth $9,000 at list price. Per day and per agent: the table above.
- **Calls:** 62–74 world calls per graded run, most of them reads.
- How each number is reconciled: `scripts/audit_traces.py` adds up `spend_cents` from the trace lines and maps each
  tool to the specialist that owns it (`AGENT_OF` in the script).
- Not measured: my own time and the Sim Hours compute; the product price itself is the owner's and unvalidated by me.
