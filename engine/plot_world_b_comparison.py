#!/usr/bin/env python3
"""
Generate 4-panel Chinese comparison dashboard:
World A (Fair $50k Start) vs World B (Real US Wealth Inequality Start).
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

import sys
_ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)
from config import get_out_dir, get_agents_per_arch, get_seeds, build_tier_pattern, configure_chinese_fonts
OUT_DIR = get_out_dir()

configure_chinese_fonts()

with open(os.path.join(OUT_DIR, "world_b_summary.json"), encoding="utf-8") as f:
    sb = json.load(f)
with open(os.path.join(OUT_DIR, "flagship_history.json"), encoding="utf-8") as f:
    ha = json.load(f)
with open(os.path.join(OUT_DIR, "flagship_b_history.json"), encoding="utf-8") as f:
    hb = json.load(f)
cmp_df = pd.read_csv(os.path.join(OUT_DIR, "world_a_vs_b_300.csv"))

BG = "#0B1120"
PANEL = "#111A2E"
GRID = "#1E293B"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"

fig = plt.figure(figsize=(21, 13.8), facecolor=BG)
gs = fig.add_gridspec(2, 2, hspace=0.33, wspace=0.25, left=0.11, right=0.96, top=0.89, bottom=0.07)

fig.suptitle(
    "世界A（公平起点$5万）vs 世界B（真实美国贫富起点）：投胎出身 vs 人生算法，谁决定力更大？",
    fontsize=19.5, fontweight="bold", color=TEXT, y=0.955
)
fig.text(
    0.5, 0.922,
    "同样 300 种算法 × 同样 5 组 40 年宏观周期 × 合计 150,000 人次严控 A/B 对照实验（A/B 算法排名相关性 r = 0.987）",
    ha="center", fontsize=12, color=MUTED
)

# ==============================================================================
# Panel A: 5x5 Heatmap — Origin Tier (T1-T5) x Algorithm Quality (Top20 -> Worst60)
# ==============================================================================
ax1 = fig.add_subplot(gs[0, 0])
ax1.set_facecolor(PANEL)

mat_med = np.zeros((5, 5))
mat_t10 = np.zeros((5, 5))
for item in sb["cross_matrix"]:
    mat_med[item["tier_idx"], item["band_idx"]] = item["median_nw"] / 1e6
    mat_t10[item["tier_idx"], item["band_idx"]] = item["top10_rate"] * 100.0

# Dark-navy for low/destroyed wealth -> bright gold-green for high wealth (matches dark theme!)
color_mat = np.log1p(np.maximum(mat_med, 0.0) * 5.0)
vmax_c = float(np.max(color_mat))
im = ax1.imshow(color_mat, cmap="YlGnBu_r", aspect="auto", vmin=0, vmax=vmax_c)

tier_labels = [
    "T1 底层负债\n(30% | -$1.2万)",
    "T2 普通工薪\n(40% | +$2.0万)",
    "T3 中产家庭\n(20% | +$11.9万)",
    "T4 富裕精英\n(8% | +$78万)",
    "T5 顶豪金钥匙\n(2% | +$737万)",
]
band_labels = [
    "顶级算法\n(Top 20)",
    "优秀算法\n(21-60名)",
    "中等算法\n(61-150名)",
    "偏弱算法\n(151-240名)",
    "毁灭算法\n(后60名)",
]

ax1.set_xticks(range(5))
ax1.set_xticklabels(band_labels, color=TEXT, fontsize=9.2)
ax1.set_yticks(range(5))
ax1.set_yticklabels(tier_labels, color=TEXT, fontsize=9.0)
ax1.set_title("A. 5×5 命运交叉矩阵：出身阶层 × 算法档次（65岁中位净资产 & 进Top10%概率）", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)

for i in range(5):
    for j in range(5):
        v = mat_med[i, j]
        t10 = mat_t10[i, j]
        txt_val = f"${v:.2f}M" if v >= 0.1 else (f"${v*1000:.0f}k" if v >= 0 else f"-${abs(v)*1000:.0f}k")
        # In YlGnBu_r, low values are dark navy (need white text) and high values are bright yellow (need dark text)
        c_txt = "#0B1120" if color_mat[i, j] > 0.62 * vmax_c else "#F8FAFC"
        ax1.text(j, i - 0.12, txt_val, ha="center", va="center", color=c_txt, fontsize=10.5, fontweight="bold")
        ax1.text(j, i + 0.22, f"Top10%: {t10:.0f}%", ha="center", va="center", color=c_txt, fontsize=8.3, alpha=0.92)

for sp in ax1.spines.values():
    sp.set_color("#334155")

# ==============================================================================
# Panel B: Variance Decomposition (R^2) + Single-Factor Importance
# ==============================================================================
ax2 = fig.add_subplot(gs[0, 1])
ax2.set_facecolor(PANEL)

vd = sb["variance_decomp_percentile_rank"]
sf = sb["single_factor_R2_on_rank"]

# Top stacked horizontal bar: Total R^2 breakdown; Bottom bars: Single-factor breakdown
categories = [
    "人生算法总解释度\n(300种策略组合)",
    "└ 资金分配习惯 (C)",
    "└ 职业与赚钱引擎 (W)",
    "└ 风险与杠杆 (R)",
    "└ 社交与信用 (S)",
    "纯运气与宏观周期",
    "算法 × 出身 乘数交互",
    "单纯投胎出身 (T1-T5)",
]
vals_r2 = [
    vd["R2_algorithm_300"] * 100,
    sf["C(资金分配)"] * 100,
    sf["W(职业引擎)"] * 100,
    sf["R(风险杠杆)"] * 100,
    sf["S(社交信用)"] * 100,
    vd["R2_luck_and_macro"] * 100,
    vd["R2_interaction"] * 100,
    vd["R2_origin_tier"] * 100,
]
cols_r2 = ["#34D399", "#A78BFA", "#F59E0B", "#38BDF8", "#2DD4BF", "#94A3B8", "#FB923C", "#F43F5E"]

yp = np.arange(len(categories))
bars = ax2.barh(yp, vals_r2, height=0.62, color=cols_r2, alpha=0.92)
ax2.set_yticks(yp)
ax2.set_yticklabels(categories, color=TEXT, fontsize=9.5)
ax2.invert_yaxis()
ax2.set_xlim(0, 92)
ax2.set_xlabel("对 65 岁全社会财富排名的方差解释占比 R² (%)", color=TEXT, fontsize=10.5)
ax2.set_title("B. 决定 65 岁财富排名的真实权重（方差拆解：算法 75.8% vs 单纯出身 2.9%）", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)
ax2.grid(True, axis="x", color=GRID, linewidth=0.7)
ax2.tick_params(colors=MUTED)
for sp in ax2.spines.values():
    sp.set_color("#334155")

for i, v in enumerate(vals_r2):
    ax2.text(v + 1.2, i, f"{v:.1f}%", color=TEXT, fontsize=10, fontweight="bold", va="center")

# Add callout note explaining the Top 1% Origin Multiplier!
ax2.text(
    45, 6.2,
    "注意另一面残酷真相（顶层倍率）：\n• 出身虽仅解释全员排名的 2.9%\n• 但顶豪进 Top 1% 概率 = 16.2%\n• 底层进 Top 1% 概率 = 0.26%\n  → 顶豪冲顶概率是底层的 62 倍！",
    color="#FFE4E6", fontsize=9.0, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.45", fc="#3B0764", ec="#F43F5E", alpha=0.92)
)

# ==============================================================================
# Panel C: Showdown — Poor with Good Algorithm vs Rich Heir with Bad Algorithm
#          + T1 Comeback Champions!
# ==============================================================================
ax3 = fig.add_subplot(gs[1, 0])
ax3.set_facecolor(PANEL)

sfacts = sb["showdown_facts"]
t1_champ = sb["top10_t1_poor_comeback"][0]  # W2-R2-S3-C3

show_labels = [
    "顶豪($737万) + 顶级算法\n(T5 + Top 20)",
    "底层(-$1.2万) + 专业深耕王\n(T1 + W2·R2·S3·C3)",
    "底层(-$1.2万) + 顶级算法\n(T1 + Top 20)",
    "顶豪($737万) + 激进梭哈\n(T5 + R3 · 74%破产!)",
    "顶豪($737万) + 月光透支\n(T5 + C1 · 49%破产!)",
    "顶豪($737万) + 灰区投机\n(T5 + W5 · 63%破产!)",
]
show_med = [
    sfacts["T5_rich_with_Top20_alg"]["median_nw"] / 1e6,
    t1_champ["t1_median_nw"] / 1e6,
    sfacts["T1_poor_with_Top20_alg"]["median_nw"] / 1e6,
    sfacts["T5_rich_with_R3_allin"]["median_nw"] / 1e6,
    sfacts["T5_rich_with_C1_spender"]["median_nw"] / 1e6,
    sfacts["T5_rich_with_W5_speculator"]["median_nw"] / 1e6,
]
show_cols = ["#F59E0B", "#34D399", "#2DD4BF", "#F87171", "#FB7185", "#EF4444"]
show_notes = [
    f"${show_med[0]:.2f}M | Top1%: 38% (出身×算法核弹)",
    f"${show_med[1]:.2f}M | 84%进Top10% | 0%破产 (寒门逆袭王)",
    f"${show_med[2]:.2f}M | 36%进Top10% | 0.1%破产",
    f"${show_med[3]*1000:.0f}k | 74%破产清零 · 被底层反超51倍!",
    f"${show_med[4]*1000:.0f}k | 49%破产 · 55%跌入后50%!",
    f"${show_med[5]*1000:.0f}k | 63%破产 · 82%跌入后50%!",
]

yp3 = np.arange(len(show_labels))
ax3.barh(yp3, show_med, height=0.58, color=show_cols, alpha=0.92)
ax3.set_yticks(yp3)
ax3.set_yticklabels(show_labels, color=TEXT, fontsize=9.2)
ax3.invert_yaxis()
ax3.set_xlim(0, 31)
ax3.set_xlabel("65岁中位数实际净资产（百万美元 $M）", color=TEXT, fontsize=10.5)
ax3.set_title("C. 残酷对决：底层用对算法 vs 含$737万金钥匙用错算法（富不过三代的数学证明）", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)
ax3.grid(True, axis="x", color=GRID, linewidth=0.7)
ax3.tick_params(colors=MUTED)
for sp in ax3.spines.values():
    sp.set_color("#334155")

for i, (v, note) in enumerate(zip(show_med, show_notes)):
    tc = "#FCA5A5" if i >= 3 else "#E2E8F0"
    ax3.text(v + 0.45, i, note, color=tc, fontsize=8.8, fontweight="bold", va="center")

# ==============================================================================
# Panel D: World A vs World B Gini Convergence (Same Capitalist Attractor!)
#          + World B 5 Origin Tiers Median Trajectory
# ==============================================================================
ax4 = fig.add_subplot(gs[1, 1])
ax4.set_facecolor(PANEL)

yrs = np.array(ha["years"]) + 25
ax4.plot(yrs, ha["gini"], color="#38BDF8", linewidth=2.8, label="世界A：绝对公平起点 (Gini: 0.00 → 0.80)")
ax4.plot(yrs, hb["gini"], color="#F59E0B", linewidth=2.8, label="世界B：真实贫富起点 (Gini: 0.90 → 0.82)")
ax4.axhspan(0.80, 0.86, color="#F43F5E", alpha=0.14, label="现代资本主义稳态吸引子区 (0.80 ~ 0.86)")

ax4.set_ylim(0.0, 1.0)
ax4.set_xlabel("年龄（25岁 → 65岁，Seed 42 同款宏观周期）", color=TEXT, fontsize=10.5)
ax4.set_ylabel("社会财富基尼系数 (Gini)", color=TEXT, fontsize=10.5)
ax4.set_title("D. 震撼收敛：公平起点与极度不均起点，40年后收敛到同一个分化稳态！", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)
ax4.grid(True, color=GRID, linewidth=0.7)
ax4.tick_params(colors=MUTED)
for sp in ax4.spines.values():
    sp.set_color("#334155")

ax4.annotate(
    "世界A（全员$5万公平开局）\n15年内迅速拉大至 Gini=0.65\n40年后自动收敛到 0.80~0.85",
    xy=(36, ha["gini"][11]), xytext=(38, 0.36),
    color="#E0F2FE", fontsize=8.8, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.35", fc="#0C4A6E", ec="#38BDF8", alpha=0.92),
    arrowprops=dict(arrowstyle="->", color="#38BDF8", lw=1.2)
)

ax4.annotate(
    "世界B（真实极度不均开局 0.90）\n败家富二代出清 + 底层逆袭\n反而微降并同样锁死在 0.82~0.86！",
    xy=(45, hb["gini"][20]), xytext=(37, 0.62),
    color="#FEF3C7", fontsize=8.8, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.35", fc="#78350F", ec="#F59E0B", alpha=0.92),
    arrowprops=dict(arrowstyle="->", color="#F59E0B", lw=1.2)
)

ax4.legend(loc="lower right", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=9.0)

out_png = os.path.join(OUT_DIR, "world_a_vs_b_comparison.png")
plt.savefig(out_png, dpi=180, facecolor=BG)
plt.close()
print("Saved:", out_png)
