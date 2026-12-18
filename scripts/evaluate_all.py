"""Compute every number, table and figure input for the report from saved outputs.
Writes results/results.json. Needs data/test.jsonl, data/labels.json and outputs/*.jsonl."""
import json, math, collections, os, statistics, sys
from pathlib import Path
from common import FIELDS, agrees, gate, keyword_extract, keyword_extract_repaired, leftover, truth, verdict

ROOT = Path(__file__).resolve().parents[1]
O = ROOT / "outputs"
MODELS = {"qwen": "qwen3.8-27b", "gemma": "gemma4-26b-a4b-it-qat"}
EMPTY = {"value": None, "evidence": ""}
load = lambda p: {o["id"]: o for o in map(json.loads, Path(p).open())}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def claim_of(model_out, i, f):
    c = (model_out[i]["claims"] or {}).get(f) or EMPTY
    return {"value": c.get("value"), "evidence": c.get("evidence") or ""}


def parse_label(f, raw):
    raw = str(raw).strip()
    if raw == "none":
        return None
    return int(raw.lower().replace(",", "").replace("k", "000")) if f in ("cylinders", "mileage") else raw


def main():
    rows = load(ROOT / "data" / "test.jsonl")
    out = {m: load(O / f"test__{n}.jsonl") for m, n in MODELS.items()}
    labels = json.load(open(ROOT / "data" / "labels.json"))
    if os.environ.get("PARTIAL"):  # test the pipeline while a run is unfinished; never use for the paper
        rows = {i: r for i, r in rows.items() if all(i in o for o in out.values())}
        labels = {i: v for i, v in labels.items() if i in rows}
    else:
        assert all(len(v) == len(rows) for v in out.values()), "model runs unfinished"
    R = {"n_test": len(rows), "n_labeled": len(labels)}
    rules = {i: keyword_extract(r["listing"]["description"][:6000]) for i, r in rows.items()}
    claims = {"rules": {i: {f: rules[i][f] for f in FIELDS} for i in rows},
              "qwen": {i: {f: claim_of(out["qwen"], i, f) for f in FIELDS} for i in rows},
              "gemma": {i: {f: claim_of(out["gemma"], i, f) for f in FIELDS} for i in rows}}
    json.dump(claims, open(ROOT / "results" / "claims.json", "w"))
    T = {i: truth(r["listing"], r["vin"]) for i, r in rows.items()}
    text = {i: r["listing"]["description"][:6000] for i, r in rows.items()}

    # gate: qwen is primary, gemma is the checker
    status = {"rules": {}, "qwen": {}, "gemma": {}, "gate": {}}
    for i in rows:
        for f in FIELDS:
            for m in ("rules", "qwen", "gemma"):
                status[m][i, f] = verdict(f, claims[m][i][f], T[i][f])
            status["gate"][i, f] = gate(f, claims["qwen"][i][f], claims["gemma"][i][f], T[i][f], text[i])

    # A. extraction vs hand labels
    def extraction_scores(labels):
      ext = {}
      for m in ("rules", "qwen", "gemma"):
          per = {}
          for f in FIELDS + ("all",):
              c = collections.Counter()
              for i, lab in labels.items():
                  for ff in (FIELDS if f == "all" else (f,)):
                      if lab[ff] == "unsure":
                          continue
                      t, g = parse_label(ff, lab[ff]), claims[m][i][ff]["value"]
                      c["labeled"] += t is not None
                      c["claimed"] += g is not None
                      if t is not None and g is not None and agrees(ff, g, t):
                          c["correct"] += 1
                      elif t is not None and g is not None:
                          c["wrong"] += 1
                      elif g is not None:
                          c["false"] += 1
                      elif t is not None:
                          c["missed"] += 1
              p, r = c["correct"] / max(c["claimed"], 1), c["correct"] / max(c["labeled"], 1)
              per[f] = {**c, "precision": p, "recall": r,
                        "p_ci": wilson(c["correct"], c["claimed"]), "r_ci": wilson(c["correct"], c["labeled"])}
          ext[m] = per
      return ext

    ext = extraction_scores(labels)
    R["extraction"] = ext
    audit_path = ROOT / "data" / "label_audit_proposed.json"
    if audit_path.exists():
        alt = {i: dict(v) for i, v in labels.items()}
        for key, d in json.load(open(audit_path)).items():
            i, f = key.split("|")
            if i in alt:
                alt[i][f] = d["proposed"]
        R["extraction_audit"] = extraction_scores(alt)
        R["audit_n"] = sum(k.split("|")[0] in labels for k in json.load(open(audit_path)))

    # B. full test set
    full = {}
    for m in ("rules", "qwen", "gemma", "gate"):
        d = collections.Counter(v for v in status[m].values())
        full[m] = dict(d)
        full[m]["by_field_contradicted"] = {f: sum(1 for (i, ff), v in status[m].items() if ff == f and v == "contradicted") for f in FIELDS}
    R["full_test"] = full
    R["agreement"] = {f: {"both_claim": 0, "same": 0, "one_only": 0, "differ": 0} for f in FIELDS}
    for i in rows:
        for f in FIELDS:
            a, b = claims["qwen"][i][f]["value"], claims["gemma"][i][f]["value"]
            s = R["agreement"][f]
            if a is not None and b is not None:
                s["both_claim"] += 1
                s["same" if agrees(f, a, b) else "differ"] += 1
            elif a is not None or b is not None:
                s["one_only"] += 1
    R["seconds_median"] = {m: statistics.median(o["seconds"] for o in out[m].values()) for m in out}
    R["seconds_mean"] = {m: statistics.mean(o["seconds"] for o in out[m].values()) for m in out}
    R["model_errors"] = {m: sum(bool(o["error"]) for o in out[m].values()) for m in out}

    # gate quality on labeled listings: when the gate auto-decides "supported", is the extraction right?
    g = collections.Counter()
    for i, lab in labels.items():
        for f in FIELDS:
            if lab[f] == "unsure":
                continue
            s = status["gate"][i, f]
            t = parse_label(f, lab[f])
            c = claims["qwen"][i][f]["value"]
            if s in ("supported", "contradicted"):
                g["auto"] += 1
                g["auto_correct"] += (t is not None and c is not None and agrees(f, c, t))
            elif s == "manual":
                g["manual"] += 1
            else:
                g["none"] += 1
                g["none_but_labeled"] += t is not None
    R["gate_on_labeled"] = dict(g)

    # C. planted errors
    p_path = O / "planted__qwen3.8-27b.jsonl"
    pl_all = load(ROOT / "data" / "planted.jsonl")
    clean = {k: p for k, p in pl_all.items()
             if not leftover(p["field"], p["original"], p["listing"]["description"][:6000])}

    def planted_scores(pl_rows):
      planted = {}
      for m, name in (("rules", None), ("gemma", MODELS["gemma"]), ("qwen", MODELS["qwen"])):
          po = load(O / f"planted__{name}.jsonl") if name and (O / f"planted__{name}.jsonl").exists() else None
          if name and (po is None or len(po) < len(pl_all)):
              continue
          for key in ("ungated", "gate"):
              if key == "gate" and m != "qwen":
                  continue
              per = {f: collections.Counter() for f in FIELDS}
              for pid, p in pl_rows.items():
                  f = p["field"]
                  tv = truth(p["listing"], p["vin"])[f]
                  if m == "rules":
                      c = keyword_extract(p["listing"]["description"][:6000])[f]
                  else:
                      c = claim_of(po, pid, f)
                  if key == "gate":
                      gm = claim_of(load(O / f"planted__{MODELS['gemma']}.jsonl"), pid, f)
                      s = gate(f, c, gm, tv, p["listing"]["description"][:6000])
                  else:
                      s = verdict(f, c, tv)
                  per[f]["n"] += 1
                  per[f][s] += 1
              planted[f"{m}" if key == "ungated" else "gate"] = {f: dict(c) for f, c in per.items()}
      return planted

    R["planted"] = planted_scores(clean)
    R["planted_all"] = planted_scores(pl_all)
    R["planted_n"] = {"all": len(pl_all), "clean": len(clean),
                      "by_field": {f: sum(p["field"] == f for p in clean.values()) for f in FIELDS}}

    # C2. post-hoc sensitivity: keyword rules with a repaired mileage pattern
    rep = collections.Counter()
    for i, lab in labels.items():
        got = keyword_extract_repaired(text[i])
        for f in FIELDS:
            if lab[f] == "unsure":
                continue
            t, g_ = parse_label(f, lab[f]), got[f]["value"]
            ok = t is not None and g_ is not None and agrees(f, g_, t)
            for key in (("all",) if f != "mileage" else ("all", "mileage")):
                rep[key + "_labeled"] += t is not None
                rep[key + "_claimed"] += g_ is not None
                rep[key + "_correct"] += ok
    caught = sum(verdict(p["field"], keyword_extract_repaired(p["listing"]["description"][:6000])[p["field"]],
                         truth(p["listing"], p["vin"])[p["field"]]) == "contradicted" for p in clean.values())
    conflicts = sum(verdict(f, keyword_extract_repaired(text[i])[f], T[i][f]) == "contradicted" for i in rows for f in FIELDS)
    R["rules_repaired"] = {**rep, "planted_caught": caught, "planted_n": len(clean), "conflicts": conflicts}

    # C3. mechanical check on alerts: does the same ad also state the value on the record?
    also = {}
    for m in ("rules", "qwen", "gemma", "gate"):
        keys = [(i, f) for (i, f), v in status[m].items() if v == "contradicted"]
        also[m] = {"alerts": len(keys), "also_states_record": sum(leftover(f, T[i][f], text[i]) for i, f in keys)}
    R["also_states_record"] = also

    # D. mining by seller type, price band, vehicle age (gemma claims, ungated alerts from both models)
    def price_band(p):
        try:
            p = float(p)
        except ValueError:
            return None
        return "<5k" if p < 5000 else "5-15k" if p < 15000 else "15-30k" if p < 30000 else "30k+"

    def age_band(y):
        try:
            a = 2026 - int(float(y))
        except ValueError:
            return None
        return "0-3y" if a <= 3 else "4-8y" if a <= 8 else "9-15y" if a <= 15 else "16y+"

    mining = {}
    for dim, fn in (("seller_type", lambda l: l["seller_type"] or None),
                    ("price", lambda l: price_band(l["price"])),
                    ("age", lambda l: age_band(l["year"]))):
        tab = collections.defaultdict(lambda: collections.Counter())
        for i, r in rows.items():
            k = fn(r["listing"])
            if k is None:
                continue
            tab[k]["listings"] += 1
            tab[k]["claims"] += sum(claims["qwen"][i][f]["value"] is not None for f in FIELDS)
            tab[k]["alerts_any"] += any(status["qwen"][i, f] == "contradicted" or status["gemma"][i, f] == "contradicted" for f in FIELDS)
            tab[k]["manual_any"] += any(status["gate"][i, f] == "manual" for f in FIELDS)
            tab[k]["mileage_claim"] += claims["qwen"][i]["mileage"]["value"] is not None
            tab[k]["median_len"] += 0
        for k, c in tab.items():
            lens = sorted(len(text[i]) for i, r in rows.items() if fn(r["listing"]) == k)
            c["median_len"] = lens[len(lens) // 2]
        mining[dim] = {k: dict(c) for k, c in sorted(tab.items())}
    R["mining"] = mining
    R["claims_per_listing"] = {m: sum(claims[m][i][f]["value"] is not None for i in rows for f in FIELDS) / len(rows) for m in claims}
    R["truth_missing"] = {f: sum(T[i][f] is None for i in rows) for f in FIELDS}

    json.dump(R, open(ROOT / "results" / "results.json", "w"), indent=1, default=str)
    json.dump({f"{i}|{f}": v for m in status for (i, f), v in status[m].items()} and
              {m: {f"{i}|{f}": v for (i, f), v in status[m].items()} for m in status},
              open(ROOT / "results" / "statuses.json", "w"))
    print(json.dumps({k: R[k] for k in ("full_test", "agreement", "gate_on_labeled", "planted")}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
