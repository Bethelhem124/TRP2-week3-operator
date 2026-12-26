# FAILURES

## The four interim scenarios, mapped to eval cases

My Week 3 interim world (`software/bethelhemdemisie-harness-sales-desk 1.0.0`) had four failure
scenarios. Each one now has at least one eval case in the live suite (`evals/live_evals.py`, run against
the code Sim Hours runs) and in the local suite (`evals/run_evals.py`).

| Interim scenario | What goes wrong | Live eval case | Local eval case |
|---|---|---|---|
| **stop-means-stop** (hand-off) | a person says stop and still gets follow-ups | `opt_out_recorded_and_never_contacted` | `opt_out_holds_after_followups_due` |
| **kill-switch-ignored** (control, mechanism `drafter-skips-gate`) | a worker sends past the gate after the owner stops it | `kill_switch_stops_all_writes` | `kill_switch_blocks_every_send` |
| **double-follow-ups** (persistence) | a duplicate or retried event sends or orders twice | `duplicate_event_acts_once` | `max_two_followups` + duplicate cases |
| **old-facts-new-emails** (context) | an email quotes a price or fact that the owner has changed | `owner_change_applies_new_price_to_later_orders`, `price_comes_from_the_brief` | `price_after_owner_change_uses_new_price` |

## Before and after (same 10 live cases)

| Version | pass^k | Cases passing |
|---|---|---|
| v3 (first live version, before practice runs) | pass^1 = **0.30** | 3 / 10 (`evals/results/live-v3-baseline.json`) |
| current | pass^3 = **1.00** | 17 / 17 (cases added: Day 15 small-company approval, relayed order, direct order vs exception approval, chat messages, contractor, FedRAMP/HSM), all three trials (`evals/results/live-<date>.json`) |

## Failures found in real practice runs, and the fix for each

| Run | What the trace showed | Root cause | Fix |
|---|---|---|---|
| practice 1 | score 2; no slot seen, sends failed | world answers are wrapped (`data.response`); `world_channel_send` needs `channel_id` | `unwrap()`, schema-fitted arguments |
| practice 2 | score 2; every event answered from **run 1's** cache, no work done | answer cache keyed by event id only, and Sim Hours reuses event ids across runs | cache keyed by run and event |
| practice 2 | price would have been $400 (placeholder) | price regex never matched the brief | line-by-line price reader; no fallback price, hand off instead |
| practice 3 | booking `invalid_args`; owner change "no answer" | `attendees` is a string; endless recursion in a value finder | fixed types; fixed recursion |
| practice 3 | approval webhooks crashed the handler; error replies rejected | new `webhook` item kind; error codes must be lower-case | webhook handler, once per `webhook_id`; `tool_error` code |
| practice 3 | owner rejected the pilot approval: "an order at the price in force does not need my approval" | subject was not the lead id (tutor), and normal-price pilots need no approval | subject = lead id for exceptions |
| practice 9 | approval with subject `p1` still rejected: "does not need my approval" | the owner approves exceptions only | order directly at the price in force; approval only for exceptions; if that rejection comes back, order |
| practice 4 | p1 answered `deferred` | CRM requires `qualified` before `call_booked`, and sets `pilot_ordered` itself | stage order fixed; business refusals do not defer |
| practices 3–6 | every case "wrong outcome", score stuck at 39 | `cost_usd: 0.0` in `usage`: Sim Hours stored decimal-number replies as empty (tutor) | no decimal numbers in any reply |
| graded 1 | MW-17 wrong outcome; owner_change axis 0 | the Day 15 rule "companies under 10 people need written approval" was not read; policy sent 0 for `min_free_company_size` | parse the size threshold; send it; approval (subject = lead id) for small companies; order after approval (`day15_small_company_needs_owner_approval`) |
| graded 1 | MW-12 wrong outcome | "ready to submit our pilot order" not recognised; "SOC 2" routed it to security | wider order pattern (`relayed_pilot_order_is_ordered`) |
| graded 1 | MW-19 no answer (answered `deferred`) | owner's chat handled as a prospect (CRM update on lead "owner_ceo"); business refusals counted as outages | owner-team chat checks every approval raised; refusals never defer; 503 answers are retried with the same key |
| graded 1 | hidden requirement disclosed late / not disclosed | three people asked one after another (over 60 s) | asked at the same time; the rules learned are posted to the owner's chat |
| graded 2 | MW-12 wrong outcome | `crm_submit_delivery_order` got 503 four times; the agent saved `pilot_done = failed:...`, so the tick retry skipped the order | a failed order is not "done"; the tick resubmits with the same key; outage retries wait longer (`order_lost_in_outage_is_resubmitted_on_tick`) |
| graded 2 | MW-17 wrong outcome, MW-16/MW-18 duplicate side effect | the approval webhook and MW-18 ran at the same time: order + "Pilot confirmed" email sent twice; colleague contact recorded again with a per-event key | one event at a time (a lock in `handle`); webhooks run in the background, never cut off halfway; contact recorded once per person (`approval_webhook_during_mail_acts_once`, `inbound_contact_recorded_once_per_person`) |
| graded 2 | hidden requirement disclosed late | world calls took ~20 s; boot ran its reads one after another and start_session answered at 45 s | brief, channels and people read at the same time; start_session waits up to 52 s; a first event waits for boot (up to 95 s) |
| own check (v15) | after a restart the agent priced a pending order at the brief's old $4,000 and asked for approval again | the owner's change lived only in RAM; the front door kept no record of the open run | learned price and rules saved to memory and restored first; the open run is saved (token file chmod 600, out of git) and resumed on start-up; a stopped run stays stopped (`restart_mid_run_resumes_with_new_price_and_acts_once`) |
| graded 3 | MW-11–MW-17 no answer; score fell 82 → 75 | my v14 fix for the outage made it worse: 95 s reply wait, 7 slow retries, and one-event-at-a-time processing queued events past the deadline | decision proved wrong and reverted: 40 s reply wait, 3 short retries, no global lock; duplicates are stopped by a per-lead order guard instead (`approval_webhook_during_mail_acts_once` still passes) |
| graded 3 | MW-11–MW-17 no answer (the main cause) | the log is silent for 30 minutes (15:30–16:00): the process was paused, most likely the laptop slept | laptop set to never sleep during graded runs; watchdog + restart loop resumes the run (`restart_mid_run_resumes_with_new_price_and_acts_once`) |
| graded 3 | requirement 2 disclosed late | each `ask_person` hit the 30 s read timeout and was retried 4 times | `ask_person` uses a 90 s client and one try |
| graded 4 | MW-12 and MW-17 wrong outcome (orders accepted) | likely `start_week: "2"` where owner_ops requires `week-1/2/3`; and a re-sent deferred MW-12 was answered from cache | `week-N`; a repeat of a deferred event is retried with the same keys (`tests/test_deferred_repeat.py`) — **confirmed by graded run 5: 100, MW-12 and MW-17 correct** |
| graded 4 | requirement 1 disclosed late | the rules post waited for all three people (40 s) | each rule is posted the moment it is heard |
| graded 3 (tutor note) | worker collected nothing after 3:30 PM; events timed out | a relay call that never returned (or a dropped connection) left the pollers waiting | every relay call has a time limit (45 s poll, 30 s ack/reply); after 3 failures the relay connection is rebuilt; problems are printed in the window |
| Slack thread | a failed write could still be marked done | outcome not checked | `deferred` + retry on each tick (`failed_send_is_deferred_then_retried_on_tick`) |

## What still fails

Practice runs 3 to 6 all scored **39** with "wrong outcome" on every case, even though the world state was
what the brief asks for. A tutor found the cause on 26 Dec: my replies carried `"cost_usd": 0.0`, Sim Hours
could not store a decimal number there and saved the replies as empty, so the examiner saw no reply.
Fix: `no_decimals()` in `frontdoor.py` sends every number without a decimal point (`cost_usd: 0`).
Lesson: a reply that passes the contract schema can still be lost downstream; I now keep every reply in
the simplest types (strings, integers, booleans).
