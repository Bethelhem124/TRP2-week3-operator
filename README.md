# Operator agent

An agent that runs a small inbound sales desk for one owner. It answers prospects, books calls, orders pilots
at the price in force, records opt-outs, declines what the product cannot do and hands it to the owner with a
reason, and stops the moment the owner presses stop.

**Everything here is a simulation.** No real person is contacted and no real money moves.

| Read | For |
|---|---|
| [RESULTS.md](RESULTS.md) | what happened in the graded and practice runs, and the evals |
| [ARCHITECTURE.md](ARCHITECTURE.md), [CONTEXT.md](CONTEXT.md) | how it works, and what each agent sees |
| [AUTONOMY.md](AUTONOMY.md), [RULES.md](RULES.md), [OFFER.md](OFFER.md) | what it may do, the owner's rules, what is sold |
| [FAILURES.md](FAILURES.md) | what went wrong and what changed |
| [CLAIMS.md](CLAIMS.md) | every claim with its evidence, and the gaps |
| [OWNER-NOTE.md](OWNER-NOTE.md) | one-page note for the owner |

## Run it

```bash
uv venv && source .venv/bin/activate && uv pip install -r requirements.txt
# the relay key comes from an environment variable; it is never committed
python frontdoor.py
```

Tests (no network needed):

```bash
python evals/live_evals.py        # live agent against a fake world built from the real tool schemas
python evals/run_evals.py         # local simulated market: rules and failure scenarios
python scripts/audit_traces.py    # goal, cost and policy checks recomputed from traces/
```

## What is where

| Folder | Holds |
|---|---|
| `op/` | the agents, memory, world tools and policy |
| `registries/` | owner, products and agents as YAML |
| `market/` | the local simulated market |
| `evals/` | test cases and recorded results |
| `traces/` | run logs, secrets removed |
| `memory/` | memory design and an example export |

## Credit

- The MCP client and relay poller are reused from my Week 2 repo.
- Written with AI help: Claude wrote most of the code and first drafts under my direction. I ran every run,
  read the logs, chose each change, and checked each claim in [CLAIMS.md](CLAIMS.md).
