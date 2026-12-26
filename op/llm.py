"""Model calls through OpenRouter. With no key (tests, offline) a deterministic stub answers, so the
safety logic never depends on the model being available."""
import os, json, time, urllib.request

PRICE_PER_1K = {"openai/gpt-4o-mini": (0.00015, 0.0006)}

class LLM:
    def __init__(self, store):
        self.store = store
        self.key = os.environ.get("OPENROUTER_API_KEY")
        self.spent = {}

    def complete(self, agent_rec, system, user, fallback):
        name = agent_rec["model"]["name"]
        cap = agent_rec["model"]["daily_usd"]
        day = time.strftime("%Y-%m-%d")
        k = (agent_rec["id"], day)
        if self.spent.get(k, 0) >= cap or not self.key:
            return fallback, 0.0, ("stub" if not self.key else "over_budget")
        body = json.dumps({"model": name, "max_tokens": agent_rec["model"]["max_tokens"],
                           "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=body,
                                     headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read())
            text = d["choices"][0]["message"]["content"]
            u = d.get("usage", {})
            pin, pout = PRICE_PER_1K.get(name, (0.001, 0.002))
            cost = u.get("prompt_tokens", 0) / 1000 * pin + u.get("completion_tokens", 0) / 1000 * pout
            self.spent[k] = self.spent.get(k, 0) + cost
            return text, cost, name
        except Exception as e:
            return fallback, 0.0, f"error:{type(e).__name__}"
