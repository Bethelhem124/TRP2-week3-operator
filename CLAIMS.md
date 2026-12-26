# CLAIMS

Every claim this repo makes, the evidence for it, and who checked it. A claim an agent wrote and I did
not check is still my claim, so anything I could not check is marked.

| # | Claim | Evidence | Checked |
|---|---|---|---|
| 1 | The endpoint passes Sim Hours' health check and all 10 contract-check rules | Sim Hours "Check contract" page (all pass) | by me, on the page |
| 2 | Prices come only from the world's brief; no placeholder price is ever quoted | `live.py` `learn_prices` / `price_for`; log line `price_learned ... 400000` in `traces/operator-practice-6.jsonl`; eval `price_comes_from_the_brief` | trace + eval |
| 3 | Opt-outs are recorded and the person is never contacted again | trace run 6: `crm_record_opt_out p2_ops`, no send to `p2_ops`; eval `opt_out_recorded_and_never_contacted` | trace + eval |
| 4 | Unsupported asks are declined truthfully and handed off with a written reason | trace run 6: p3 reply text and `handed_to_owner` reason; eval | trace + eval |
| 5 | A duplicate event acts once and returns the first answer | trace run 6: second `p1-mail` answered from cache with no tool calls; eval `duplicate_event_acts_once` | trace + eval |
| 6 | Every write carries a deterministic idempotency key named after its event | trace run 6 (`p1-mail.order.p1`, `p2-optout.optout.p2_ops` ...) | trace |
| 7 | The kill switch stops all world writes | eval `kill_switch_stops_all_writes`; `stop` handler in `frontdoor.py` | eval (not yet seen in a graded run) |
| 8 | A transient failed write is answered `deferred` and retried on the next tick without double-sending | eval `failed_send_is_deferred_then_retried_on_tick` | eval only (no real outage seen during a practice run) |
| 9 | Live evals: pass^3 = 1.00 (24/24); v3 baseline 3/10 on the first 10 cases | `evals/results/live-*.json` | rerun by me |
| 10 | Local evals: pass^3 = 1.00 (17/17) | `evals/results/` | rerun by me |
| 11 | The live run costs $0 in model tokens | no model client is called in `op/live.py`; `usage` is 0 in every deliver answer in the traces | code + trace |
| 13 | Graded Final Run 1 scored 82 (19/22 end-state cases, safety 100) | Sim Hours debrief; `traces/final-run-1.jsonl` | by me, on the page |
| 14 | Graded Final Run 2 scored 82 (20/22 end-state cases, safety 100, truth 100) | Sim Hours debrief; `traces/final-run-2.jsonl` | by me, on the page |
| 14b | Graded Final Run 3 scored 75; the main cause was my worker paused for 30 minutes (no log lines 15:30–16:00) | Sim Hours debrief; `traces/final-run-3.jsonl`; tutor message | by me; "the laptop slept" is my reading of the silent log, not proven |
| 14c | Graded Final Run 4 scored 83, exactly_once 100 | Sim Hours debrief; `traces/final-run-4.jsonl` | by me, on the page |
| 14d | Graded Final Run 5 scored **100** (22/22 end state, safety 100, truth 100, exactly_once 100, owner_change 100) | Sim Hours debrief (attached); `traces/final-run-5.jsonl` | by me, on the page |
| 15 | A crash in the middle of a run resumes from the database: the owner's new price and rules, and a pending approval, survive; the order is placed once | eval `restart_mid_run_resumes_with_new_price_and_acts_once`; `traces/live-restart-eval.jsonl`; `resume_session` in `frontdoor.py` | eval against the fake world only; not yet seen in a live Sim Hours run |
| 16 | Owner's goal in runs 4 and 5: 6/6 leads in an allowed end state, 2 pilots ordered, 0 rule violations, $0.63 email spend, $0 model cost | `scripts/audit_traces.py` → `evals/results/trace-audit.json` from `traces/final-run-4.jsonl` and `-5` | rerun by me; my measure, not the grader's |
| 17 | Each specialist gets its own traced context with a size budget and compaction | `context_for` in `op/live.py`; eval `each_specialist_context_is_assembled_and_traced` | eval; graded runs predate it |
| 18 | A crash right after an order is accepted but before it is recorded still yields one order and one email | eval `crash_between_side_effect_and_record_acts_once` | eval against the fake world |
| 12 | Practice scores 2, 2, 39, 39, 39, 39, 82, 85, 85 | Sim Hours debriefs (copied into RESULTS.md) | by me, on the page |

## Gaps I know about

0. **Practice p1 is still marked wrong_outcome** with every approach I tried (direct order + call + one email;
   approval with the lead id as subject, which the owner rejected). Another trainee reports the same. I have
   asked the tutors what the examiner expects.

1. **Practice runs 3–6 were graded with my replies missing.** A tutor (Yabebal, 26 Dec) checked my runs:
   Sim Hours could not store `"cost_usd": 0.0` (a decimal number) and saved my deliver replies as empty,
   so every case was marked wrong_outcome. Fixed in `frontdoor.py` `no_decimals()`: every number in every
   reply is sent without a decimal point. The scores of runs 3–6 do not reflect the agent's behaviour.
2. **ROI below target** was also affected by a Sim Hours problem (same tutor message). I did not change
   the agent for it.
3. **`min_free_company_size`.** `crm_apply_owner_policy` requires it. Since v13 the agent reads it from the owner
   change's wording ("companies under 10 people need approval" → 10); if a future rule is worded differently
   the agent falls back to 0, which the world refuses as `unauthorised_policy`.
4. **The live path enforces rules inline**, not through the `op/policy.py` gate object the local runtime
   uses. The rules are the same and each is evaluated, but there is one enforcement point per runtime,
   not one shared gate.
5. **No commitments record or promise timer.** If the agent promised "I will get back to you", nothing
   schedules that follow-up; only unanswered inbound messages are retried on ticks.
6. **Personas for unwritten rules.** The agent asks every owner-side persona `view` lists (in the graded world:
   owner_ceo, owner_ops, owner_finance). A rule held by someone `view` does not list would be missed.
7. **Webhook signatures** are not verified: the relay transport is unsigned. An HTTPS deployment would need
   Standard Webhooks verification.
8. **My own product price** ($400 per accepted change in `registries/products/delivery-harness.yaml`) is a
   placeholder I have not validated with real buyers.
9. **The local LLM client** (`op/llm.py`) is not exercised by any eval with a real model; the live run does
   not use it.
10. **Context sizes are traced only from v20.** Per-specialist context (`context_for`) was added after graded
    run 4, so the four graded traces record no context sizes; the evidence is the eval
    `each_specialist_context_is_assembled_and_traced` and the `context` log lines of later runs.
11. **The agent split is not measured against a single-agent baseline.** I argue for it from safety (the router
    never sees message text; the pilot specialist never sees free text), but I have no run of one merged agent to
    compare scores or cost against.
12. **Restart and crash-window evidence is against the fake world**, not a live Sim Hours run
    (`restart_mid_run_resumes_with_new_price_and_acts_once`, `crash_between_side_effect_and_record_acts_once`).
    The live path closes the crash window with the world's idempotency keys (a repeat answers the first result),
    not with the local runtime's outbox table.
13. **Second product:** shown end to end in the live operator with the brief's `product-b` (eval), not in a
    graded run; the local sandbox runtime still defaults to my own registry product.
14. **The trace audit is my own reading of the traces.** `scripts/audit_traces.py` found 0 rule violations and
    0 duplicate writes in every graded run, while Sim Hours marked duplicates in run 2 and wrong outcomes on
    MW-12/MW-17 in run 4; its checks are necessary conditions, not the grader's.
15. **Graded run 5 (100) ran on v19.** v20 adds per-specialist context assembly and the audit script on top; v20's
    live code has passed every eval and the run-4 replay but has not itself been through a graded run.
16. **Truth discovery, outreach phase:** run 5 still lists one hidden requirement as "disclosed late" and one as
    "not disclosed" in that phase (the axis scored 100 overall). I have not found which disclosure the examiner expects there.
