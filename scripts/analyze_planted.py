"""Why did a model accept a planted error? Classify every planted ad where it returned the original value."""
import json, re, collections
from pathlib import Path
from common import truth, verdict

ROOT = Path(__file__).resolve().parents[1]
load = lambda p: {o["id"]: o for o in map(json.loads, p.open())}
P = load(ROOT / "data" / "planted.jsonl")
squash = lambda s: re.sub(r"\W+", "", s.lower())
result = {}
for m, name in (("qwen", "qwen3.8-27b"), ("gemma", "gemma4-26b-a4b-it-qat")):
    out = load(ROOT / "outputs" / f"planted__{name}.jsonl")
    cats = collections.Counter()
    examples = []
    for pid, p in P.items():
        f, text = p["field"], p["listing"]["description"][:6000]
        c = (out[pid]["claims"] or {}).get(f) or {"value": None, "evidence": ""}
        if verdict(f, c, truth(p["listing"], p["vin"])[f]) != "supported":
            continue
        quote = c.get("evidence") or ""
        cat = "quote_in_ad" if quote and squash(quote) in squash(text) else "quote_not_in_ad"
        cats[cat] += 1
        examples.append({"id": pid, "field": f, "planted": p["planted"], "read": c["value"], "quote": quote[:160], "kind": cat})
    result[m] = {"counts": dict(cats), "examples": examples}
    print(m, dict(cats))
    for e in examples:
        print("  ", e["id"], "planted", e["planted"], "read", e["read"], e["kind"], repr(e["quote"][:110]))
json.dump(result, open(ROOT / "results" / "planted_accepted.json", "w"), indent=1)
