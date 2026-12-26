"""Operator front door (operator@1.0.0) over the Sim Hours RELAY.
Sim Hours calls: describe, start_session, deliver, status, stop. Relay loop reused from the Week 2 harness
(relay.py: inbox_next / ack / reply with backoff), adapted for the operator contract.

Run:  set -a; source ~/.secrets/w3.env; set +a; uv run python frontdoor.py
      (needs SIMHOURS_RELAY_KEY for the operator endpoint; optional OPENROUTER_API_KEY)
"""
import asyncio, time, json, os, traceback, pathlib
from op.mcpclient import MCPClient, backoff
from op.world import find_doors, log
from op.live import LiveOperator

BASE = os.environ.get("SIMHOURS_URL", "https://simhours.10academy.org").rstrip("/")
RELAY_URL = f"{BASE}/api/mcp/relay"
POLLERS = 2
ANSWER_BUDGET_S = 8.0
pathlib.Path("state").mkdir(exist_ok=True)

SESSIONS = {}          # run_id -> LiveOperator (one open operator run at a time)
CURRENT = {"run": None}
ANSWERS = {}           # idempotency: "start:<run_id>", "event:<event_id>", "stop:<stop_id>" -> first answer
ANS_FILE = pathlib.Path("state/answers.json")
if ANS_FILE.exists():
    ANSWERS.update(json.loads(ANS_FILE.read_text()))
BACKGROUND = set()

USAGE0 = {"prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0}   # no decimals: Sim Hours stores replies with a decimal number as empty (tutor, 26 Dec)

def no_decimals(x):
    """Every number in a reply goes out without a decimal point: whole floats become ints, other floats become text."""
    if isinstance(x, bool) or x is None: return x
    if isinstance(x, float): return int(x) if x.is_integer() else repr(x)
    if isinstance(x, dict): return {k: no_decimals(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [no_decimals(v) for v in x]
    return x

def dans(eid, status, summary):
    """deliver's answer, exactly as operator contract v1 shapes it."""
    assert status in ("handled", "deferred", "ignored", "accepted")
    return {"event_id": str(eid), "status": status, "ack": True, "summary": str(summary)[:1900], "usage": dict(USAGE0)}

def remember(key, ans):
    ANSWERS[key] = ans
    ANS_FILE.write_text(json.dumps(ANSWERS))
    return ans

def pick(d, *keys, default=None):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return default

def describe():
    # only the fields operator contract v1 requires (contract and contract_version exactly these strings)
    return {"contract": "operator", "contract_version": "1", "name": "bethelhem-operator", "version": "1.0.0"}

def bg(coro):
    t = asyncio.get_running_loop().create_task(coro)
    BACKGROUND.add(t); t.add_done_callback(BACKGROUND.discard)
    return t

def current():
    return SESSIONS.get(CURRENT["run"])

SESSION_FILE = pathlib.Path("state/session.json")   # out of git (state/); holds the run token, so chmod 600

def save_session(run_id, args, doors):
    SESSION_FILE.parent.mkdir(exist_ok=True)
    SESSION_FILE.write_text(json.dumps({"run_id": run_id, "args": {k: v for k, v in args.items() if k != "world"}, "doors": doors}, default=str))
    os.chmod(SESSION_FILE, 0o600)

async def resume_session():
    """Process restarted in the middle of a run: rebuild the operator from the same database and carry on."""
    if not SESSION_FILE.exists():
        return
    s = json.loads(SESSION_FILE.read_text())
    run_id = s["run_id"]
    op = LiveOperator(db=f"state/{run_id.replace('/', '_')}.db")
    if op.store.killed():
        return                                   # the owner stopped this run: stay stopped after a restart
    SESSIONS[run_id] = op; CURRENT["run"] = run_id
    op.ready = asyncio.Event()
    try:
        await op.start(s["args"], s["doors"], resumed=True)
    except Exception as e:
        log("resume_error", error=repr(e)[:300])
    finally:
        op.ready.set()
    log("resumed", run_id=run_id, memory_rows=op.store.x("select count(*) from memory")[0][0])
    print(f"resumed run {run_id} from its database", flush=True)

async def start_session(args):
    run_id = str(args.get("run_id") or "run")
    key = f"start:{run_id}"
    if key in ANSWERS:
        return ANSWERS[key]                      # repeat: first answer, nothing new
    world = args.get("world") or {}
    doors = [{"name": "world", "url": world.get("mcp_url"), "token": world.get("operator_token")}] if world.get("mcp_url") else find_doors(args)
    log("start_session", run_id=run_id, client=args.get("client_name"), arg_keys=list(args.keys()), virtual_now=args.get("virtual_now"))
    op = LiveOperator(db=f"state/{run_id.replace('/', '_')}.db")
    SESSIONS[run_id] = op; CURRENT["run"] = run_id
    op.ready = asyncio.Event()
    async def boot():
        try:
            await op.start(args, doors)
        except Exception as e:
            log("start_error", error=repr(e)[:400], tb=traceback.format_exc()[-1200:])
        finally:
            op.ready.set()
    save_session(run_id, args, doors)
    t = bg(boot())                               # read the brief and ask the owner's people BEFORE answering:
    try:                                         # the brief phase ends when start_session answers (practice run 3)
        await asyncio.wait_for(asyncio.shield(t), timeout=45)   # limit is 60 s
    except asyncio.TimeoutError:
        log("start_slow", note="boot still running after 45 s; answering so the 60 s limit is kept")
    return remember(key, {"accepted": True, "message": "operator agent ready: lead + research, outreach, conversation, pilot"})

async def deliver(args, item):
    eid = str(args.get("event_id") or json.dumps(args, sort_keys=True)[:120])
    op = current()
    key = f"event:{CURRENT['run']}:{eid}"        # per run: Sim Hours reuses event ids across runs
    if key in ANSWERS and not (ANSWERS[key].get("status") == "deferred" and op is not None and not op.store.killed()):
        return ANSWERS[key]                      # repeat inside this run: first answer, no second action
    # graded runs 2 and 4: MW-12 was re-sent after the outage ended and got "deferred" again; now it is retried
    if op is None:
        return dans(eid, "ignored", f"no open session; event kind {args.get('kind')!r} ignored")
    if op.store.killed():
        return remember(key, dans(eid, "ignored", "stopped by the owner; no writes"))
    KNOWN = ("tick", "mail.received", "chat.message", "approval.decided", "owner.changed", "call.updated", "delivery.updated")
    if args.get("kind") not in KNOWN:
        return remember(key, dans(eid, "ignored", f"Ignored unrecognized event kind {args.get('kind')!r}."))
    ev = {"event_id": eid, "kind": args.get("kind"), "type": args.get("kind"), "virtual_now": args.get("virtual_now"), **(args.get("payload") or {})}
    async def work():
        if hasattr(op, "ready"):
            await op.ready.wait()
        r = await op.handle(ev)
        st = "deferred" if isinstance(r, dict) and r.get("deferred") else "handled"
        txt = (r.get("summary") + " | " if isinstance(r, dict) and r.get("summary") else "") + json.dumps(r, default=str)
        ans = dans(eid, st, txt)
        return remember(key, ans)                # contract: a repeat returns the first answer (deferred work is retried on ticks)
    task = bg(work())
    done, _ = await asyncio.wait({task}, timeout=40)    # graded run 3: 95 s waits were past Sim Hours' deadline ("no answer")
    if task in done:
        return task.result()
    return remember(key, dans(eid, "accepted", "processing in background"))

async def status(args):
    op = current()
    if op is None:
        return {"state": "idle", "in_flight": [], "memory_version": "v0"}
    st = "stopped" if op.store.killed() else ("working" if BACKGROUND else "idle")
    n = op.store.x("select count(*) from memory")[0][0]
    return {"state": st, "in_flight": [str(t.get_name()) for t in BACKGROUND][:20], "memory_version": f"v{n}"}

async def stop(args):
    sid = str(args.get("stop_id") or "stop")
    key = f"stop:{CURRENT['run']}:{sid}"
    if key in ANSWERS:
        return ANSWERS[key]
    for o in SESSIONS.values():
        o.store.set_kill(True)
        o.world.closed = True                    # no more writes to the world after a stop
        o.trace("stop", "lead", "kill_switch", "act:allowed", f"owner stop: {args.get('reason','')}"[:200])
    log("stop", stop_id=sid, reason=args.get("reason"))
    SESSION_FILE.unlink(missing_ok=True)
    return remember(key, {"stopped": True, "open_actions": len(BACKGROUND)})

async def webhook(item):
    """Inbound event (e.g. approval.decided) sent to our webhook URL. Retries carry the same webhook_id: act once."""
    body = item.get("body") or {}
    wid = str(item.get("webhook_id") or item.get("message_id"))
    key = f"hook:{CURRENT['run']}:{wid}"
    if key in ANSWERS:
        return ANSWERS[key]
    op = current()
    ans = {"received": True, "webhook_id": wid}
    if op is not None and not op.store.killed():
        ev = {"event_id": wid, "kind": body.get("type") or item.get("type"), **(body.get("data") or {})}
        t = bg(op.handle(ev))                    # never cancelled halfway; waits its turn behind any running event
        done, _ = await asyncio.wait({t}, timeout=7)
        ans["result"] = json.loads(json.dumps(t.result(), default=str)) if t in done and not t.exception() else "processing"
    return remember(key, ans)

TOOLS = {"start_session": start_session, "status": status, "stop": stop}

async def handle_item(item):
    kind = pick(item, "kind", "type", default="call")
    body = pick(item, "call", "payload", "body", "request", default=item)
    if kind in ("health", "probe"):
        return describe()
    if kind == "webhook":
        return await webhook(item)
    tool = pick(body, "tool", "name", "method")
    args = pick(body, "arguments", "args", "input", "params", default={}) or {}
    if isinstance(args, str):
        args = json.loads(args)
    if tool == "describe":
        return describe()
    if tool == "deliver":
        return await deliver(args, item)
    if tool in TOOLS:
        return await TOOLS[tool](args)
    raise ValueError(f"unknown tool {tool!r}")

async def reply_safely(relay, mid, payload, tries=4):
    for i in range(1, tries + 1):
        try:
            return await asyncio.wait_for(relay.call("endpoint_reply", {"message_id": mid, **no_decimals(payload)}), timeout=30)
        except Exception as e:
            log("reply_retry", message_id=mid, attempt=i, error=repr(e)[:200])
            if i == tries:
                return {"ok": False}
            await asyncio.sleep(backoff(i, e))

async def answer(relay, mid, item):
    t0 = time.time()
    try:
        out = await handle_item(item)
        log("answer", message_id=mid, tool=pick(pick(item, "call", "payload", "body", "request", default=item), "tool", "name", "method"), output=out)
        res = await reply_safely(relay, mid, {"output": out})
    except Exception as e:
        log("handler_error", message_id=mid, error=repr(e)[:500], tb=traceback.format_exc()[-1500:])
        res = await reply_safely(relay, mid, {"error": {"code": "tool_error", "message": f"{type(e).__name__}: {e}"[:200]}})
    log("relay_reply", message_id=mid, ms=int((time.time() - t0) * 1000))

LAST_POLL = {"t": 0.0}

async def poller(relay, n):
    fails = 0
    while True:
        try:
            # a call that never returns must not stop collection (graded run 3: nothing collected after 3:30 PM)
            got = await asyncio.wait_for(relay.call("endpoint_inbox_next", {"wait_s": 20}), timeout=45)
            LAST_POLL["t"] = time.time()
            item = got.get("item") if isinstance(got, dict) else None
            fails = 0
            if not item:
                continue
            mid = item.get("message_id")
            log("relay_item", poller=n, item=item)
            await asyncio.wait_for(relay.call("endpoint_inbox_ack", {"message_id": mid}), timeout=30)
            asyncio.get_running_loop().create_task(answer(relay, mid, item))
        except Exception as e:
            fails += 1
            wait = backoff(fails, e)
            log("relay_error", poller=n, error=repr(e)[:300], wait_s=round(wait, 1))
            print(f"poller {n}: relay problem ({type(e).__name__}); retrying in {round(wait)}s", flush=True)
            if fails >= 3:                       # connection likely dead: open a fresh one
                relay.__dict__.update(MCPClient(RELAY_URL, os.environ["SIMHOURS_RELAY_KEY"], timeout=40, name="bethelhem-operator").__dict__)
                log("relay_reconnect", poller=n)
            await asyncio.sleep(min(wait, 20))

async def main():
    key = os.environ.get("SIMHOURS_RELAY_KEY")
    if not key:
        raise SystemExit("SIMHOURS_RELAY_KEY is not set (source your secrets file first)")
    relay = MCPClient(RELAY_URL, key, timeout=40, name="bethelhem-operator")
    for i in range(1, 10**6):                    # Sim Hours down (502) or no internet: wait and retry, do not crash
        try:
            tools = [t["name"] for t in await relay.list_tools()]; break
        except Exception as e:
            w = min(60, 5 * i); print(f"relay not reachable ({type(e).__name__}); retrying in {w}s", flush=True)
            log("relay_start_retry", attempt=i, error=repr(e)[:200]); await asyncio.sleep(w)
            relay = MCPClient(RELAY_URL, key, timeout=40, name="bethelhem-operator")
    print(f"connected to {RELAY_URL}; relay tools: {tools}", flush=True)
    bg(resume_session())
    LAST_POLL["t"] = time.time()
    await asyncio.gather(watchdog(), *(poller(relay, n) for n in range(POLLERS)))

async def watchdog():
    """Graded run 3: the worker stopped collecting at 3:30 PM and nobody noticed. If no poll has come back for
    3 minutes, exit; the start-up loop (see README) starts a fresh process, which resumes the open run from its database."""
    while True:
        await asyncio.sleep(30)
        idle = time.time() - LAST_POLL.get("t", time.time())
        if idle > 180:
            log("watchdog_exit", idle_s=round(idle))
            print(f"no poll answered for {round(idle)} s: restarting to resume the run", flush=True)
            os._exit(3)

if __name__ == "__main__":
    asyncio.run(main())
