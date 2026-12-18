"""Blind labeling sheet: 50 random test listings, no VIN data and no model output."""
import json, random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(l) for l in (ROOT / "data" / "test.jsonl").open()]
picked = random.Random(365).sample(rows, 50)
items = [{"id": r["id"], "text": r["listing"]["description"][:6000]} for r in picked]
blob = json.dumps(items).replace("<", "\\u003c")

PAGE = """<!doctype html><meta charset="utf-8"><title>Label listings</title>
<style>body{font:15px/1.5 system-ui;margin:0;display:grid;grid-template-columns:1fr 340px;height:100vh}
#text{white-space:pre-wrap;overflow:auto;padding:24px}#side{overflow:auto;padding:16px;border-left:1px solid #ccc}
fieldset{margin:0 0 10px}label{margin-right:8px;white-space:nowrap}button{font:inherit;padding:6px 12px}</style>
<div id="text"></div><div id="side"><p id="progress"></p><p>What does the ad claim about <b>this car</b>?
Only what the words say. Do not guess from the model name or engine size. Comparisons, keyword lists and
miles on a new part do not count. Unsure means a person could not tell.</p><div id="form"></div>
<button id="prev">Back</button> <button id="next">Next</button> <button id="save">Download labels</button></div>
<script>
const items=ITEMS, fields={cylinders:["none","3","4","5","6","8","10","unsure"],
drivetrain:["none","4WD/AWD","2WD","unsure"],fuel:["none","gas","diesel","hybrid","electric","unsure"],mileage:null};
let labels={};try{labels=JSON.parse(localStorage.b365||"{}")}catch(e){}
let i=0;
const complete=it=>Object.keys(fields).every(f=>(labels[it.id]||{})[f]);
function set(f,v){const id=items[i].id;(labels[id]=labels[id]||{})[f]=v;localStorage.b365=JSON.stringify(labels);count()}
function count(){progress.textContent="Listing "+(i+1)+" of "+items.length+" | finished: "+items.filter(complete).length}
function show(){const it=items[i],have=labels[it.id]||{};text.textContent=it.text;text.scrollTop=0;form.innerHTML="";
 for(const [f,opts] of Object.entries(fields)){const s=document.createElement("fieldset");
  s.innerHTML="<legend>"+f+"</legend>";
  if(opts){for(const o of opts){const l=document.createElement("label"),r=document.createElement("input");
    r.type="radio";r.name=f;r.checked=have[f]===o;r.onchange=()=>set(f,o);l.append(r," "+o);s.append(l," ")}}
  else{const t=document.createElement("input");t.value=have[f]||"";t.placeholder="number, none or unsure";
    t.oninput=()=>set(f,t.value.trim());const n=document.createElement("button");n.textContent="none";
    n.onclick=()=>{t.value="none";set(f,"none")};s.append(t," ",n)}
  form.append(s)}count()}
prev.onclick=()=>{i=Math.max(0,i-1);show()};next.onclick=()=>{i=Math.min(items.length-1,i+1);show()};
save.onclick=()=>{const a=document.createElement("a");
 a.href=URL.createObjectURL(new Blob([JSON.stringify(labels,null,1)],{type:"application/json"}));
 a.download="labels.json";a.click()};
show();
</script>"""
(ROOT / "data" / "labeling.html").write_text(PAGE.replace("ITEMS", blob))
print("items:", len(items))
