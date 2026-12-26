# memory

The agent's memory is the `memory` table in its SQLite store (`state/<run_id>.db`, one file per run,
kept out of git). See [CONTEXT.md](../CONTEXT.md) for the three scopes and the fields.

`example-practice-replay.json` is a real export: the practice day's events (p1 pilot order, p2 opt-out,
p3 air-gap decline, owner change) replayed against the strict fake world in `evals/live_evals.py`.
Policy page text is omitted to keep the file short.
