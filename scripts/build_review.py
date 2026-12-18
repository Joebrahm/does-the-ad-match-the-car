"""Batch 2 review sheet: every alert raised by any method on the 600 test listings.
The method that raised an alert is hidden. Run evaluate_all.py first."""
import json, random
from pathlib import Path
from common import FIELDS, truth

ROOT = Path(__file__).resolve().parents[1]
rows = {o["id"]: o for o in map(json.loads, (ROOT / "data" / "test.jsonl").open())}
from common import keyword_extract, verdict
O = ROOT / "outputs"
MODELS = {"qwen": "qwen3.8-27b", "gemma": "gemma4-26b-a4b-it-qat"}
EMPTY = {"value": None, "evidence": ""}
out = {m: {o["id"]: o for o in map(json.loads, (O / f"test__{n}.jsonl").open())} for m, n in MODELS.items()}
claims = {"rules": {i: keyword_extract(r["listing"]["description"][:6000]) for i, r in rows.items()}}
for m in MODELS:  # models that have not finished a listing simply contribute no alert for it
    claims[m] = {i: {f: ((out[m][i]["claims"] or {}).get(f) or EMPTY) for f in FIELDS} for i in out[m]}
status = {m: {f"{i}|{f}": verdict(f, c[i][f], truth(rows[i]["listing"], rows[i]["vin"])[f])
              for i in c for f in FIELDS} for m, c in claims.items()}
print("listings covered:", {m: len(c) for m, c in claims.items()})
items = []
for i, r in rows.items():
    t = truth(r["listing"], r["vin"])
    for f in FIELDS:
        raised = [m for m in ("rules", "qwen", "gemma") if status[m].get(f"{i}|{f}") == "contradicted"]
        if not raised:
            continue
        quotes = []
        for m in raised:
            c = claims[m][i][f]
            if (c["value"], c["evidence"]) not in [(q["value"], q["evidence"]) for q in quotes]:
                quotes.append({"value": c["value"], "evidence": c["evidence"][:300]})
        v = r["vin"]
        items.append({"key": f"{i}|{f}", "field": f, "quotes": quotes, "record": t[f],
                      "car": " ".join(v.get(k, "") for k in ("ModelYear", "Make", "Model", "Trim")),
                      "engine": " ".join(v.get(k, "") for k in ("DisplacementL", "EngineCylinders", "EngineConfiguration", "FuelTypePrimary", "DriveType")),
                      "listed": " ".join(r["listing"][k] for k in ("year", "manufacturer", "model")),
                      "odometer": r["listing"]["odometer"], "text": r["listing"]["description"][:6000]})
random.Random(365).shuffle(items)
(ROOT / "data" / "review_items.json").write_text(json.dumps(items))
blob = json.dumps(items).replace("<", "\\u003c")
PAGE = """<!doctype html><meta charset="utf-8"><title>Review alerts</title>
<style>body{font:15px/1.5 system-ui;margin:0;display:grid;grid-template-columns:1fr 380px;height:100vh}
#text{white-space:pre-wrap;overflow:auto;padding:24px}#side{overflow:auto;padding:16px;border-left:1px solid #ccc}
.q{background:#ffd;padding:4px 8px;margin:4px 0}label{display:block;margin:6px 0}button{font:inherit;padding:6px 12px}</style>
<div id="text"></div><div id="side"><p id="progress"></p><div id="info"></div><div id="form"></div>
<button id="prev">Back</button> <button id="next">Next</button> <button id="save">Download labels</button></div>
<script>
const items=ITEMS, opts=[["real","Real conflict: the ad says this about this car and the car is different"],
["ad_right","The ad is right: the official record or my comparison is wrong"],
["not_claim","Not a claim about this car (model or rule misread the text)"],["unsure","Cannot tell"]];
let labels={};try{labels=JSON.parse(localStorage.b365review||"{}")}catch(e){}let i=0;
function count(){progress.textContent="Alert "+(i+1)+" of "+items.length+" | finished: "+Object.keys(labels).length}
function show(){const it=items[i];text.textContent=it.text;text.scrollTop=0;info.innerHTML="";
 const add=(t,c)=>{const d=document.createElement("div");d.textContent=t;if(c)d.className=c;info.append(d)};
 add("Question: "+it.field);add("Listing says: "+it.listed+" | odometer "+it.odometer);
 add("Official record: "+it.car);add("Record details: "+it.engine);add("Record value for "+it.field+": "+(it.record??"unknown"));
 for(const q of it.quotes)add("Claim read as "+JSON.stringify(q.value)+" from: "+q.evidence,"q");
 form.innerHTML="";for(const [k,l] of opts){const lb=document.createElement("label"),r=document.createElement("input");
  r.type="radio";r.name="a";r.checked=labels[it.key]===k;r.onchange=()=>{labels[it.key]=k;localStorage.b365review=JSON.stringify(labels);count()};
  lb.append(r," "+l);form.append(lb)}count()}
prev.onclick=()=>{i=Math.max(0,i-1);show()};next.onclick=()=>{i=Math.min(items.length-1,i+1);show()};
save.onclick=()=>{const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([JSON.stringify(labels,null,1)],{type:"application/json"}));a.download="review_labels.json";a.click()};
show();
</script>"""
(ROOT / "data" / "review.html").write_text(PAGE.replace("ITEMS", blob))
print("alerts to review:", len(items))
