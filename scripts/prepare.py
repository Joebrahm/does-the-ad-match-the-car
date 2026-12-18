"""Sample listings from data/cars.zip, scrub them, decode VINs, write dev and test sets."""
import csv, io, json, random, re, urllib.parse, urllib.request, zipfile
from pathlib import Path
from common import scrub

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
N_DEV, N_TEST, SEED = 100, 600, 365
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
VALUES = dict(zip("0123456789ABCDEFGHJKLMNPRSTUVWXYZ",
                  [0,1,2,3,4,5,6,7,8,9,1,2,3,4,5,6,7,8,1,2,3,4,5,7,9,2,3,4,5,6,7,8,9]))
WEIGHTS = [8,7,6,5,4,3,2,10,0,9,8,7,6,5,4,3,2]
KEEP = ("year", "manufacturer", "model", "odometer", "price", "seller_type", "state")


def checksum_ok(v):
    r = sum(VALUES[c] * w for c, w in zip(v, WEIGHTS)) % 11
    return v[8] == ("X" if r == 10 else str(r))


def main(stats_only=False):
    csv.field_size_limit(10**9)
    by_vin, seen_text = {}, set()
    stats = {"n_rows": 0, "n_vin_valid_desc": 0}
    first_seen = set()
    with zipfile.ZipFile(DATA / "cars.zip") as z, z.open("vehicles.csv") as raw:
        for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace")):
            stats["n_rows"] += 1
            vin = row["VIN"].strip().upper()
            desc = row["description"]
            if len(desc) > 200 and VIN_RE.match(vin) and checksum_ok(vin):
                stats["n_vin_valid_desc"] += 1
                first_seen.add(vin)
            if vin in by_vin or len(desc) <= 200 or not VIN_RE.match(vin) or not checksum_ok(vin):
                continue
            key = re.sub(r"[^a-z]", "", desc.lower())[:300]
            if key in seen_text:
                continue
            seen_text.add(key)
            by_vin[vin] = {**{k: row[k] for k in KEEP}, "description": scrub(desc), "vin": vin}
    stats.update(n_unique_vin=len(first_seen), n_eligible=len(by_vin), n_dev=N_DEV, n_test=N_TEST)
    (DATA / "prepare_stats.json").write_text(json.dumps(stats))
    print("eligible unique VINs:", stats)
    if stats_only:
        return
    sample = random.Random(SEED).sample(sorted(by_vin), N_DEV + N_TEST)
    decoded = {}
    for i in range(0, len(sample), 50):
        body = urllib.parse.urlencode({"format": "json", "data": ";".join(sample[i:i + 50])}).encode()
        url = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVINValuesBatch/"
        for r in json.load(urllib.request.urlopen(url, body, timeout=90))["Results"]:
            decoded[r["VIN"].upper()] = {k: v for k, v in r.items() if v}
    for name, vins in (("dev", sample[:N_DEV]), ("test", sample[N_DEV:])):
        with open(DATA / f"{name}.jsonl", "w") as f:
            for i, v in enumerate(vins):
                f.write(json.dumps({"id": f"{name}-{i:04d}", "listing": by_vin[v],
                                    "vin": decoded.get(v, {})}) + "\n")
        print(name, len(vins), "decoded:", sum(v in decoded for v in vins))


if __name__ == "__main__":
    import sys
    main(stats_only="--stats-only" in sys.argv)
