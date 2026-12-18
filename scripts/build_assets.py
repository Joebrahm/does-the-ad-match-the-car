"""Turn results/*.json into LaTeX macros, tables and figures for the paper. No numbers are typed by hand.
Set DRAFT=1 to render missing review results as 'n/a' (never for the final build)."""
import json, os
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from common import FIELDS
from evaluate_all import wilson

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
R = json.load(open(ROOT / "results" / "results.json"))
PS = json.load(open(ROOT / "data" / "prepare_stats.json"))
FF = json.load(open(ROOT / "results" / "form_fields.json"))
DRAFT = bool(os.environ.get("DRAFT"))
NAMES = {"rules": "Keyword rules", "qwen": "Qwen 3.8", "gemma": "Gemma 4", "gate": "Gated (Qwen 3.8+Gemma 4)"}
FNAMES = {"cylinders": "Cylinders", "drivetrain": "Drivetrain", "fuel": "Fuel", "mileage": "Mileage", "all": "All fields"}
macros = {}


def num(x):
    return f"{x:,}".replace(",", "{,}")


def pct(x, d=1):
    return f"{100 * x:.{d}f}\\%"


def two(x):
    return f"{x:.2f}"


def ci(t, d=2):
    return f"[{t[0]:.{d}f}, {t[1]:.{d}f}]"


HEAD = {
    "extraction.tex": ("lcccccc", r" & \multicolumn{2}{c}{Rules} & \multicolumn{2}{c}{Qwen 3.8} & \multicolumn{2}{c}{Gemma 4}\\" + "\n" + r"Field & P & R & P & R & P & R\\"),
    "alerts.tex": ("lcccc", r"Field & Record missing & Rules & Qwen 3.8 & Gemma 4\\"),
    "planted.tex": ("lcccccccc", r"Method & Cyl. & Drive & Fuel & Miles & All & Review & Not read & Accepted\\"),
    "timing.tex": ("lccc", r"Model & Median s & Mean s & Test failures\\"),
    "mining_seller.tex": ("lccccc", r"Seller & Listings & Claims/ad & Mileage claim & Needs review & Alert\\"),
    "mining_price.tex": ("lcccc", r"Price & Listings & Claims/ad & Needs review & Alert\\"),
    "mining_age.tex": ("lcccc", r"Age & Listings & Claims/ad & Needs review & Alert\\"),
    "review.tex": ("lcccccccc", r"Method & Alerts & Real & Ad right & Misread & Unclear & Precision & Pooled recall\\"),
}


def write(name, text):
    (PAPER / "tables").mkdir(parents=True, exist_ok=True)
    spec, head = HEAD[name]
    # pad the column spec for review (7 data columns + label)
    if name == "review.tex":
        spec = "lccccccc"
    (PAPER / "tables" / name).write_text(
        "\\begin{tabular}{" + spec + "}\n\\toprule\n" + head + "\n\\midrule\n" + text + "\\bottomrule\n\\end{tabular}\n")


# ---------- macros
for k in ("n_rows", "n_vin_valid_desc", "n_unique_vin", "n_eligible", "n_dev", "n_test"):
    macros[k] = num(PS[k])
macros["n_labeled"] = str(R["n_labeled"])
n_pl = sum(v["n"] for v in R["planted"]["gemma"].values()) if "gemma" in R["planted"] else 0
macros["n_planted"] = str(n_pl)
macros["n_planted_all"] = str(R["planted_n"]["all"])
macros["n_planted_removed"] = str(R["planted_n"]["all"] - R["planted_n"]["clean"])
for m, d in R["planted_all"].items():
    macros[f"plall_{m}_caught"] = str(sum(d[f].get("contradicted", 0) for f in FIELDS))
    macros[f"plall_{m}_accepted"] = str(sum(d[f].get("supported", 0) for f in FIELDS))
for f, v in FF.items():
    macros[f"form_{f}_mis"] = str(v["mismatch"])
    macros[f"form_{f}_n"] = str(v["comparable"])
for m in ("rules", "qwen", "gemma"):
    for f in FIELDS + ("all",):
        e = R["extraction"][m][f]
        macros[f"ext_{m}_{f}_p"] = two(e["precision"])
        macros[f"ext_{m}_{f}_r"] = two(e["recall"])
    macros[f"ext_{m}_claimed"] = str(R["extraction"][m]["all"]["claimed"])
    macros[f"ext_{m}_correct"] = str(R["extraction"][m]["all"]["correct"])
for f in FIELDS:
    macros[f"truth_miss_{f}"] = str(R["truth_missing"][f])
if "extraction_audit" in R:
    for m in ("rules", "qwen", "gemma"):
        macros[f"aud_{m}_p"] = two(R["extraction_audit"][m]["all"]["precision"])
        macros[f"aud_{m}_r"] = two(R["extraction_audit"][m]["all"]["recall"])
    macros["aud_n"] = str(R["audit_n"])
_bf = R["full_test"]["rules"]["by_field_contradicted"]
macros["rules_fm_share"] = pct((_bf["fuel"] + _bf["mileage"]) / sum(_bf.values()), 0)
macros["n_label_claims"] = str(R["extraction"]["rules"]["all"]["labeled"])
for m in ("rules", "qwen", "gemma", "gate"):
    d = R["full_test"][m]
    for s in ("contradicted", "supported", "manual", "none"):
        macros[f"full_{m}_{s}"] = str(d.get(s, 0))
for m in ("qwen", "gemma"):
    macros[f"sec_median_{m}"] = f"{R['seconds_median'][m]:.1f}"
    macros[f"sec_mean_{m}"] = f"{R['seconds_mean'][m]:.1f}"
    macros[f"err_{m}"] = str(R["model_errors"][m])
g = R["gate_on_labeled"]
macros["gate_auto"], macros["gate_auto_correct"] = str(g["auto"]), str(g["auto_correct"])
macros["gate_manual"], macros["gate_none_missed"] = str(g["manual"]), str(g["none_but_labeled"])
ag = R["agreement"]
macros["agree_same"] = str(sum(v["same"] for v in ag.values()))
macros["agree_both"] = str(sum(v["both_claim"] for v in ag.values()))
macros["agree_differ"] = str(sum(v["differ"] for v in ag.values()))
macros["agree_one_only"] = str(sum(v["one_only"] for v in ag.values()))

pl = R["planted"]
gd = R["full_test"]["gate"]
n_claims_gate = gd.get("supported", 0) + gd.get("manual", 0) + gd.get("contradicted", 0)
macros["gate_manual_share"] = pct(gd.get("manual", 0) / n_claims_gate)
macros["gate_claims"] = num(n_claims_gate)
macros["gate_auto_acc"] = pct(g["auto_correct"] / g["auto"])
lo, hi = wilson(g["auto_correct"], g["auto"])
macros["gate_auto_ci"] = f"{100 * lo:.1f}--{100 * hi:.1f}\\%"
macros["qwen_claims_total"] = num(sum(R["full_test"]["qwen"].get(k, 0) for k in ("supported", "manual", "contradicted")))
macros["gemma_claims_total"] = num(sum(R["full_test"]["gemma"].get(k, 0) for k in ("supported", "manual", "contradicted")))
macros["rules_claims_total"] = num(sum(R["full_test"]["rules"].get(k, 0) for k in ("supported", "manual", "contradicted")))
TM = json.load(open(ROOT / "results" / "timing.json"))
macros["ratio_time"] = f"{TM['qwen']['mean'] / TM['gemma']['mean']:.1f}"
macros["timing_n"] = str(TM["qwen"]["n"])
macros["per1000_qwen_min"] = f"{TM['qwen']['mean'] * 1000 / 60:.0f}"
macros["per1000_gemma_min"] = f"{TM['gemma']['mean'] * 1000 / 60:.0f}"
macros["n_claim_slots"] = num(R["n_test"] * 4)
for m, d in pl.items():
    tot = {k: sum(d[f].get(k, 0) for f in FIELDS) for k in ("contradicted", "manual", "none", "supported", "n")}
    for k, v in tot.items():
        macros[f"pl_{m}_{k}"] = str(v)
    macros[f"pl_{m}_pct"] = pct(tot["contradicted"] / tot["n"], 0)
    for f in FIELDS:
        macros[f"pl_{m}_{f}"] = f"{d[f].get('contradicted', 0)}"
    lo, hi = wilson(tot["contradicted"], tot["n"])
    macros[f"pl_{m}_ci"] = f"{100 * lo:.0f}--{100 * hi:.0f}\\%"
for m in ("rules", "qwen", "gemma"):
    for f in FIELDS:
        macros[f"ext_{m}_{f}_n"] = str(R["extraction"][m][f]["claimed"])
for k, f in (("seller", "seller_type"),):
    for name, c in R["mining"][f].items():
        macros[f"mine_{name}_n"] = str(c["listings"])
        macros[f"mine_{name}_claims"] = f"{c['claims'] / c['listings']:.2f}"
        macros[f"mine_{name}_len"] = num(c["median_len"])
        macros[f"mine_{name}_manual"] = pct(c["manual_any"] / c["listings"], 0)
macros["alert_listings"] = str(sum(c["alerts_any"] for c in R["mining"]["seller_type"].values()))

# ---------- tables
rows = []
for f in FIELDS + ("all",):
    cells = [FNAMES[f]]
    for m in ("rules", "qwen", "gemma"):
        e = R["extraction"][m][f]
        cells += [two(e["precision"]), two(e["recall"])]
    rows.append(" & ".join(cells) + r" \\")
    if f == "mileage":
        rows.append(r"\midrule")
write("extraction.tex", "\n".join(rows) + "\n")

rows = []
for f in FIELDS:
    cells = [FNAMES[f], str(R["truth_missing"][f])]
    cells += [str(R["full_test"][m]["by_field_contradicted"][f]) for m in ("rules", "qwen", "gemma")]
    rows.append(" & ".join(cells) + r" \\")
rows.append(r"\midrule")
rows.append(" & ".join(["All fields", "--"] + [str(sum(R["full_test"][m]["by_field_contradicted"].values())) for m in ("rules", "qwen", "gemma")]) + r" \\")
write("alerts.tex", "\n".join(rows) + "\n")

pl = R["planted"]
rows = []
for m in ("rules", "gemma", "qwen", "gate"):
    if m not in pl:
        continue
    cells = [NAMES[m]]
    tot = {"contradicted": 0, "manual": 0, "none": 0, "supported": 0, "n": 0}
    for f in FIELDS:
        c = pl[m][f]
        cells.append(f"{c.get('contradicted', 0)}/{c['n']}")
        for k in tot:
            tot[k] += c.get(k, 0)
    cells += [f"{tot['contradicted']}/{tot['n']}", str(tot["manual"]), str(tot["none"]), str(tot["supported"])]
    rows.append(" & ".join(cells) + r" \\")
write("planted.tex", "\n".join(rows) + "\n")

rows = []
for m in ("qwen", "gemma"):
    rows.append(f"{NAMES[m]} & {TM[m]['median']:.1f} & {TM[m]['mean']:.1f} & {R['model_errors'][m]} \\\\")
write("timing.tex", "\n".join(rows) + "\n")

rows = []
for k, c in R["mining"]["seller_type"].items():
    rows.append(f"{k} & {c['listings']} & {c['claims'] / c['listings']:.2f} & {c['mileage_claim']} & {c['manual_any']} & {c['alerts_any']} \\\\")
write("mining_seller.tex", "\n".join(rows) + "\n")
for dim, name in (("price", "mining_price.tex"), ("age", "mining_age.tex")):
    order = {"price": ["<5k", "5-15k", "15-30k", "30k+"], "age": ["0-3y", "4-8y", "9-15y", "16y+"]}[dim]
    rows = []
    for k in order:
        c = R["mining"][dim].get(k)
        if c:
            rows.append(f"{k.replace('<', '$<$').replace('+', '+')} & {c['listings']} & {c['claims'] / c['listings']:.2f} & {c['manual_any']} & {c['alerts_any']} \\\\")
    write(name, "\n".join(rows) + "\n")

# ---------- review results (needs the author's alert labels)
rev_path = ROOT / "data" / "review_labels.json"
review = None
if rev_path.exists():
    labels = json.load(open(rev_path))
    items = json.load(open(ROOT / "data" / "review_items.json"))
    status = json.load(open(ROOT / "results" / "statuses.json"))
    assert all(it["key"] in labels for it in items), "review labels incomplete"
    review = {}
    real_pool = {it["key"] for it in items if labels[it["key"]] == "real"}
    for m in ("rules", "qwen", "gemma", "gate"):
        raised = [k for k, v in status[m].items() if v == "contradicted" and k in labels]
        c = {x: sum(labels[k] == x for k in raised) for x in ("real", "ad_right", "not_claim", "unsure")}
        judged = len(raised) - c["unsure"]
        review[m] = {"alerts": len(raised), **c, "precision": c["real"] / judged if judged else float("nan"),
                     "pooled_recall": c["real"] / len(real_pool) if real_pool else float("nan"),
                     "p_ci": None}
    review["pool_real"] = len(real_pool)
    review["pool_total"] = len(items)
    json.dump(review, open(ROOT / "results" / "review.json", "w"), indent=1)
    rows = []
    for m in ("rules", "qwen", "gemma", "gate"):
        r = review[m]
        rows.append(f"{NAMES[m]} & {r['alerts']} & {r['real']} & {r['ad_right']} & {r['not_claim']} & {r['unsure']} & {r['precision']:.2f} & {r['pooled_recall']:.2f} \\\\")
    write("review.tex", "\n".join(rows) + "\n")
    macros["pool_real"], macros["pool_total"] = str(len(real_pool)), str(len(items))
    for m in review:
        if m.startswith("pool"):
            continue
        for x in ("alerts", "real", "ad_right", "not_claim", "unsure"):
            macros[f"rev_{m}_{x}"] = str(review[m][x])
        macros[f"rev_{m}_p"] = two(review[m]["precision"])
        macros[f"rev_{m}_r"] = two(review[m]["pooled_recall"])
elif DRAFT:
    write("review.tex", "rules & n/a & n/a & n/a & n/a & n/a & n/a & n/a \\\\\n")
    for m in ("rules", "qwen", "gemma", "gate"):
        for x in ("alerts", "real", "ad_right", "not_claim", "unsure", "p", "r"):
            macros[f"rev_{m}_{x}"] = "n/a"
    macros["pool_real"] = macros["pool_total"] = "n/a"
else:
    print("NOTE: no data/review_labels.json; building the version WITHOUT the alert review")

# ---------- alert corroboration (computed, no human judgement) and review text
status = json.load(open(ROOT / "results" / "statuses.json"))
rule_alerts = [k for k, v in status["rules"].items() if v == "contradicted"]
cor = {"match": 0, "noclaim": 0, "both": 0, "mixed": 0}
for k in rule_alerts:
    pair = (status["qwen"][k], status["gemma"][k])
    cor["match" if pair == ("supported",) * 2 else "noclaim" if pair == ("none",) * 2
        else "both" if pair == ("contradicted",) * 2 else "mixed"] += 1
rp = R["rules_repaired"]
for k in ("all", "mileage"):
    macros[f"rep_{k}_p"] = two(rp[f"{k}_correct"] / rp[f"{k}_claimed"])
    macros[f"rep_{k}_r"] = two(rp[f"{k}_correct"] / rp[f"{k}_labeled"])
macros["rep_planted"] = str(rp["planted_caught"])
macros["rep_planted_pct"] = pct(rp["planted_caught"] / rp["planted_n"], 0)
macros["rep_conflicts"] = str(rp["conflicts"])
for m, d in R["also_states_record"].items():
    macros[f"also_{m}"] = str(d["also_states_record"])
for k, v in cor.items():
    macros[f"cor_{k}"] = str(v)
text = (r"""Of the \RES{full_rules_contradicted} conflicts raised by the keyword rules, both models read a value that matches the record in \RES{cor_match} cases, neither model finds any claim in \RES{cor_noclaim}, both also report a conflict in \RES{cor_both}, and the remaining \RES{cor_mixed} are mixed. The models' reading is not ground truth, but the first two groups are what a misread by the rules looks like.

""")
text += (r"""A second check uses no model and no judgement: whether the ad behind an alert \emph{also} states the value on the record, found with the broad patterns used to filter planted ads. This is true for \RES{also_rules} of the \RES{full_rules_contradicted} rule alerts, \RES{also_qwen} of \RES{full_qwen_contradicted} for Qwen 3.8, \RES{also_gemma} of \RES{full_gemma_contradicted} for Gemma 4 and \RES{also_gate} of \RES{full_gate_contradicted} for the gate. Such an alert reflects either a misreading or an advertisement that contradicts itself, and needs human review before the seller is judged wrong. The patterns are deliberately broad and can match unrelated text, so these counts serve only as a screen.

""")
if review:
    for m in ("rules", "qwen", "gemma", "gate"):
        d = review[m]
        n = d["alerts"] - d["unsure"]
        lo, hi = wilson(d["real"], n)[-2:]
        macros[f"rev_{m}_ci"] = f"{100 * lo:.0f}--{100 * hi:.0f}\\%"
        macros[f"rev_{m}_frac"] = f"{d['real']} of {n}"
    text += (r"""The author then judged all \RES{pool_total} distinct alerts with the raising method hidden (Table~\ref{tab:review}); \RES{pool_real} were real conflicts. Alert precision was \RES{rev_rules_frac} for the rules (\RES{rev_rules_p}, 95\% interval \RES{rev_rules_ci}), \RES{rev_qwen_frac} for Qwen 3.8 (\RES{rev_qwen_p}), \RES{rev_gemma_frac} for Gemma 4 (\RES{rev_gemma_p}) and \RES{rev_gate_frac} for the gate (\RES{rev_gate_p}, \RES{rev_gate_ci}). Of the rule alerts, \RES{rev_rules_not_claim} were not claims about the car at all, mostly dealer keyword lists, warranty mileage and price or stock numbers read as mileage. Pooled recall (the share of all real alerts that a method also raised) was \RES{rev_rules_r} for the rules, \RES{rev_qwen_r} for Qwen 3.8, \RES{rev_gemma_r} for Gemma 4 and \RES{rev_gate_r} for the gate; it cannot count conflicts that no method raised.

None of the \RES{rev_gate_alerts} gate alerts was a misreading. The \RES{rev_gate_ad_right} that were wrong were errors of the record or the comparison, for example a 2.0-liter engine decoded as six cylinders, and a Cummins I6 decoded as eight. With so few real cases, the differences between the two models and the gate are not established; the difference from the rules is large.

\begin{table*}[t]
\caption{Every alert raised on the test set, judged by the author.}
\label{tab:review}
\centering\small
\input{tables/review}
\end{table*}
""")
    method = r"(3) \emph{Alert review:} every conflict raised by any method on the \RES{n_test} test listings was judged by the author with the raising method hidden, as a real conflict, a case where the ad is right and the record or comparison is wrong, a misread of the text, or unclear."
    contrib = "blind hand labels, a planted-error test, and a review of every alert any method raised"
    limit = r"\textbf{Alert judgements.} One person judged each alert and saw the decoded record while doing so."
else:
    text += r"""We did not adjudicate the \RES{full_rules_contradicted} rule alerts and the model alerts by hand, so we report no alert precision on the full test set. RQ2 is therefore answered only in part: the models raise far fewer conflicts, and the corroboration counts above suggest, but do not prove, that many rule conflicts are misreads."""
    method = r"(3) \emph{Alert corroboration:} for each conflict raised by the rules we record what the two models read for the same claim."
    contrib = "blind hand labels, a planted-error test, and a comparison of which alerts each method raises"
    limit = r"\textbf{No alert adjudication.} Conflicts raised on the full test set were not checked by hand, so their precision is unknown."
(PAPER / "review_prose.tex").write_text(text + "\n")
(PAPER / "review_method.tex").write_text(method + "\n")
(PAPER / "review_limit.tex").write_text(limit + "\n")
macros["review_ai"] = " and judged every alert" if review else ""
macros["review_contrib"] = contrib

(PAPER / "macros.tex").write_text(
    "\\newcommand{\\RES}[1]{\\csname res@#1\\endcsname}\n"
    + "".join(f"\\expandafter\\def\\csname res@{k}\\endcsname{{{v}}}\n" for k, v in macros.items()))

# ---------- figures
plt.rcParams.update({"font.size": 7.5, "font.family": "serif", "axes.spines.top": False, "axes.spines.right": False,
                     "axes.linewidth": 0.6, "pdf.fonttype": 42})
COL = {"rules": "#257de0", "gemma": "#f47230", "qwen": "#00b894"}
HATCH = {"rules": "", "gemma": "///", "qwen": "..."}
MARK = {"rules": "o", "gemma": "s", "qwen": "^"}
fig, axes = plt.subplots(1, 2, figsize=(7.1, 2.25), sharey=True)
offs = {"rules": -0.2, "gemma": 0.0, "qwen": 0.2}
for ax, key, title in ((axes[0], "precision", "Precision: of claims made, share correct"),
                       (axes[1], "recall", "Recall: of claims present, share found")):
    for m in ("rules", "gemma", "qwen"):
        xs, ys, lo, hi = [], [], [], []
        for k, f in enumerate(FIELDS + ("all",)):
            e = R["extraction"][m][f]
            c = e["p_ci" if key == "precision" else "r_ci"]
            xs.append(k + offs[m])
            ys.append(e[key])
            lo.append(e[key] - c[0])
            hi.append(c[1] - e[key])
        ax.errorbar(xs, ys, yerr=[lo, hi], fmt=MARK[m], color=COL[m], ecolor=COL[m], elinewidth=1.0, capsize=2,
                    markersize=5, markeredgecolor="white", markeredgewidth=0.5, label=NAMES[m])
    ax.set_xticks(range(5))
    ax.set_xticklabels([FNAMES[f] for f in FIELDS + ("all",)])
    ax.axvline(3.5, color="#bbb", linewidth=0.5)
    ax.set_ylim(0.4, 1.03)
    ax.set_title(title, fontsize=7.5, loc="left")
    ax.grid(axis="y", linewidth=0.3, color="#ddd")
    ax.set_axisbelow(True)
axes[0].set_ylabel("Share (95% Wilson interval)")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="upper center", ncol=3, fontsize=7, frameon=False, bbox_to_anchor=(0.5, 1.02))
fig.tight_layout(pad=0.4, rect=(0, 0, 1, 0.93))
fig.savefig(PAPER / "figures" / "fig_extraction.pdf")
plt.close(fig)

if pl:
    methods = [m for m in ("rules", "gemma", "qwen", "gate") if m in pl]
    cats = [("contradicted", "Flagged as conflict", "#1b5fb0", ""), ("manual", "Sent to review", "#7fb2ec", ""),
            ("none", "Claim not read", "#c9d9ec", "///"), ("supported", "Accepted as true", "#555555", "xx")]
    fig, ax = plt.subplots(figsize=(3.45, 2.0))
    for yi, m in enumerate(methods):
        tot = {k: sum(pl[m][f].get(k, 0) for f in FIELDS) for k, *_ in cats}
        n = sum(pl[m][f]["n"] for f in FIELDS)
        left = 0
        for k, label, color, hatch in cats:
            w = tot[k] / n
            if w:
                ax.barh(yi, w, left=left, color=color, hatch=hatch, edgecolor="white", linewidth=0.6, height=0.62,
                        label=label if yi == 0 else None)
                if w > 0.045:
                    ax.text(left + w / 2, yi, str(tot[k]), ha="center", va="center", fontsize=6.5,
                            color="white" if k in ("contradicted", "supported") else "#111")
            left += w
    ax.set_yticks(range(len(methods)))
    ax.set_yticklabels([NAMES[m].replace(" (Qwen 3.8+Gemma 4)", "\n(Qwen 3.8+Gemma 4)") for m in methods], fontsize=6.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of planted false claims (counts printed)")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(facecolor=c, hatch=h, edgecolor="white", label=lab) for _, lab, c, h in cats], fontsize=5.8, frameon=False, ncol=2, loc="lower center", bbox_to_anchor=(0.35, 1.0))
    fig.tight_layout(pad=0.5)
    fig.savefig(PAPER / "figures" / "fig_planted.pdf")
    plt.close(fig)
print("macros", len(macros), "| review", "yes" if review else "no")
