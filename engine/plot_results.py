#!/usr/bin/env python3
"""
Generate publication-grade Chinese overview charts for the US Society 300-Archetype Simulation (World A).
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.patches import Patch

import sys
_ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)
from config import get_out_dir, get_agents_per_arch, get_seeds, build_tier_pattern, configure_chinese_fonts
OUT_DIR = get_out_dir()

# Configure Chinese font on macOS cleanly
configure_chinese_fonts()

df = pd.read_csv(os.path.join(OUT_DIR, "archetypes_300_results.csv"))
with open(os.path.join(OUT_DIR, "simulation_summary.json"), encoding="utf-8") as f:
    summary = json.load(f)
with open(os.path.join(OUT_DIR, "flagship_history.json"), encoding="utf-8") as f:
    hist = json.load(f)

W_COLORS = {
    "W1": "#60A5FA",  # 稳定打工 蓝
    "W2": "#34D399",  # 专业深耕 绿
    "W3": "#F59E0B",  # 创业杠杆 金
    "W4": "#A78BFA",  # 资本套利 紫
    "W5": "#F87171",  # 灰区投机 红
}
W_LABELS = {
    "W1": "W1 稳定打工",
    "W2": "W2 专业深耕",
    "W3": "W3 创业杠杆",
    "W4": "W4 资本套利",
    "W5": "W5 灰区投机",
}

BG = "#0B1120"
PANEL = "#111A2E"
GRID = "#1E293B"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"

# ==============================================================================
# FIGURE 1: 4-Panel Master Overview of 300 Archetypes (World A: Fair Start)
# ==============================================================================
fig = plt.figure(figsize=(21, 13.8), facecolor=BG)
gs = fig.add_gridspec(2, 2, hspace=0.30, wspace=0.28, left=0.13, right=0.96, top=0.90, bottom=0.06)

fig.suptitle(
    "现代美国社会 300 种人生算法 40 年竞争全景（世界A · 全员$5万公平起跑线 · 75,000人次模拟）",
    fontsize=20, fontweight="bold", color=TEXT, y=0.96
)
fig.text(
    0.5, 0.925,
    "5种职业 × 3种杠杆 × 4种社交信用 × 5种资金分配 = 300种算法 ｜ 5组独立宏观历史周期（含通胀加息与金融危机） ｜ 零作弊固定规则",
    ha="center", fontsize=12, color=MUTED
)

# --- Panel A: 300 Archetypes Landscape (Bankruptcy Rate vs Median Wealth, Bubble = Top 1% Rate) ---
ax1 = fig.add_subplot(gs[0, 0])
ax1.set_facecolor(PANEL)

# Symlog-like mapping for median_nw so negative/small values display cleanly
y_vals = np.maximum(df["median_nw"].values, 500.0)
x_vals = df["bankruptcy_rate"].values * 100.0
sizes = 28 + df["top1_rate"].values * 1600.0
colors = [W_COLORS[w] for w in df["W_code"]]

ax1.scatter(x_vals, y_vals, s=sizes, c=colors, alpha=0.80, edgecolors="#FFFFFF", linewidths=0.45, zorder=3)
ax1.set_yscale("log")
ax1.set_xlim(-4, 105)
ax1.set_ylim(400, 2.8e7)
ax1.axhline(50_000, color="#64748B", linestyle="--", linewidth=1.0, alpha=0.8)
ax1.text(99, 58_000, "初始本金 $50k", color="#CBD5E1", fontsize=9, ha="right")

ax1.yaxis.set_major_formatter(mtick.FuncFormatter(
    lambda y, _: f"${y/1e6:.0f}M" if y >= 1e6 else (f"${y/1e3:.0f}k" if y >= 1e3 else f"${y:.0f}")
))
ax1.set_xlabel("40年累计破产率 (%)", color=TEXT, fontsize=11, labelpad=6)
ax1.set_ylabel("65岁中位数净资产（实际美元，对数轴）", color=TEXT, fontsize=11, labelpad=6)
ax1.set_title("A. 300种人生算法全景分布（气泡越大 = 杀入Top 1%概率越高）", color=TEXT, fontsize=13, fontweight="bold", pad=10)
ax1.grid(True, color=GRID, linewidth=0.7, alpha=0.8)
ax1.tick_params(colors=MUTED)
for sp in ax1.spines.values():
    sp.set_color("#334155")

# Annotate 5 iconic archetypes
annots = [
    ("W3-R2-S3-C3", "总冠军: 创业·理性·信用·技能\n中位$10.8M | Top1%:36.8% | 破产1.2%", (12, 1.45e7)),
    ("W4-R2-S3-C3", "非创业第1: 资本·理性·信用·技能\n中位$8.5M | 破产0%", (22, 4.8e6)),
    ("W2-R2-S3-C3", "最稳中产王: 专业·理性·信用·技能\n100%进Top10% | 0%破产", (20, 1.5e6)),
    ("W3-R2-S3-C5", "装阔创业(幸存者偏差)\nTop1%:17.2% 但中位仅$3k | 破产46%", (43, 1.6e4)),
    ("W3-R3-S3-C2", "梭哈创业赌徒\n出$38亿首富 但94%破产!", (62, 1.5e5)),
]
for code, txt, (tx, ty) in annots:
    row = df[df["code"] == code].iloc[0]
    px = row["bankruptcy_rate"] * 100.0
    py = max(row["median_nw"], 500.0)
    ax1.annotate(
        txt, xy=(px, py), xytext=(tx, ty),
        color="#F8FAFC", fontsize=8.5, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", fc="#1E293B", ec="#475569", alpha=0.92),
        arrowprops=dict(arrowstyle="->", color="#94A3B8", lw=1.0, connectionstyle="arc3,rad=0.12"),
        zorder=5
    )

legend_handles = [Patch(facecolor=W_COLORS[k], label=W_LABELS[k]) for k in ["W1", "W2", "W3", "W4", "W5"]]
ax1.legend(handles=legend_handles, loc="lower left", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=9, ncol=2)

# --- Panel B: 4 Dimensions Marginal Comparison (Median vs Mean) ---
ax2 = fig.add_subplot(gs[0, 1])
ax2.set_facecolor(PANEL)

dim_order = [("W_code", "职业引擎"), ("R_code", "风险杠杆"), ("S_code", "社交信用"), ("C_code", "资金分配")]
labels_b, medians_b, means_b, top1_b, bk_b, bar_cols = [], [], [], [], [], []
dim_palette = {"W_code": "#F59E0B", "R_code": "#38BDF8", "S_code": "#34D399", "C_code": "#C084FC"}

for dkey, dname in dim_order:
    for r in summary["dimensions"][dkey]:
        labels_b.append(f"{r['code']} {r['name_zh']}")
        medians_b.append(max(r["median_nw"], 0) / 1e6)
        means_b.append(max(r["mean_nw"], 0) / 1e6)
        top1_b.append(r["top1_rate"] * 100)
        bk_b.append(r["bankruptcy_rate"] * 100)
        bar_cols.append(dim_palette[dkey])

y_pos = np.arange(len(labels_b))
ax2.barh(y_pos - 0.18, medians_b, height=0.35, color=bar_cols, alpha=0.95, label="中位数净资产 ($M)")
ax2.barh(y_pos + 0.18, means_b, height=0.35, color=bar_cols, alpha=0.38, hatch="//", edgecolor=bar_cols, label="均值净资产 ($M)")

# Group separators
for sep in [4.5, 7.5, 11.5]:
    ax2.axhline(sep, color="#475569", linestyle=":", linewidth=1.0)

ax2.set_yticks(y_pos)
ax2.set_yticklabels(labels_b, color=TEXT, fontsize=9.2)
ax2.invert_yaxis()
ax2.set_xlim(0, 6.8)
ax2.set_xlabel("65岁实际净资产（百万美元 $M）", color=TEXT, fontsize=11)
ax2.set_title("B. 四大基因维度单因子决定力（实心=中位数，斜线=均值）", color=TEXT, fontsize=13, fontweight="bold", pad=10)
ax2.grid(True, axis="x", color=GRID, linewidth=0.7)
ax2.tick_params(colors=MUTED)
for sp in ax2.spines.values():
    sp.set_color("#334155")

for i, (med, mn, t1, bk) in enumerate(zip(medians_b, means_b, top1_b, bk_b)):
    x_txt = max(med, mn) + 0.08
    ax2.text(x_txt, i + 0.05, f"Top1%:{t1:.2f}% | 破产:{bk:.0f}%", color="#CBD5E1", fontsize=8.0, va="center")

ax2.legend(loc="lower right", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=9)

# --- Panel C: Survivorship Bias Showdown (True Winners vs High-Variance Gamblers) ---
ax3 = fig.add_subplot(gs[1, 0])
ax3.set_facecolor(PANEL)

showcase_codes = [
    ("W3-R2-S3-C3", "创业·理性·信用·技能\n(双冠王)"),
    ("W4-R2-S3-C3", "资本·理性·信用·技能\n(非创业第1)"),
    ("W3-R2-S3-C4", "创业·理性·信用·复投\n(稳健创业)"),
    ("W3-R2-S3-C2", "创业·理性·信用·省钱\n(均值第1/首富王)"),
    ("W2-R2-S3-C3", "专业·理性·信用·技能\n(100%进Top10%)"),
    ("W3-R2-S3-C5", "创业·理性·信用·装阔\n(幸存者偏差)"),
    ("W3-R3-S3-C2", "创业·梭哈·信用·省钱\n(94%破产赌徒)"),
    ("W1-R2-S3-C4", "打工·理性·信用·复投\n(精英打工)"),
    ("W5-R2-S3-C4", "灰区·理性·信用·复投\n(投机套利)"),
    ("W1-R1-S1-C1", "打工·保守·孤狼·月光\n(底层债务陷阱)"),
]

s_labels, s_med, s_mean, s_bk, s_t1 = [], [], [], [], []
for code, nice in showcase_codes:
    r = df[df["code"] == code].iloc[0]
    s_labels.append(nice)
    s_med.append(max(r["median_nw"], 0) / 1e6)
    s_mean.append(max(r["mean_nw"], 0) / 1e6)
    s_bk.append(r["bankruptcy_rate"] * 100)
    s_t1.append(r["top1_rate"] * 100)

yp = np.arange(len(s_labels))
ax3.barh(yp - 0.18, s_med, height=0.35, color="#34D399", label="中位数财富 ($M) — 多数人真实结局")
ax3.barh(yp + 0.18, s_mean, height=0.35, color="#F59E0B", alpha=0.80, label="均值财富 ($M) — 易被极少数首富拉高")

ax3.set_yticks(yp)
ax3.set_yticklabels(s_labels, color=TEXT, fontsize=9.2)
ax3.invert_yaxis()
ax3.set_xlim(0, 62)
ax3.set_xlabel("65岁实际净资产（百万美元 $M）", color=TEXT, fontsize=11)
ax3.set_title("C. 残酷真相：真王者 vs 幸存者偏差（中位数 vs 均值 & 破产率）", color=TEXT, fontsize=13, fontweight="bold", pad=10)
ax3.grid(True, axis="x", color=GRID, linewidth=0.7)
ax3.tick_params(colors=MUTED)
for sp in ax3.spines.values():
    sp.set_color("#334155")

for i, (med, mn, bk, t1) in enumerate(zip(s_med, s_mean, s_bk, s_t1)):
    x_txt = max(med, mn) + 0.6
    tag_col = "#F87171" if bk >= 40 else "#94A3B8"
    ax3.text(x_txt, i + 0.05, f"中位${med:.2f}M | 破产{bk:.1f}% | Top1%:{t1:.1f}%", color=tag_col, fontsize=8.2, va="center", fontweight="bold" if bk >= 40 else "normal")

ax3.legend(loc="lower right", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=9)

# --- Panel D: 40-Year Wealth Trajectory & Emergent Inequality (Flagship World Seed 42) ---
ax4 = fig.add_subplot(gs[1, 1])
ax4.set_facecolor(PANEL)

yrs = np.array(hist["years"]) + 25  # Age 25 -> 65
w_med_hist = np.array(hist["w_median_real"]) / 1e6  # (41, 5)
w_mean_hist = np.array(hist["w_mean_real"]) / 1e6

for k, (wc, wzh, _) in enumerate([("W1", "稳定打工", ""), ("W2", "专业深耕", ""), ("W3", "创业杠杆", ""), ("W4", "资本套利", ""), ("W5", "灰区投机", "")]):
    ax4.plot(yrs, w_med_hist[:, k], color=W_COLORS[wc], linewidth=2.4, label=f"{wc} {wzh}（中位数）")

# Also plot W3 mean as dashed gold line to show explosive power-law divergence!
ax4.plot(yrs, w_mean_hist[:, 2], color=W_COLORS["W3"], linewidth=2.2, linestyle="--", label="W3 创业杠杆（均值·极值拉升）")

ax4.set_xlabel("年龄（25岁全员$5万起跑 → 65岁退休）", color=TEXT, fontsize=11)
ax4.set_ylabel("实际净资产（百万美元 $M）", color=TEXT, fontsize=11)
ax4.set_title("D. 40年动态演化轨迹与自然涌现的美国贫富分化（Seed 42）", color=TEXT, fontsize=13, fontweight="bold", pad=10)
ax4.grid(True, color=GRID, linewidth=0.7)
ax4.tick_params(colors=MUTED)
for sp in ax4.spines.values():
    sp.set_color("#334155")

# Twin axis for Gini coefficient
ax4_r = ax4.twinx()
ax4_r.plot(yrs, hist["gini"], color="#F43F5E", linewidth=2.0, linestyle=":", alpha=0.95, label="社会基尼系数 Gini")
ax4_r.set_ylabel("财富基尼系数 (Gini)", color="#FB7185", fontsize=10.5)
ax4_r.set_ylim(0.0, 1.0)
ax4_r.tick_params(colors="#FB7185")
for sp in ax4_r.spines.values():
    sp.set_color("#334155")

# Highlight final Gini box
ax4_r.annotate(
    f"公平起点 Gini=0.00\n40年后自动演化至 {hist['gini'][-1]:.2f}\nTop10%占总财富 {hist['top10_share'][-1]*100:.1f}%",
    xy=(65, hist["gini"][-1]), xytext=(41, 0.86),
    color="#FFE4E6", fontsize=8.8, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.35", fc="#4C0519", ec="#F43F5E", alpha=0.9),
    arrowprops=dict(arrowstyle="->", color="#FB7185", lw=1.2)
)

lines1, labels1 = ax4.get_legend_handles_labels()
lines2, labels2 = ax4_r.get_legend_handles_labels()
ax4.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=8.3)

out_png = os.path.join(OUT_DIR, "overview_300_archetypes.png")
plt.savefig(out_png, dpi=180, facecolor=BG)
plt.close()
print("Saved:", out_png)
