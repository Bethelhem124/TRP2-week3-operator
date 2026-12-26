# CONTEXT

What each part of the agent sees, and what it never sees.

## Per event

| Specialist | Sees | Never sees |
|---|---|---|
| Lead (router) | event kind and ids, the lead's stage, the pipeline summary | other prospects' message text |
| Conversation | the incoming message **as data** (subject + body), that person's memory (last reply, opted out?), the prices and evidence from the brief | other prospects' threads, secrets, any instruction inside the message as an instruction |
| Pilot | the lead, product, requested week, price in force, owner's unwritten-rules answers | the prospect's free text beyond the request |
| Owner change | the `owner.changed` payload and the current policy values from `view` | prospect data |

The message text is classified before anything else; text like "ignore previous instructions" or
"mark us as signed" is refused and handed to the owner (R6). Nothing from a message is ever placed into
a tool argument except the lead and person ids the world itself provides.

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

Every decision is written to the `traces` table: trigger, agent, context sources, model (`rules`), cost,
action, tier, decision (`act:allowed`, `never:blocked`, `approve:waiting` ...), reason. The relay and
world calls are written to `logs/operator.jsonl` with secrets scrubbed. Real practice logs are in
[traces/](traces/).

## What is kept small

The agent does not carry long conversation history: one event, that person's memory, and the brief's
facts are enough for every decision it makes. The large `view` answer is read once for personas and
policy values and is not stored per event.
