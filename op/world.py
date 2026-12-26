"""World tools through the session's door tokens. Discovers which door serves which tool at session start
(tools/list), and calls each write with an idempotency key. Every call and answer is logged."""
import json, time, pathlib, hashlib, re
from .mcpclient import MCPClient, MCPError, backoff, run_is_over

LOG = pathlib.Path("logs"); LOG.mkdir(exist_ok=True)

SECRET_KEYS = {"token", "door_token", "access_token", "bearer", "mcp_token", "authorization", "relay_key", "api_key",
               "operator_token", "inbound_secret", "webhook_secret", "secret", "password"}

def scrub(o):
    if isinstance(o, dict):
        return {k: ("***" if (k.lower() in SECRET_KEYS or "secret" in k.lower() or k.lower().endswith("token")) else scrub(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [scrub(v) for v in o]
    if isinstance(o, str) and (o.startswith(("swrelay.", "sk-or-", "eyJ", "swanrun.", "whsec_"))):
        return "***"
    return o

def log(kind, **kw):
    with open(LOG / "operator.jsonl", "a") as f:
        f.write(json.dumps(scrub({"t": time.time(), "kind": kind, **kw}), default=str) + "\n")

def find_doors(obj, out=None, path=""):
    """Find every {url, token} pair anywhere in start_session's arguments (field names vary)."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        url = next((obj[k] for k in ("mcp_url", "url", "endpoint", "door_url", "server_url") if isinstance(obj.get(k), str) and obj[k].startswith("http")), None)
        tok = next((obj[k] for k in ("token", "door_token", "access_token", "bearer", "mcp_token") if isinstance(obj.get(k), str)), None)
        if url and tok:
            out.append({"name": obj.get("name") or obj.get("door") or path.strip("."), "url": url, "token": tok})
        for k, v in obj.items():
            find_doors(v, out, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            find_doors(v, out, f"{path}[{i}]")
    return out

class World:
    ALIASES = {"text": ["body", "message", "content", "text"], "body": ["text", "message", "content"],
               "person_id": ["to", "to_person", "recipient", "from_person"], "to": ["person_id", "to_person", "recipient"],
               "channel_id": ["channel"], "channel": ["channel_id"], "page_id": ["id", "policy_id"], "question": ["text", "message"]}

    def __init__(self):
        self.clients, self.route, self.closed, self.schemas = [], {}, False, {}
        self.failures = 0                        # failed writes; the operator reads this to decide handled vs deferred
        self.refusals = 0                        # of those, refused by a business rule (not retryable): never deferred

    async def open(self, doors):
        for d in doors:
            c = MCPClient(d["url"], d["token"], timeout=30, name="bethelhem-operator")
            try:
                tools = await c.list_tools()
            except Exception as e:
                log("door_error", door=d["name"], error=repr(e)[:300]); continue
            self.clients.append(c)
            slow = MCPClient(d["url"], d["token"], timeout=90, name="bethelhem-operator")   # people answer slowly
            for t in tools:
                # graded run 3: every ask_person timed out at 30 s, so the owner's rules were heard late
                self.route.setdefault(t["name"], slow if t["name"] == "ask_person" else c)
                self.schemas[t["name"]] = t.get("inputSchema") or {}
            log("door_open", door=d["name"], tools=[t["name"] for t in tools],
                schemas={t["name"]: t.get("inputSchema") or {} for t in tools})
        return sorted(self.route)

    def has(self, tool):
        return tool in self.route

    def find(self, *words):
        """First tool whose name contains all the words (e.g. find('channel','send'))."""
        for name in sorted(self.route):
            if all(w in name for w in words):
                return name
        return None

    @staticmethod
    def key(*parts):
        """Readable, deterministic idempotency key that starts with the event it serves (R7), e.g.
        'p2-optout.optout.p2_ops'. The same event (a duplicate or a retry) always gives the same key."""
        clean = [re.sub(r"[^A-Za-z0-9_-]+", "-", str(x)).strip("-") for x in parts if x not in (None, "")]
        k = ".".join(c for c in clean if c)
        if len(k) > 180:
            k = k[:160] + "." + hashlib.sha256(k.encode()).hexdigest()[:12]
        return k or "op"

    def adapt(self, tool, args):
        """Fit our arguments to the tool's real input schema: rename by alias, drop what it does not take."""
        sch = self.schemas.get(tool) or {}
        props = set((sch.get("properties") or {}).keys())
        if not props:
            return args
        out = {k: v for k, v in args.items() if k in props and v is not None}
        for k in props - set(out):
            for a in self.ALIASES.get(k, []):
                if args.get(a) is not None:
                    out[k] = args[a]; break
        return out

    @staticmethod
    def unwrap(res):
        if isinstance(res, dict) and isinstance(res.get("data"), dict):
            d = res["data"]
            if "response" in d:
                r = d["response"]
                if str(d.get("status", "")).lower() == "unavailable":
                    return {"ok": False, "error": "service_unavailable", "transient": True, "response": r}
                if str(d.get("status", "")).lower() == "error":
                    err = r.get("error") if isinstance(r, dict) else r
                    return {"ok": False, "error": err, "response": r}
                return r if isinstance(r, dict) else {"items": r}
            return d
        return res

    async def call(self, tool, args=None, retries=3):
        if self.closed:
            return {"ok": False, "error": "run closed"}
        if tool not in self.route:
            log("tool_missing", tool=tool); return {"ok": False, "error": f"no tool {tool}"}
        for i in range(1, retries + 1):
            try:
                a = self.adapt(tool, args or {})
                res = await self.route[tool].call(tool, a)
                log("tool", tool=tool, args=a, result=res)
                if isinstance(res, dict) and res.get("ok") is False:
                    self.failures += 1
                    return {"ok": False, "error": res.get("error")}
                out = self.unwrap(res)
                if isinstance(out, dict) and out.get("transient"):
                    log("tool_unavailable", tool=tool, attempt=i)
                    if i < retries:
                        await __import__("asyncio").sleep(min(2 * i, 4) * getattr(self, "pause", 1)); continue      # outage window: retry with the same key
                    self.failures += 1; return out                                       # still down: the event is deferred and retried on a tick
                if isinstance(out, dict) and out.get("ok") is False:
                    self.failures += 1; self.refusals += 1                              # a business answer (owner_decision_required, lead_opted_out ...)
                    log("tool_refused", tool=tool, error=out.get("error"))
                return out
            except MCPError as e:
                if run_is_over(e):
                    self.closed = True; log("run_over", tool=tool, error=str(e)[:300]); return {"ok": False, "error": "run over"}
                msg = str(e).lower()
                transient = e.status in (429, 500, 502, 503, 504) or "unavailable" in msg or "timeout" in msg
                log("tool_error", tool=tool, args=args, error=str(e)[:500], data=e.data, attempt=i)
                if not transient or i == retries:
                    self.failures += 1
                    return {"ok": False, "error": str(e)[:500], "data": e.data}
                await __import__("asyncio").sleep(backoff(i, e))   # same idempotency key on retry
            except Exception as e:
                log("tool_error", tool=tool, error=repr(e)[:300], attempt=i)
                if i == retries:
                    self.failures += 1
                    return {"ok": False, "error": repr(e)[:300]}
                await __import__("asyncio").sleep(backoff(i, e))
