"""Clean timing: each model alone on the same 20 development listings (first call, which loads the model, discarded)."""
import json, statistics, time
from pathlib import Path
from extract import ask

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(l) for l in (ROOT / "data" / "dev.jsonl").open()][:21]
result = {}
for name, model in (("qwen", "qwen3.8:27b"), ("gemma", "gemma4:26b-a4b-it-qat")):
    secs = []
    for r in rows:
        start = time.time()
        ask(model, r["listing"]["description"])
        secs.append(time.time() - start)
    secs = secs[1:]
    result[name] = {"n": len(secs), "median": statistics.median(secs), "mean": statistics.mean(secs)}
    print(name, result[name])
(ROOT / "results" / "timing.json").write_text(json.dumps(result))
