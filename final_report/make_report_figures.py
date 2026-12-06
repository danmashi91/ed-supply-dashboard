"""Recompute the results added in the final MRP report and redraw its six figures.

Usage (from the repository root):
    python final_report/make_report_figures.py
Optional arguments: <repo_root> <figure_dir>.

Reads only committed outputs (data/, models/model_metadata.json, evidence/outputs/,
docs/pipeline_summary.json); nothing is simulated or refitted here. Writes
final_report/report_numbers.json and final_report/figures/fig1-fig6 PNG files.
Requires matplotlib (listed in validation/requirements-validation.txt).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "final_report" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
NUMBERS = REPO / "final_report" / "report_numbers.json"

BLUE, ORANGE, GRAY, LIGHT = "#257de0", "#f47230", "#9a9a9a", "#d9d9d9"
TEXT, TEXT2, GRID = "#191919", "#555555", "#e6e6e6"
_avail = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ("Liberation Sans", "Arial", "Helvetica") if f in _avail), "DejaVu Sans")
plt.rcParams.update({
    "font.family": FONT, "font.size": 10, "axes.edgecolor": "#bdbdbd",
    "axes.labelcolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "savefig.dpi": 220, "savefig.bbox": "tight",
})

R = {}
arr = pd.read_csv(REPO / "data/raw/generated_ed_arrivals.csv", parse_dates=["date"])
inv = pd.read_csv(REPO / "data/final/inventory_decision_daily.csv", parse_dates=["date"])
ev = pd.read_csv(REPO / "data/modeling/evaluation_predictions.csv", parse_dates=["date"])
md = pd.read_csv(REPO / "data/modeling/model_dataset.csv", parse_dates=["date"])
meta = json.load(open(REPO / "models/model_metadata.json"))
sens = pd.read_csv(REPO / "evidence/outputs/sensitivity_summary.csv")
base = pd.read_csv(REPO / "evidence/outputs/baseline_comparison.csv")
summary = json.load(open(REPO / "docs/pipeline_summary.json"))

# ---------------------------------------------------------------- descriptive
R["arrivals_total"] = int(arr.ed_arrivals.sum())
R["arrivals_mean"] = round(arr.ed_arrivals.mean(), 1)
dow = arr.groupby("day_of_week").ed_arrivals.mean().round(1)
R["dow_mean"] = dow.to_dict()
share = (arr.groupby("day_of_week").ed_arrivals.sum() / arr.ed_arrivals.sum() * 100).round(2)
R["dow_share_pct"] = share.to_dict()
R["surge_days"] = int(arr.surge_flag.sum())
R["surge_days_by_year"] = {int(k): int(v) for k, v in arr.groupby(arr.date.dt.year).surge_flag.sum().items()}
R["surge_share_by_year_pct"] = {int(k): round(v * 100, 1) for k, v in arr.groupby(arr.date.dt.year).surge_flag.mean().items()}
R["surge_dates_2025"] = arr[(arr.surge_flag == 1) & (arr.date.dt.year == 2025)].date.dt.strftime("%Y-%m-%d").tolist()
R["fill_rate_proxy_pct"] = round(summary["fill_rate_proxy"] * 100, 2)
R["arrival_1d_forecast_wape_pct"] = round(summary["arrival_forecast_wape"] * 100, 2)
bo = inv[inv.backorder_qty > 0].sort_values(["item_id", "date"])
R["backorder_item_days"] = int(len(bo))
R["backorder_item_days_by_year"] = {int(k): int(v) for k, v in bo.groupby(bo.date.dt.year).size().items()}
# an episode = consecutive backorder days for the same item
bo = bo.assign(gap=bo.groupby("item_id").date.diff().dt.days.fillna(99))
bo["episode"] = ((bo.gap != 1)).cumsum()
eps = bo.groupby("episode").agg(item=("item_id", "first"), start=("date", "min"), end=("date", "max"), days=("date", "size"))
R["episodes_by_year"] = {int(k): int(v) for k, v in eps.groupby(eps.start.dt.year).size().items()}
R["episodes_2025"] = [
    {"item": r.item, "start": r.start.strftime("%Y-%m-%d"), "end": r.end.strftime("%Y-%m-%d")}
    for r in eps[eps.start.dt.year == 2025].itertuples()
]
monthly = arr.groupby(arr.date.dt.to_period("M")).ed_arrivals.mean()
R["monthly_daily_mean_range"] = [round(monthly.min(), 1), round(monthly.max(), 1)]

# 7-day arrival forecast error (the only learned-free input of the retained formula)
a = arr.set_index("date").ed_arrivals
next7 = a[::-1].rolling(7).sum()[::-1].shift(-1)  # arrivals t+1..t+7
f7 = inv.groupby("date").forecast_arrivals_7d.first()
j = pd.DataFrame({"f7": f7, "y7": next7.reindex(f7.index)}).dropna()
j = j[(j.index >= "2025-01-01") & (j.index <= "2025-12-24")]
R["arrival_7d_forecast_wape_2025_pct"] = round((j.f7 - j.y7).abs().sum() / j.y7.sum() * 100, 2)

# ---------------------------------------------------------------- demand
y = ev.target_demand_next_7d
p = ev.demand_prediction
R["formula_test"] = meta["demand"]["metrics"]
inv_s = inv.sort_values(["item_id", "date"]).copy()
inv_s["past7"] = inv_s.groupby("item_id").item_demand_requested.transform(lambda s: s.rolling(7).sum())
m = ev.merge(inv_s[["date", "item_id", "past7"]], on=["date", "item_id"])


def wape(yy, pp):
    return float((yy - pp).abs().sum() / yy.sum())


R["persistence_test_wape_pct"] = round(wape(m.target_demand_next_7d, m.past7) * 100, 2)
R["persistence_test_mae"] = round(float((m.target_demand_next_7d - m.past7).abs().mean()), 1)
seg = {}
for s, g in m.groupby("surge_flag"):
    seg[int(s)] = {
        "formula_wape_pct": round(wape(g.target_demand_next_7d, g.demand_prediction) * 100, 2),
        "persist_wape_pct": round(wape(g.target_demand_next_7d, g.past7) * 100, 2),
        "formula_bias": round(float((g.demand_prediction - g.target_demand_next_7d).mean()), 1),
        "persist_bias": round(float((g.past7 - g.target_demand_next_7d).mean()), 1),
        "rows": int(len(g)),
    }
R["demand_by_surge"] = seg
within = {}
for it, g in m.groupby("item_id"):
    yy = g.target_demand_next_7d
    sst = ((yy - yy.mean()) ** 2).sum()
    within[it] = {
        "formula": round(1 - ((yy - g.demand_prediction) ** 2).sum() / sst, 3),
        "persistence": round(1 - ((yy - g.past7) ** 2).sum() / sst, 3),
    }
R["within_item_r2"] = within
R["within_item_r2_formula_range"] = [min(v["formula"] for v in within.values()), max(v["formula"] for v in within.values())]
R["within_item_r2_persist_range"] = [min(v["persistence"] for v in within.values()), max(v["persistence"] for v in within.values())]
R["demand_selection"] = meta["demand"]["selection"]
R["demand_original_vs_revised"] = meta["demand"]["original_vs_revised"]

# ---------------------------------------------------------------- shortage
sm = meta["shortage"]["metrics"]
R["shortage_test"] = sm
tr = md[md.date.dt.year == 2024]
R["shortage_pos_2024_rows"] = int(tr.target_shortage_next_7d.sum())
R["shortage_prev_2024_pct"] = round(tr.target_shortage_next_7d.mean() * 100, 2)
val = md[(md.date >= "2024-10-01") & (md.date <= "2024-12-31")]
R["shortage_pos_val_rows"] = int(val.target_shortage_next_7d.sum())
R["shortage_prev_val_pct"] = round(val.target_shortage_next_7d.mean() * 100, 2)
tp = ev[(ev.shortage_flag == 1) & (ev.target_shortage_next_7d == 1)]
fp = ev[(ev.shortage_flag == 1) & (ev.target_shortage_next_7d == 0)]
weeks = ev.date.nunique() / 7
R["tp"], R["fp"] = int(len(tp)), int(len(fp))
R["fp_per_week"] = round(len(fp) / weeks, 1)
already = tp.merge(inv[["date", "item_id", "backorder_qty"]], on=["date", "item_id"])
R["tp_already_in_backorder"] = int((already.backorder_qty > 0).sum())
lead = {r["item_id"]: r["lead_time_days"] for r in pd.read_csv(REPO / "data/raw/item_assumptions.csv").to_dict("records")}
ep_alerts = []
for e in R["episodes_2025"]:
    s = pd.Timestamp(e["start"])
    w = ev[(ev.item_id == e["item"]) & (ev.date >= s - pd.Timedelta(days=7)) & (ev.date < s)]
    fl = w[w.shortage_flag == 1]
    ep_alerts.append({**e, "alerts_before_onset": int(len(fl)),
                      "first_alert_days_before": int((s - fl.date.min()).days) if len(fl) else None,
                      "supplier_lead_time_days": int(lead[e["item"]])})
R["episode_alerts"] = ep_alerts
R["calibration"] = {
    "mean_pred_pct": round(ev.shortage_probability.mean() * 100, 2),
    "observed_pct": round(ev.target_shortage_next_7d.mean() * 100, 2),
    "flagged_mean_pred_pct": round(ev[ev.shortage_flag == 1].shortage_probability.mean() * 100, 1),
    "flagged_observed_pct": round(ev[ev.shortage_flag == 1].target_shortage_next_7d.mean() * 100, 1),
    "unflagged_mean_pred_pct": round(ev[ev.shortage_flag == 0].shortage_probability.mean() * 100, 2),
    "unflagged_observed_pct": round(ev[ev.shortage_flag == 0].target_shortage_next_7d.mean() * 100, 2),
}
R["shortage_original_vs_revised"] = meta["shortage"]["original_vs_revised"]
R["baseline_comparison"] = base.to_dict("records")
R["sensitivity"] = sens.to_dict("records")

NUMBERS.write_text(json.dumps(R, indent=1, default=str))

# ================================================================= figures
W = 6.5


def finish(fig, name):
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


# Figure 1 - daily arrivals with surge days
fig, ax = plt.subplots(figsize=(W, 2.7))
roll = arr.set_index("date").ed_arrivals.rolling(7, center=True).mean()
ax.plot(arr.date, arr.ed_arrivals, color=LIGHT, lw=0.8, label="Daily arrivals")
ax.plot(roll.index, roll.values, color=BLUE, lw=1.8, label="7-day centered mean")
sd = arr[arr.surge_flag == 1]
ax.scatter(sd.date, sd.ed_arrivals, s=14, color=ORANGE, zorder=3, label="Surge day", edgecolor="white", linewidth=0.6)
ax.set_ylim(0, 390)
ax.set_ylabel("ED arrivals per day")
ax.set_xlim(pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31"))
ax.legend(loc="lower left", ncol=3, fontsize=9)
ax.text(pd.Timestamp("2024-07-01"), 368, "2024: 38 surge days", ha="center", fontsize=9, color=TEXT2)
ax.text(pd.Timestamp("2025-07-01"), 368, "2025: 12 surge days", ha="center", fontsize=9, color=TEXT2)
ax.axvline(pd.Timestamp("2025-01-01"), color="#bdbdbd", lw=1, ls="--")
finish(fig, "fig1_arrivals.png")

# Figure 2 - demand candidates
lab = {
    "Simple formula: 7-day arrival forecast × units per arrival (no fitting)": "Arrival formula (retained)",
    "Gradient boosting without item code": "Gradient boosting, no item code",
    "Gradient boosting with item code (first Week 10 version)": "Gradient boosting (Week 10)",
    "Gradient boosting with arrival-driven expected demand": "Gradient boosting, arrival-driven",
    "Monotone-constrained gradient boosting (Week 11 improvement)": "Monotone gradient boosting",
    "Linear regression on expected and recent demand": "Linear regression",
}
sel = pd.DataFrame(meta["demand"]["selection"])
sel["name"] = sel.candidate.map(lab)
sel = sel.sort_values("mean_validation_wape")
fig, ax = plt.subplots(figsize=(W, 2.9))
ypos = np.arange(len(sel))[::-1]
colors = [BLUE if n.startswith("Arrival") else GRAY for n in sel.name]
ax.barh(ypos, sel.mean_validation_wape * 100, color=colors, height=0.62, edgecolor="white", linewidth=1.5)
for yv, w_, v in zip(ypos, sel.mean_validation_wape * 100, sel.direction_violation_share * 100):
    tag = "passes direction check" if v <= 1 else f"fails: {v:.0f}% wrong-direction"
    ax.text(w_ + 0.08, yv, f"{w_:.2f}%  ·  {tag}", va="center", fontsize=8.5, color=TEXT)
ax.set_yticks(ypos)
ax.set_yticklabels(sel.name)
ax.set_xlim(0, 10.5)
ax.set_xlabel("Mean validation WAPE, four rolling 2024 folds (%) — lower is better")
ax.grid(axis="y", visible=False)
finish(fig, "fig2_demand_candidates.png")

# Figure 3 - formula vs persistence by surge status
fig, ax = plt.subplots(figsize=(W * 0.82, 2.7))
groups = ["Non-surge item-days", "Surge item-days"]
fv = [seg[0]["formula_wape_pct"], seg[1]["formula_wape_pct"]]
pv = [seg[0]["persist_wape_pct"], seg[1]["persist_wape_pct"]]
x = np.arange(2)
b1 = ax.bar(x - 0.19, fv, 0.36, color=BLUE, label="Arrival formula (retained)", edgecolor="white", linewidth=1.5)
b2 = ax.bar(x + 0.19, pv, 0.36, color=ORANGE, label="Persistence baseline (previous 7 days)", edgecolor="white", linewidth=1.5)
for bars in (b1, b2):
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.25, f"{b.get_height():.1f}%", ha="center", fontsize=9, color=TEXT)
ax.set_xticks(x)
ax.set_xticklabels([f"{groups[0]}\n(n = {seg[0]['rows']:,})", f"{groups[1]}\n(n = {seg[1]['rows']})"])
ax.set_ylabel("2025 WAPE (%)")
ax.set_ylim(0, 13.5)
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9)
ax.grid(axis="x", visible=False)
finish(fig, "fig3_surge_error.png")

# Figure 4 - shortage ranking vs baselines (AP, decimals)
bmap = {r["method"]: r for r in base.to_dict("records") if r["metric"] == "average precision"}
ap_rows = [
    ("Constant rate", 0.0084, GRAY),
    ("Descriptive risk proxy", float(bmap["Rank by descriptive stockout_risk_proxy"]["value"]), GRAY),
    ("Fewest days of supply", float(bmap["Rank by fewest days of supply"]["value"]), GRAY),
    ("Original logistic model", 0.1233, GRAY),
    ("Revised logistic model (retained)", 0.2518, BLUE),
]
fig, ax = plt.subplots(figsize=(W, 2.5))
yy_ = np.arange(len(ap_rows))[::-1]
ax.barh(yy_, [r[1] for r in ap_rows], color=[r[2] for r in ap_rows], height=0.62, edgecolor="white", linewidth=1.5)
for yv, r in zip(yy_, ap_rows):
    ax.text(r[1] + 0.004, yv, f"{r[1]:.3f}", va="center", fontsize=9, color=TEXT)
ax.set_yticks(yy_)
ax.set_yticklabels([r[0] for r in ap_rows])
ax.set_xlim(0, 0.30)
ax.set_xlabel("Average precision on the 2025 holdout (0–1) — higher is better")
ax.grid(axis="y", visible=False)
finish(fig, "fig4_shortage_ranking.png")

# Figure 5 - alert timelines for the three 2025 episodes
names = {"SPECCUP": "Specimen cups", "GAUZE": "Sterile gauze", "UNDERPAD": "Underpads"}
fig, axes = plt.subplots(1, 3, figsize=(W, 2.5), sharey=True)
thr = meta["shortage"]["decision_threshold"]
for ax, e in zip(axes, sorted(ep_alerts, key=lambda r: r["start"])):
    ax.axvspan(-7, -0.02, color="#eef4fc", zorder=0, label="7-day horizon before onset")
    s = pd.Timestamp(e["start"])
    w = ev[(ev.item_id == e["item"]) & (ev.date >= s - pd.Timedelta(days=10)) & (ev.date <= s)].copy()
    w["d"] = (w.date - s).dt.days
    ax.plot(w.d, w.shortage_probability, color=BLUE, lw=1.8, marker="o", ms=4, label="Predicted risk")
    ax.axhline(thr, color=ORANGE, lw=1.3, ls="--", label=f"Alert threshold ({thr:.4f})")
    ax.axvline(0, color=TEXT2, lw=1)
    ax.text(-0.3, 0.44, "backorder\nstarts", ha="right", fontsize=8, color=TEXT2)
    ax.set_title(f"{names[e['item']]}, {s.strftime('%b')} {s.day}, {s.year}", fontsize=9.5, color=TEXT)
    ax.set_xticks([-10, -7, -4, 0])
    ax.set_xlim(-10.5, 0.8)
    ax.set_xlabel("Days relative to onset")
axes[0].set_ylabel("Predicted 7-day risk")
axes[0].set_ylim(0, 0.5)
h, l_ = axes[0].get_legend_handles_labels()
fig.legend(h, l_, loc="lower center", ncol=3, fontsize=8.5, bbox_to_anchor=(0.5, -0.1))
fig.tight_layout()
finish(fig, "fig5_episode_alerts.png")

# Figure 6 - robustness across generator settings
vlab = {"V0_baseline": "Base\ncase", "V1_new_seed": "New\nseed", "V2_supplier_disruptions_x2": "Supplier\nissues ×2",
        "V3_stronger_surges": "Stronger\nsurges", "V4_lower_volume": "Lower\nvolume"}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, 2.8))
xv = np.arange(len(sens))
a1.bar(xv - 0.19, sens.demand_test_wape * 100, 0.36, color=BLUE, label="Arrival formula", edgecolor="white", linewidth=1.5)
a1.bar(xv + 0.19, sens.naive_persistence_wape * 100, 0.36, color=ORANGE, label="Persistence", edgecolor="white", linewidth=1.5)
a1.set_xticks(xv)
a1.set_xticklabels([vlab[v] for v in sens.variant], fontsize=7.5)
a1.set_ylabel("2025 demand WAPE (%)")
a1.set_ylim(0, 8.5)
a1.set_title("A. Seven-day demand", fontsize=9.5, loc="left", color=TEXT)
a1.legend(fontsize=8, loc="upper left")
a1.grid(axis="x", visible=False)
a2.bar(xv, sens.shortage_roc_auc, 0.55, color=BLUE, edgecolor="white", linewidth=1.5)
for xx, v in zip(xv, sens.shortage_roc_auc):
    a2.text(xx, v + 0.015, f"{v:.2f}", ha="center", fontsize=8.5, color=TEXT)
a2.axhline(0.5, color=TEXT2, lw=1, ls="--")
a2.annotate("no\nskill", xy=(1, 0.5), xycoords=("axes fraction", "data"), xytext=(3, 0), textcoords="offset points", va="center", fontsize=8, color=TEXT2)
a2.set_xticks(xv)
a2.set_xticklabels([vlab[v] for v in sens.variant], fontsize=7.5)
a2.set_ylabel("2025 shortage ROC-AUC")
a2.set_ylim(0, 1.05)
a2.set_title("B. Seven-day shortage screening", fontsize=9.5, loc="left", color=TEXT)
a2.grid(axis="x", visible=False)
fig.tight_layout()
finish(fig, "fig6_robustness.png")
print(f"Wrote {NUMBERS} and six figures to {OUT}")
