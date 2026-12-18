"""Build planted-error listings: rewrite a verified true claim in the ad text into a false one."""
import json, random, re
from pathlib import Path
from common import FIELDS, truth, verdict

ROOT = Path(__file__).resolve().parents[1]
PER_FIELD, SEED = 40, 365
load = lambda p: {o["id"]: o for o in map(json.loads, p.open())}
rows = load(ROOT / "data" / "test.jsonl")
G = load(ROOT / "outputs" / "test__gemma4-26b-a4b-it-qat.jsonl")

CYL = re.compile(r"\bv[- ]?(6|8)\b|\b(3|4|5|6|8|10)[- ]?cyl\w*|\b(?:inline|i)[- ]?(4|6)\b", re.I)
FOURWD = re.compile(r"\b(4x4|4wd|awd|all[- ]wheel[- ]drive|four[- ]wheel[- ]drive|4 wheel drive)\b", re.I)
TWOWD = re.compile(r"\b(2wd|4x2|fwd|rwd|front[- ]wheel[- ]drive|rear[- ]wheel[- ]drive)\b", re.I)


def plant(field, claim_value, text, rng):
    if field == "cylinders":
        digits = {int(next(g for g in m.groups() if g)) for m in CYL.finditer(text)}
        if digits != {claim_value}:
            return None
        new = rng.choice([c for c in (4, 6, 8) if c != claim_value])
        def sub(m):
            old = next(g for g in m.groups() if g)
            return m.group(0).replace(old, str(new), 1)
        return new, CYL.sub(sub, text)
    if field == "drivetrain":
        if claim_value == "4WD/AWD" and FOURWD.search(text) and not TWOWD.search(text):
            return "2WD", FOURWD.sub("FWD", text)
        if claim_value == "2WD" and TWOWD.search(text) and not FOURWD.search(text):
            return "4WD/AWD", TWOWD.sub("4x4", text)
        return None
    if field == "fuel":
        if claim_value == "gas" and re.search(r"gasoline", text, re.I) and not re.search(r"diesel", text, re.I):
            return "diesel", re.sub(r"gasoline", "diesel", text, flags=re.I)
        if claim_value == "diesel" and re.search(r"diesel", text, re.I) and not re.search(r"gasoline", text, re.I):
            return "gas", re.sub(r"diesel", "gasoline", text, flags=re.I)
        return None
    if field == "mileage":
        for form in (f"{claim_value:,}", str(claim_value)):
            if form in text:
                new = int(claim_value * rng.choice([0.45, 1.8]))
                new_form = f"{new:,}" if "," in form else str(new)
                return new, text.replace(form, new_form)
        return None


rng = random.Random(SEED)
used, out = set(), []
for field in FIELDS:
    cands = []
    for i, r in rows.items():
        text = r["listing"]["description"][:6000]
        t = truth(r["listing"], r["vin"])[field]
        c = G[i]["claims"][field] if G[i]["claims"] else {"value": None}
        if i not in used and verdict(field, c, t) == "supported":
            cands.append(i)
    rng.shuffle(cands)
    made = 0
    for i in cands:
        if made == PER_FIELD:
            break
        r = rows[i]
        res = plant(field, G[i]["claims"][field]["value"], r["listing"]["description"][:6000], rng)
        if not res:
            continue
        new_value, new_text = res
        used.add(i)
        made += 1
        listing = {**r["listing"], "description": new_text}
        out.append({"id": f"plant-{i}-{field}", "source_id": i, "field": field,
                    "original": G[i]["claims"][field]["value"], "planted": new_value,
                    "listing": listing, "vin": r["vin"]})
    print(field, "planted", made, "of", len(cands), "candidates")
with open(ROOT / "data" / "planted.jsonl", "w") as f:
    for o in out:
        f.write(json.dumps(o) + "\n")
print("total", len(out))
