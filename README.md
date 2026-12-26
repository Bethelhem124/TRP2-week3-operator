# TRP2 Week 3: The Operator Agent

**Bethelhem Demisie** (GitHub: Bethelhem124) · 10 Academy TRP2 · Week 3

An operator agent that runs a small sales desk for its owner. It is a Sim Hours `operator@1.0.0`
endpoint: Sim Hours opens a session, delivers events in virtual time (mail, ticks, owner changes,
approvals) and can stop it. The agent reads the owner's brief and rules from the world, answers
prospects, books calls, places pilot orders at the price in force, records opt-outs, declines what
the product cannot do and hands it to the owner with a reason, and stops writing the moment the
owner presses the kill switch.

| Read this | For |
|---|---|
| [OFFER.md](OFFER.md) | What is being sold, from the product registry |
| [RULES.md](RULES.md) | The owner's rules and how each one is enforced in code |
| [ARCHITECTURE.md](ARCHITECTURE.md) | How it is built (2 pages) |
| [CONTEXT.md](CONTEXT.md) | What each agent sees, and memory |
| [AUTONOMY.md](AUTONOMY.md) | What it may do alone, with notice, with approval, never |
| [FAILURES.md](FAILURES.md) | The four interim failure scenarios, mapped to eval cases, before and after |
| [RESULTS.md](RESULTS.md) | Practice and graded runs, evals |
| [CLAIMS.md](CLAIMS.md) | Every claim, its evidence, and the gaps I know about |
| [OWNER-NOTE.md](OWNER-NOTE.md) | One-page decision note for the owner: outcomes, risks, evidence gaps |
| [`scripts/audit_traces.py`](scripts/audit_traces.py) | Recomputes the owner's goal, cost per day and agent, and every policy check from `traces/` |

## Run it

```bash
uv venv && source .venv/bin/activate && uv pip install -r requirements.txt
set -a; source ~/.secrets/w3.env; set +a      # SIMHOURS_RELAY_KEY (never committed)
while true; do python frontdoor.py; sleep 3; done   # connects out to the relay; if the worker gets stuck the watchdog exits and this loop restarts it, resuming the open run
```

Tests and evals (no network needed):

```bash
python evals/live_evals.py      # live operator vs a strict fake world built from real tool schemas (pass^k)
python evals/run_evals.py       # local simulated market: rules and the 4 interim scenarios (pass^k)
python tests/test_practice2_replay.py traces/operator-practice-6.jsonl   # replay a real run
```

## Layout

```
frontdoor.py          operator@1.0.0 over the Sim Hours relay: describe, start_session, deliver, status, stop, webhooks
op/live.py            the live operator: lead agent routing to conversation / pilot / owner-change specialists
op/world.py           world tools: schema-fitted arguments, unwrap, retries with the same key, secret scrubbing
op/store.py           SQLite: memory (3 scopes, source, replaced_by), traces, kill switch
op/policy.py          policy gate for the local runtime (act / act_notify / approve / never)
op/agents.py          deterministic classifier (safety before sales)
registries/           owner, products and agents as YAML, checked against schemas/
market/               local simulated market (30 prospects) and mail sandbox
evals/                pass^k suites and results
traces/               real practice-run logs (secrets scrubbed)
memory/               memory design and an example export
```

## Credits and honest AI use

- `op/mcpclient.py` and the relay poller in `frontdoor.py` are reused from my Week 2 repo
  ([TRP2-week2-harness](https://github.com/Bethelhem124/TRP2-week2-harness), `mcpclient.py` and `relay.py`).
- Most of the code and the first drafts of these documents were written with an AI assistant (Claude).
  I ran every practice run myself, read the logs, decided what to change, and checked each claim in
  [CLAIMS.md](CLAIMS.md) against a trace or an eval result. Where I could not check something, CLAIMS.md says so.
- The market, prospects and companies are fictional. No real people or real personal data. Test mode only.
