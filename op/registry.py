"""Loads owner, product and agent entries and validates each against its schema.
An entry that fails its schema is never handed to an agent."""
import json, pathlib, yaml, jsonschema, copy

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMAS = {k: json.loads((ROOT / f"schemas/{k}.schema.json").read_text()) for k in ("owner", "product", "agent")}

class RegistryError(Exception): pass

def _load(path, kind):
    data = yaml.safe_load(pathlib.Path(path).read_text())
    try:
        jsonschema.validate(data, SCHEMAS[kind])
    except jsonschema.ValidationError as e:
        raise RegistryError(f"{path}: {e.message}") from None
    return data

def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out

class Registry:
    def __init__(self, root=ROOT / "registries"):
        self.root = pathlib.Path(root)
        self.reload()

    def reload(self):
        self.errors = []
        self.owner = _load(self.root / "owner.yaml", "owner")
        self.products = {}
        for p in sorted((self.root / "products").glob("*.yaml")):
            try:
                d = _load(p, "product")
                if d["status"] == "live":
                    self.products[d["id"]] = d
            except RegistryError as e:
                self.errors.append(str(e))
        raw = {}
        for p in sorted((self.root / "agents").glob("*.yaml")):
            d = yaml.safe_load(p.read_text()); raw[d["id"]] = d
        self.agents = {}
        for aid, d in raw.items():
            if aid == "prospect-facing":
                continue
            base = raw.get(d.get("extends", ""), {})
            merged = _merge(base, d) if base else d
            # rules every agent must keep: base keep_out and base instructions are always prepended
            if base:
                merged["context"]["keep_out"] = sorted(set(base["context"]["keep_out"]) | set(d["context"]["keep_out"]))
                merged["instructions"] = base["instructions"] + "\n" + d["instructions"]
            try:
                jsonschema.validate(merged, SCHEMAS["agent"])
                self.agents[aid] = merged
            except jsonschema.ValidationError as e:
                self.errors.append(f"agent {aid}: {e.message}")

    def rule(self, action):
        for r in self.owner["rules"]:
            if r.get("action") == action:
                return r
        return None

    def version_tag(self, product_id):
        return f"owner@v{self.owner['version']}+{product_id}@v{self.products[product_id]['version']}"
