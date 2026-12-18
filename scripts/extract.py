"""Run a local Ollama model over a split. Resumable: finished ids are skipped."""
import json, sys, time, urllib.request
from pathlib import Path
from common import FIELDS

ROOT = Path(__file__).resolve().parents[1]
MAX_CHARS = 6000
PROMPT = (ROOT / "prompts" / "extract.txt").read_text()


def claim(value_schema):
    return {"type": "object", "properties": {"value": value_schema, "evidence": {"type": "string"}},
            "required": ["value", "evidence"]}


SCHEMA = {"type": "object", "required": list(FIELDS), "properties": {
    "cylinders": claim({"type": ["integer", "null"]}),
    "drivetrain": claim({"enum": ["4WD/AWD", "2WD", None]}),
    "fuel": claim({"enum": ["gas", "diesel", "hybrid", "electric", None]}),
    "mileage": claim({"type": ["integer", "null"]})}}


def ask(model, text):
    body = {"model": model, "stream": False, "think": False, "format": SCHEMA,
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 600},
            "messages": [{"role": "system", "content": PROMPT},
                         {"role": "user", "content": "<ad>\n" + text[:MAX_CHARS] + "\n</ad>"}]}
    req = urllib.request.Request("http://localhost:11434/api/chat", json.dumps(body).encode())
    return json.load(urllib.request.urlopen(req, timeout=600))["message"]["content"]


def main(split, model, limit=None):
    out = ROOT / "outputs" / f"{split}__{model.replace(':', '-')}.jsonl"
    done = {json.loads(l)["id"] for l in out.open()} if out.exists() else set()
    rows = [json.loads(l) for l in (ROOT / "data" / f"{split}.jsonl").open()][:limit]
    for n, row in enumerate(rows):
        if row["id"] in done:
            continue
        start = time.time()
        raw, claims, error = "", None, None
        try:
            raw = ask(model, row["listing"]["description"])
            claims = json.loads(raw)
        except Exception as e:  # record the failure; it is a result too
            error = repr(e)
        with out.open("a") as f:
            f.write(json.dumps({"id": row["id"], "claims": claims, "raw": raw, "error": error,
                                "seconds": round(time.time() - start, 2),
                                "chars": len(row["listing"]["description"])}) + "\n")
        print(f"{n + 1}/{len(rows)} {row['id']} {time.time() - start:.1f}s {error or ''}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else None)
