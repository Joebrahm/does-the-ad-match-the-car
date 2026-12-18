"""How often do the listing's structured fields disagree with the VIN decode? (500-listing sample)"""
import json
from pathlib import Path
from common import agrees, truth

ROOT = Path(__file__).resolve().parents[1]
S = json.load(open(ROOT / "data" / "sample500.json"))
c = {k: [0, 0] for k in ("year", "drivetrain", "cylinders", "fuel")}
for v, o in S.items():
    l, d = o["listing"], o["vin"] or {}
    t = truth({"odometer": "0"}, d)
    pairs = {"year": (l["year"].split(".")[0], d.get("ModelYear", "")),
             "cylinders": (l["cylinders"].split()[0] if l["cylinders"] else "", str(t["cylinders"] or "")),
             "fuel": (l["fuel"] if l["fuel"] in ("gas", "diesel", "hybrid", "electric") else "", t["fuel"] or ""),
             "drivetrain": ({"4wd": "4WD/AWD", "fwd": "2WD", "rwd": "2WD"}.get(l["drive"], ""), t["drivetrain"] or "")}
    for k, (a, b) in pairs.items():
        if a and b:
            c[k][1] += 1
            c[k][0] += not agrees("fuel" if k == "fuel" else k, a, b)
out = {k: {"mismatch": m, "comparable": n} for k, (m, n) in c.items()}
(ROOT / "results").mkdir(exist_ok=True)
json.dump(out, open(ROOT / "results" / "form_fields.json", "w"))
print(out)
