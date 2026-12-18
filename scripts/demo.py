"""Local demo. Paste a listing and VIN, get each claim checked against the federal VIN decode.
Run: python3 scripts/demo.py   then open http://127.0.0.1:8365
Needs Ollama running with the models named below. Nothing leaves this computer except the VIN,
which is sent to the U.S. NHTSA vPIC service."""
import json, re, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from common import FIELDS, gate, scrub, truth, verdict
from extract import ask

import utils.transport
import utils.session
FAST, STRONG = "gemma4:26b-a4b-it-qat", "qwen3.8:27b"
VIN_RE = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")

PAGE = """<!doctype html><meta charset=utf-8><title>Listing check</title>
<style>body{font:16px/1.5 system-ui;max-width:900px;margin:2em auto;padding:0 1em}
textarea{width:100%;height:220px}input[type=text]{width:260px;font:inherit}
table{border-collapse:collapse;width:100%;margin-top:1em}td,th{border:1px solid #ccc;padding:6px;text-align:left}
.contradicted{background:#fcc}.supported{background:#cfc}.manual{background:#ffd}.none{color:#888}</style>
<h2>Does the ad match the car?</h2>
<p>Paste the ad text and the VIN. Phone numbers and emails are removed before any model sees the text.</p>
<textarea id=ad></textarea><p>VIN <input type=text id=vin maxlength=17> Odometer (optional) <input type=text id=odo size=9>
<label><input type=checkbox id=both checked> second model checks the first (slower)</label>
<button id=go>Check</button> <span id=msg></span></p><div id=out></div>
<script>
go.onclick=async()=>{msg.textContent="working...";out.textContent="";
 const r=await fetch("/check",{method:"POST",body:JSON.stringify({ad:ad.value,vin:vin.value,odo:odo.value,both:both.checked})});
 const d=await r.json();msg.textContent=d.error||"";if(d.error)return;
 const h=document.createElement("p");h.textContent="Official record: "+d.car;out.append(h);
 const t=document.createElement("table");t.innerHTML="<tr><th>Claim</th><th>Ad says</th><th>Quote</th><th>Record says</th><th>Result</th></tr>";
 for(const x of d.rows){const tr=t.insertRow();tr.className=x.status;
  for(const v of [x.field,x.value??"nothing",x.evidence,x.truth??"unknown",x.label]){tr.insertCell().textContent=v}}
 out.append(t)};
</script>"""
LABEL = {"contradicted": "CONFLICT: ad and record disagree", "supported": "matches the record",
         "manual": "check by hand", "none": "no claim made"}


def decode(vin):
    body = urllib.parse.urlencode({"format": "json", "data": vin}).encode()
    url = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVINValuesBatch/"
    res = json.load(urllib.request.urlopen(url, body, timeout=60))["Results"][0]
    return {k: v for k, v in res.items() if v}


def check(ad, vin, both, odo=""):
    vin = vin.strip().upper()
    if not VIN_RE.match(vin):
        return {"error": "VIN must be 17 letters and digits (no I, O or Q)."}
    ad = scrub(ad)[:6000]
    rec = decode(vin)
    t = truth({"odometer": re.sub(r"[^\d.]", "", odo) or "0"}, rec)
    first = json.loads(ask(STRONG if both else FAST, ad))
    second = json.loads(ask(FAST, ad)) if both else first
    rows = []
    for f in FIELDS:
        c = first[f]
        status = gate(f, c, second[f], t[f], ad) if both else verdict(f, c, t[f])
        rows.append({"field": f, "value": c["value"], "evidence": c["evidence"], "truth": t[f],
                     "status": status, "label": LABEL[status]})
    car = " ".join(rec.get(k, "") for k in ("ModelYear", "Make", "Model", "Trim"))
    return {"car": car or "VIN not found", "rows": rows}


class H(BaseHTTPRequestHandler):
    def _send(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Security-Policy", "default-src 'self' 'unsafe-inline'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(PAGE.encode(), "text/html; charset=utf-8")

    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        try:
            out = check(d["ad"], d["vin"], d.get("both", False), d.get("odo", ""))
        except Exception as e:
            out = {"error": f"{type(e).__name__}: {e}"}
        self._send(json.dumps(out).encode(), "application/json")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("http://127.0.0.1:8365")
    HTTPServer(("127.0.0.1", 8365), H).serve_forever()
