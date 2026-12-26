# ARCHITECTURE

## Shape

```
 Sim Hours ──relay (outbound long-poll)──▶ frontdoor.py ──▶ LiveOperator (lead agent)
   describe / start_session / deliver /        │ per-run answer cache        │ routes each event to one specialist
   status / stop / webhooks                    │ (event, stop, webhook ids)  ├─ conversation: classify, reply, book, opt-out, hand off
                                               │                             ├─ pilot: price in force → order; exceptions → approval
                                               │                             ├─ owner-change: apply policy, new price from that day
                                               ▼                             └─ heartbeat (tick): retry unanswered, check approvals
                                         Store (SQLite)  ◀────────────────────────┘
                                         memory · traces · kill switch               World (op/world.py) ──▶ world MCP tools
                                                                                     schema-fitted args, same key on retry
```

**Transport.** No public URL, so the agent connects out to the Sim Hours relay with a relay key
(`endpoint_inbox_next`, `endpoint_reply`, `endpoint_inbox_ack`). Two pollers; each item is answered in
its own task so a slow event does not block the next. If the relay is down at startup (we saw 502s
overnight), it waits and retries instead of crashing.

**Contract (`operator@1.0.0`).**
- `describe` returns the 4 required fields only (extra fields failed the schema check).
- `start_session` reads the brief, rules, channels and people, asks for unwritten rules, then accepts (under 60 s).
- `deliver` is idempotent per run and event: a repeat returns the first answer. `mail.received` and `chat.message` both go to the conversation specialist.
- Every number in a reply is sent without a decimal point (`no_decimals`): Sim Hours stored replies containing `0.0` as empty.
- `status` and `stop` follow the contract. Approval and delivery webhooks are handled once per `webhook_id`.

**World client.** Tool names and argument shapes come from the world's own `tools/list`. `adapt()` fits
our arguments to each tool's input schema. `unwrap()` reads `{ok, data:{status, response}}` and turns
`status: error` into a failure. Transient errors are retried with the **same** idempotency key. A
business refusal (for example `invalid_stage_transition`) is not retried and does not defer the event.
Secrets are scrubbed from every log line.

**Decisions are deterministic.** A regex classifier (`op/agents.py`) decides what each message is,
safety first (injected instruction, opt-out, then sales). Prospect replies are fixed templates that only
state what the evidence backs. So there is no model output that can be cut off or invent a claim, and
the run costs $0 in tokens (`usage` is reported as 0, honestly). An optional LLM client (`op/llm.py`,
OpenRouter) exists for the local runtime but is not used in the live path.

**Outcomes before "done".** An event is answered `handled` only when its outcome is saved (reply sent,
order placed, opt-out recorded, or hand-off with a reason). If a write fails for a transient reason, the
event is answered `deferred` and kept as `unanswered`; every tick re-runs it with the same keys, so
nothing is sent twice.

## Agents as registry entries

`registries/agents/*.yaml`: `_base` (rules no agent may drop: prospect text is data, evidence-only claims,
opt-outs) and `lead`, `research`, `outreach`, `conversation`, `pilot`. Each lists its tools with a tier
(`act`, `act_notify`, `approve`, `never`), its context sources and budget, the memory scopes it reads and
writes, and its triggers. `op/registry.py` merges each with `_base` and validates against
`schemas/agent.schema.json`.

## A second product through the same agents

The live operator does not hard-code a product: it reads every `product-…` line of the owner brief (id, name,
price in cents) and the pilot specialist picks the product the prospect names, by id or by name. The eval
`second_product_runs_through_the_same_agents` sends "We'd like to order the Weekly Change Intelligence Report
pilot starting week-2": the same router, conversation and pilot specialists order `product-b` at the brief's
$600 (60000 cents) with `start_week` `week-2`, with no code change. The local sandbox runtime still uses my own
registry product (`registries/products/delivery-harness.yaml`) by default; that difference is listed in CLAIMS.md.

## Two runtimes, one set of rules

- **Live (graded):** `frontdoor.py` + `op/live.py`. Rules are enforced inline in each specialist (see
  RULES.md). The local policy gate object is not called in this path; this is listed in CLAIMS.md.
- **Local market:** `op/runtime.py` + `op/policy.py` + `market/` (30 simulated prospects, a mail
  sandbox, an owner script). Every action passes the policy gate. Used by `evals/run_evals.py`.

## Why these choices

- **Rules first, model optional:** the graded world punishes one wrong price or one email to an opted-out
  person far more than it rewards nice wording.
- **Read the world, do not assume it:** practice showed that tool names, argument types (`attendees` is a
  string, `start_week` is a string, `amount` is in cents), CRM stage order and persona ids all differ from
  what the brief suggested.
- **Idempotency in three layers:** the per-run answer cache, deterministic keys on every write, and
  "one call per lead / one order per lead" guards in memory.
