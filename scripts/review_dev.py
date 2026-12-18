"""Development-set review: failures, disagreements between models, and alerts."""
import json, re, collections
from common import FIELDS, truth, verdict, gate, keyword_extract, agrees
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
load = lambda p: {o["id"]: o for o in map(json.loads, p.open())}
rows = load(ROOT / "data" / "dev.jsonl")
Q = load(ROOT / "outputs" / "dev__qwen3.8-27b.jsonl")
G = load(ROOT / "outputs" / "dev__gemma4-26b-a4b-it-qat.jsonl")
for name, m in (("qwen", Q), ("gemma", G)):
    secs = sorted(o["seconds"] for o in m.values())
    print(name, "n", len(m), "errors", sum(bool(o["error"]) for o in m.values()), "median s", secs[len(secs) // 2])
count = collections.Counter()
lines = []
for i, r in rows.items():
    text = r["listing"]["description"]
    t, k = truth(r["listing"], r["vin"]), keyword_extract(text)
    for f in FIELDS:
        q, g = ((m[i]["claims"] or {}).get(f, {"value": None, "evidence": ""}) for m in (Q, G))
        count[f, "rules", verdict(f, k[f], t[f])] += 1
        count[f, "qwen", verdict(f, q, t[f])] += 1
        count[f, "gate", gate(f, q, g, t[f], text[:6000])] += 1
        differ = not agrees(f, q["value"], g["value"])
        alert = verdict(f, q, t[f]) == "contradicted"
        if differ or alert:
            lines.append(f"{i} {f} {'ALERT ' if alert else ''}qwen={q['value']} gemma={g['value']} truth={t[f]}\n"
                         f"    q:{q['evidence'][:150]!r}\n    g:{g['evidence'][:150]!r}")
for f in FIELDS:
    for method in ("rules", "qwen", "gate"):
        print(f, method, {v: n for (ff, mm, v), n in count.items() if ff == f and mm == method})
print("\n".join(lines))
