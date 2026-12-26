# memory

The agent's memory is the `memory` table in its SQLite store (`state/<run_id>.db`, one file per run,
kept out of git). See [CONTEXT.md](../CONTEXT.md) for the three scopes and the fields.

`example-practice-replay.json` is a real export: the practice day's events (p1 pilot order, p2 opt-out,
p3 air-gap decline, owner change) replayed against the strict fake world in `evals/live_evals.py`.
Policy page text is omitted to keep the file short.

## Restarts

If the process dies in the middle of a run, the next start-up reads `state/session.json` (the open run, chmod 600,
never in git) and rebuilds the operator from the same database. What it restores: the owner's latest price and
rules (`business/owner/learned`), pending approvals and unanswered events (`work/<lead>/...`), and the first answer
to every event already delivered (`state/answers.json`), so a repeated event gets the same answer and no new action.
A run the owner stopped stays stopped. Evidence: `traces/live-restart-eval.jsonl` (calls before the crash and after
the restart) and the eval `restart_mid_run_resumes_with_new_price_and_acts_once`. Not yet seen in a live Sim Hours run.

## The crash window

The dangerous moment is between a world write (an order accepted) and the agent recording it. The live path
closes it with deterministic idempotency keys: after a crash, the re-sent event repeats the same call with the
same key, the world answers the first result (`replayed`), and only then is the outcome recorded and the email
sent. Evidence: eval `crash_between_side_effect_and_record_acts_once` (process killed right after
`crm_submit_delivery_order` returned ok: after restart, one real order, one replay, one email).
