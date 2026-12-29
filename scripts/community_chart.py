"""Draws community/assets/wording_vs_repeat.png from the released paper results.

    python scripts/community_chart.py      (needs matplotlib)

One row per paper judge on the coherence task: agreement when the same prompt is
repeated, and agreement when only the wording of the prompt changes.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
SURFACE, INK, MUTED, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"

data = json.loads((ROOT / "data/results_v2/metrics_summary.json").read_text(encoding="utf-8"))
rows = [(j, c["coherence"]["jss_repeat_delta"]) for j, c in data.items()
        if c.get("coherence", {}).get("jss_repeat_delta")]
rows.sort(key=lambda r: r[1]["delta"], reverse=True)

plt.rcParams.update({"font.family": "sans-serif", "font.size": 11})
fig, ax = plt.subplots(figsize=(9, 9.4), dpi=160, facecolor=SURFACE)
ax.set_facecolor(SURFACE)
for y, (_, d) in enumerate(rows):
    ax.plot([100 * d["jss"], 100 * d["jss_rep"]], [y, y], color="#c9c9c9", lw=2, zorder=1)
ax.scatter([100 * d["jss_rep"] for _, d in rows], range(len(rows)), s=62, color=BLUE,
           edgecolor=SURFACE, lw=1.5, zorder=3, label="Same prompt, asked twice")
ax.scatter([100 * d["jss"] for _, d in rows], range(len(rows)), s=62, color=ORANGE,
           edgecolor=SURFACE, lw=1.5, zorder=2, label="Same question, different wording")
ax.set_yticks(range(len(rows)), [j for j, _ in rows], color=INK)
ax.set_xlim(50, 102)
ax.set_xticks(range(50, 101, 10), [f"{x}%" for x in range(50, 101, 10)], color=MUTED)
ax.set_xlabel("How often the judge gives the same coherence score", color=MUTED, labelpad=8)
ax.grid(axis="x", color=GRID, lw=0.8)
ax.set_axisbelow(True)
ax.tick_params(length=0)
for s in ax.spines.values():
    s.set_visible(False)
fig.text(0.02, 0.972, "Reword the prompt and many LLM judges change their score",
         fontsize=16, weight="bold", color=INK, va="top")
fig.text(0.02, 0.94, f"{len(rows)} judges, 250 coherence items. A wider gap means the wording matters more.",
         fontsize=11, color=MUTED, va="top")
fig.legend(loc="upper left", bbox_to_anchor=(0.012, 0.925), ncol=2, frameon=False, labelcolor=INK,
           handletextpad=0.3, columnspacing=1.6)
fig.text(0.02, 0.012, "Data: JudgeSense, github.com/rohithreddybc/judgeSense (data/results_v2/metrics_summary.json)",
         fontsize=9, color=MUTED)
fig.subplots_adjust(left=0.2, right=0.97, top=0.875, bottom=0.085)
fig.savefig(ROOT / "community/assets/wording_vs_repeat.png", facecolor=SURFACE)
