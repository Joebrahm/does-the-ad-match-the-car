"""Score each method's extracted claim against Joeb's blind labels (50 test listings)."""
import json, sys
from pathlib import Path
from common import FIELDS, agrees, keyword_extract

ROOT = Path(__file__).resolve().parents[1]
labels = json.load(open(ROOT / "data" / "labels.json"))
rows = {o["id"]: o for o in map(json.loads, (ROOT / "data" / "test.jsonl").open())}
MODELS = {"qwen": "qwen3.8-27b", "gemma": "gemma4-26b-a4b-it-qat"}


def parse(field, raw):
    raw = str(raw).strip()
    if raw == "none":
        return None
    if field in ("cylinders", "mileage"):
        return int(raw.lower().replace(",", "").replace("k", "000"))
    return raw


def claims_for(method):
    if method == "rules":
        return {i: keyword_extract(rows[i]["listing"]["description"][:6000]) for i in labels}
    path = ROOT / "outputs" / f"test__{MODELS[method]}.jsonl"
    out = {o["id"]: o["claims"] for o in map(json.loads, path.open())}
    return out if all(i in out for i in labels) else None


def score(method, show=False):
    claims = claims_for(method)
    if claims is None:
        print(f"{method}: test run not finished for all labeled listings, skipped")
        return
    print(f"\n{method}")
    tot = dict(correct=0, claimed=0, labeled=0)
    for f in FIELDS:
        c = dict(correct=0, claimed=0, labeled=0, wrong=0, false=0, missed=0, unsure=0)
        for i, lab in labels.items():
            if lab[f] == "unsure":
                c["unsure"] += 1
                continue
            truth, got = parse(f, lab[f]), (claims[i].get(f) or {}).get("value")
            c["labeled"] += truth is not None
            c["claimed"] += got is not None
            if truth is not None and got is not None:
                if agrees(f, got, truth):
                    c["correct"] += 1
                else:
                    c["wrong"] += 1
                    if show: print(f"   wrong {i} {f}: label={truth} got={got}")
            elif got is not None:
                c["false"] += 1
                if show: print(f"   false claim {i} {f}: label=none got={got} {claims[i][f].get('evidence', '')[:90]!r}")
            elif truth is not None:
                c["missed"] += 1
                if show: print(f"   missed {i} {f}: label={truth}")
        p = c["correct"] / c["claimed"] if c["claimed"] else float("nan")
        r = c["correct"] / c["labeled"] if c["labeled"] else float("nan")
        print(f"  {f:10} precision {p:.2f} recall {r:.2f}  {c}")
        for k in tot: tot[k] += c[k]
    print(f"  overall    precision {tot['correct'] / tot['claimed']:.3f} recall {tot['correct'] / tot['labeled']:.3f}")


if __name__ == "__main__":
    for m in [a for a in sys.argv[1:] if a != "-v"] or ["rules", "gemma", "qwen"]:
        score(m, show="-v" in sys.argv)
