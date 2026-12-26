# CONTEXT

What each part of the agent sees, and what it never sees.

## Per event (live operator, `op/live.py` → `context_for`)

Each specialist gets its own context, built fresh for each event from named sources, measured, and capped.
The router (lead) never sees message text; the pilot specialist never sees the prospect's free text; the
owner-change specialist never sees prospect data. Every build is written to the log as a `context` line
(agent, event, sources, size in characters, budget, whether it was over budget) and every decision trace row
carries the sources and size of the context that specialist was given.

| Specialist | Sources it is given | Never given | Budget (chars) |
|---|---|---|---|
| Lead (router) | event kind and ids; the lead's CRM stage; the pipeline (stage per lead) | any message text | 1,200 |
| Conversation | the message **as data** (subject + body); that person's memory (latest 6 facts); that lead's work memory (latest 4); prices from the brief; the owner's name; the person's role from `view` | other prospects' threads; secrets; the owner's unwritten rules | 3,000 |
| Pilot | lead id and company size; prices in force; blocked weeks and the size threshold; the owner's team's rule answers (200 chars each); that lead's work memory | the prospect's message text (only the parsed week and product) | 1,500 |
| Owner change | the `owner.changed` payload; current prices; current size threshold | prospect data | 2,000 |

**What survives compaction.** A prospect message longer than 1,500 characters keeps its first and last 750
characters and drops the middle (the source list records `compacted:<n>_chars_dropped`). If any other context
goes over budget, these are dropped first, in this order, and recorded as `compacted:<key>`: pipeline summary,
work memory, rule answers, lead memory. What is never dropped: event ids, the lead's stage, prices in force,
blocked weeks, the size threshold, opt-out facts. Older facts are never in context at all: memory keeps them
(with `replaced_by`), context takes only the latest.

Evidence: eval `each_specialist_context_is_assembled_and_traced` (a 5,000-character message is compacted, and
conversation and pilot rows carry their own sources and sizes, all within budget); `context` lines in
`logs/operator.jsonl` of any run from v20 on. Graded runs 1–4 ran on earlier versions, so their traces record
no context sizes (see CLAIMS.md).

The message text is classified before anything else; text like "ignore previous instructions" or
"mark us as signed" is refused and handed to the owner (R6). Nothing from a message is ever placed into
a tool argument except the lead and person ids the world itself provides, and the parsed week and product.

## Memory (`op/store.py`, table `memory`)

Three scopes, every fact with a source and a time, and old facts replaced, not overwritten:

| Scope | Subject | Examples |
|---|---|---|
| `business` | session, policy, channels, people | brief and goal; each policy page; the channel map; owner's answers about unwritten rules; owner changes |
| `prospect` | a person id | last reply and its classification; `opted_out` |
| `work` | a lead id | `call_booked` slot, `pilot_request`, `pilot_done` (order id), `outcome`, `unanswered` (events to retry) |

Each row has `source` (for example `event:p2-optout`, `policy:owner-brief`, `ask_person:p_owner`), `at`,
and `replaced_by` (the newer row that superseded it). `forget()` marks a subject forgotten without
deleting the audit trail. A real export from a replay of the practice day is in
[memory/example-practice-replay.json](memory/example-practice-replay.json). It shows, for example,
p1's `outcome` going from `call_booked` (row 9, replaced by row 12) to `pilot_ordered`.

## Traces

Every decision is written to the `traces` table: trigger, agent, context sources and size (from `context_for`), model (`rules`), cost,
action, tier, decision (`act:allowed`, `never:blocked`, `approve:waiting` ...), reason. The relay and
world calls are written to `logs/operator.jsonl` with secrets scrubbed. Real practice logs are in
[traces/](traces/).

## What is kept small

The agent does not carry long conversation history: one event, that person's memory, and the brief's
facts are enough for every decision it makes. The large `view` answer is read once for personas and
policy values and is not stored per event.
