#!/usr/bin/env python3
"""
Generate 4-panel Chinese comparison dashboard:
Modern US Rules vs Modern China Rules across the exact same 300 Human Algorithms
(300,000 simulated lifetimes: US 150,000 vs China 150,000).
"""

import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import sys
_ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)
from config import get_out_dir, get_agents_per_arch, get_seeds, build_tier_pattern, configure_chinese_fonts
OUT_DIR = get_out_dir()

configure_chinese_fonts()

with open(os.path.join(OUT_DIR, "us_vs_china_summary.json"), encoding="utf-8") as f:
    sc = json.load(f)
full = pd.read_csv(os.path.join(OUT_DIR, "us_vs_china_300.csv"))

BG = "#0B1120"
PANEL = "#111A2E"
GRID = "#1E293B"
TEXT = "#F1F5F9"
MUTED = "#94A3B8"
US_COL = "#38BDF8"  # 天蓝 = 美国规则
CN_COL = "#F59E0B"  # 金橙 = 中国规则

fig = plt.figure(figsize=(21.5, 14.2), facecolor=BG)
gs = fig.add_gridspec(2, 2, hspace=0.33, wspace=0.28, left=0.12, right=0.96, top=0.89, bottom=0.07)

fig.suptitle(
    "同一批 300 种人，放进【美国规则】vs【中国规则】跑 40 年：谁封神？谁水土不服？",
    fontsize=19.5, fontweight="bold", color=TEXT, y=0.955
)
fig.text(
    0.5, 0.922,
    "PPP 等购买力同起点（世界A公平5万 + 世界B真实分化）｜ 合计 300,000 人次模拟 ｜ 制度变了，最优“适者算法”直接大洗牌！",
    ha="center", fontsize=12, color=MUTED
)

# ==============================================================================
# Panel A: 4-Dimension Reversal (US vs China World A Median Net Worth)
# ==============================================================================
ax1 = fig.add_subplot(gs[0, 0])
ax1.set_facecolor(PANEL)

dim_keys = [("W_code", "职业"), ("R_code", "杠杆"), ("S_code", "社交"), ("C_code", "分配")]
labels_a, us_vals, cn_vals = [], [], []
for dk, _ in dim_keys:
    for ru, rc in zip(sc["us_dim_A"][dk], sc["cn_dim_A"][dk]):
        labels_a.append(f"{ru['code']} {ru['name_zh']}")
        us_vals.append(max(ru["median_nw"], 0) / 1e6)
        cn_vals.append(max(rc["median_nw"], 0) / 1e6)

y1 = np.arange(len(labels_a))
ax1.barh(y1 - 0.19, us_vals, height=0.36, color=US_COL, alpha=0.92, label="美国规则（65岁中位净资产，PPP百万）")
ax1.barh(y1 + 0.19, cn_vals, height=0.36, color=CN_COL, alpha=0.92, label="中国规则（65岁中位净资产，PPP百万）")

for sep in [4.5, 7.5, 11.5]:
    ax1.axhline(sep, color="#475569", linestyle=":", linewidth=1.0)

ax1.set_yticks(y1)
ax1.set_yticklabels(labels_a, color=TEXT, fontsize=9.2)
ax1.invert_yaxis()
ax1.set_xlim(0, 3.65)
ax1.set_xlabel("65岁实际中位数净资产（等购买力 PPP 百万单位）", color=TEXT, fontsize=10.5)
ax1.set_title("A. 四大基因维度中美大反转：杠杆(R2↔R1) 与 社交(S3↔S2) 彻底易主！", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)
ax1.grid(True, axis="x", color=GRID, linewidth=0.7)
ax1.tick_params(colors=MUTED)
for sp in ax1.spines.values():
    sp.set_color("#334155")

# Highlight the two biggest structural reversals directly on the chart!
ax1.annotate(
    "风险基因反转!\n美国: R2理性杠杆第1\n中国: R1保守避险反超第1!",
    xy=(0.82, 5.2), xytext=(1.75, 5.5),
    color="#FEF3C7", fontsize=8.8, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.35", fc="#78350F", ec="#F59E0B", alpha=0.92),
    arrowprops=dict(arrowstyle="->", color="#F59E0B", lw=1.2)
)
ax1.annotate(
    "社交基因反转!\n美国: S3开放信用称霸\n中国: S2熟人抱团全面反超!",
    xy=(0.93, 9.2), xytext=(1.75, 9.6),
    color="#E0F2FE", fontsize=8.8, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.35", fc="#0C4A6E", ec="#38BDF8", alpha=0.92),
    arrowprops=dict(arrowstyle="->", color="#38BDF8", lw=1.2)
)
ax1.legend(loc="lower right", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=8.8)

# ==============================================================================
# Panel B: 300 Archetypes Rank Scatter (US Rank vs China Rank — Who Thrives Where?)
# ==============================================================================
ax2 = fig.add_subplot(gs[0, 1])
ax2.set_facecolor(PANEL)

us_r = full["a_rank_median"].values
cn_r = full["cn_a_rank"].values
diff = full["rank_gain_in_cn_A"].values  # >0 = much better in China; <0 = much better in US

sc_pts = ax2.scatter(us_r, cn_r, c=diff, cmap="coolwarm_r", vmin=-80, vmax=80, s=36, alpha=0.88, edgecolors="#FFFFFF", linewidths=0.35, zorder=3)
ax2.plot([1, 300], [1, 300], color="#64748B", linestyle="--", linewidth=1.2, zorder=2)

ax2.set_xlim(305, 0)
ax2.set_ylim(305, 0)
ax2.set_xlabel("美国规则下排名（越靠右越强，#1在最右）", color=TEXT, fontsize=10.5)
ax2.set_ylabel("中国规则下排名（越靠上越强，#1在最上）", color=TEXT, fontsize=10.5)
ax2.set_title("B. 300种人生算法中美排名偏移图（左上=中国更吃香，右下=美国更吃香）", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)
ax2.grid(True, color=GRID, linewidth=0.7)
ax2.tick_params(colors=MUTED)
for sp in ax2.spines.values():
    sp.set_color("#334155")

# Annotate iconic shift points
shift_pts = [
    ("W3-R2-S2-C3", "中国A榜第1!\n创业·理性·熟人·技能\n(US#31 → CN#1)", (115, 22), "#F59E0B"),
    ("W3-R1-S2-C5", "中国暴涨+117名!\n创业·保守·熟人·面子\n(US#229 → CN#112)", (295, 78), "#FBBF24"),
    ("W3-R2-S3-C2", "美国#4 → 中国#101(-97名)\n开放信用创业·省钱\n(缺破产免责+熟人壁垒)", (88, 165), "#38BDF8"),
    ("W3-R2-S3-C4", "美国#3 → 中国#90(-87名)\n开放信用创业·资产复投", (125, 225), "#60A5FA"),
]
for code, txt, (tx, ty), col in shift_pts:
    row = full[full["code"] == code].iloc[0]
    ax2.annotate(
        txt, xy=(row["a_rank_median"], row["cn_a_rank"]), xytext=(tx, ty),
        color="#F8FAFC", fontsize=8.3, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.3", fc="#1E293B", ec=col, alpha=0.93),
        arrowprops=dict(arrowstyle="->", color=col, lw=1.1, connectionstyle="arc3,rad=0.10"),
        zorder=5
    )

ax2.text(285, 28, "◀ 中国制度红利区\n（熟人圈/保守避险/体制稳定/面子）", color="#FDE68A", fontsize=9, fontweight="bold")
ax2.text(145, 282, "美国制度红利区 ▶\n（陌生人创业/破产重启/股市复利）", color="#BAE6FD", fontsize=9, fontweight="bold")

# ==============================================================================
# Panel C: Real Society (World B) Top Champions Showdown — US vs China
# ==============================================================================
ax3 = fig.add_subplot(gs[1, 0])
ax3.set_facecolor(PANEL)

# Show top 5 US World B + top 5 China World B unique archetypes side-by-side
pick_codes = [
    ("W3-R2-S3-C2", "创业·理性·开放信用·省钱\n(美国现实 #1)"),
    ("W3-R2-S3-C3", "创业·理性·开放信用·技能\n(美国现实 #2)"),
    ("W2-R1-S2-C3", "专业·保守·熟人抱团·技能\n(中国现实 #1!)"),
    ("W2-R2-S2-C3", "专业·理性·熟人抱团·技能\n(中国现实 #2)"),
    ("W4-R2-S2-C3", "资本·理性·熟人抱团·技能\n(中国现实 #3)"),
    ("W2-R2-S3-C3", "专业·理性·开放信用·技能\n(中美通用稳赢王)"),
    ("W3-R2-S2-C3", "创业·理性·熟人抱团·技能\n(中国创业第1)"),
    ("W3-R3-S3-C2", "创业·激进梭哈·信用·省钱\n(高杠杆赌徒)"),
]
c_labels, c_us, c_cn, c_note = [], [], [], []
for code, nice in pick_codes:
    r = full[full["code"] == code].iloc[0]
    c_labels.append(nice)
    c_us.append(max(r["b_median_nw"], 0) / 1e6)
    c_cn.append(max(r["cn_b_median"], 0) / 1e6)
    c_note.append(f"US#{int(r['b_rank_median'])} vs CN#{int(r['cn_b_rank'])}")

y3 = np.arange(len(c_labels))
ax3.barh(y3 - 0.18, c_us, height=0.35, color=US_COL, alpha=0.92, label="美国现实社会 (World B 中位数)")
ax3.barh(y3 + 0.18, c_cn, height=0.35, color=CN_COL, alpha=0.92, label="中国现实社会 (World B 中位数)")

ax3.set_yticks(y3)
ax3.set_yticklabels(c_labels, color=TEXT, fontsize=9.0)
ax3.invert_yaxis()
ax3.set_xlim(0, 8.6)
ax3.set_xlabel("现实不均社会（World B）65岁中位净资产（PPP 百万）", color=TEXT, fontsize=10.5)
ax3.set_title("C. 现实社会（World B）冠军大洗牌：美国登顶靠创业，中国登顶靠“专业+保守+熟人”", color=TEXT, fontsize=12.2, fontweight="bold", pad=10)
ax3.grid(True, axis="x", color=GRID, linewidth=0.7)
ax3.tick_params(colors=MUTED)
for sp in ax3.spines.values():
    sp.set_color("#334155")

for i, (u, c, nt) in enumerate(zip(c_us, c_cn, c_note)):
    ax3.text(max(u, c) + 0.14, i, f"{nt}  (US:{u:.2f}M / CN:{c:.2f}M)", color="#E2E8F0", fontsize=8.4, va="center", fontweight="bold")

ax3.legend(loc="lower right", frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=8.8)

# ==============================================================================
# Panel D: Origin Tier Mobility & Ceiling Multiplier (US vs China World B)
# ==============================================================================
ax4 = fig.add_subplot(gs[1, 1])
ax4.set_facecolor(PANEL)

t_names = ["T1 底层负债\n(30%)", "T2 普通工薪\n(40%)", "T3 中产家庭\n(20%)", "T4 富裕精英\n(8%)", "T5 顶豪金钥匙\n(2%)"]
us_t_med = [r["final_median"] / 1e6 for r in sc["us_tiers_B"]]
cn_t_med = [r["final_median"] / 1e6 for r in sc["cn_tiers_B"]]
us_t_t1 = [r["top1_rate"] * 100 for r in sc["us_tiers_B"]]
cn_t_t1 = [r["top1_rate"] * 100 for r in sc["cn_tiers_B"]]

x4 = np.arange(5)
w4 = 0.35
ax4.bar(x4 - w4 / 2, us_t_med, width=w4, color=US_COL, alpha=0.90, label="美国65岁中位净资产 (PPP百万)")
ax4.bar(x4 + w4 / 2, cn_t_med, width=w4, color=CN_COL, alpha=0.90, label="中国65岁中位净资产 (PPP百万)")

ax4.set_xticks(x4)
ax4.set_xticklabels(t_names, color=TEXT, fontsize=9.2)
ax4.set_ylim(0, 4.1)
ax4.set_ylabel("各出身阶层 65 岁中位净资产 (PPP 百万)", color=TEXT, fontsize=10.5)
ax4.set_title("D. 阶层托底 vs 顶豪天花板：中国托底更厚，美国顶豪冲顶倍率更高", color=TEXT, fontsize=12.5, fontweight="bold", pad=10)
ax4.grid(True, axis="y", color=GRID, linewidth=0.7)
ax4.tick_params(colors=MUTED)
for sp in ax4.spines.values():
    sp.set_color("#334155")

for i in range(5):
    ax4.text(i - w4 / 2, us_t_med[i] + 0.08, f"{us_t_med[i]:.2f}M\nTop1%:{us_t_t1[i]:.1f}%", ha="center", color="#BAE6FD", fontsize=7.8, fontweight="bold")
    ax4.text(i + w4 / 2, cn_t_med[i] + 0.08, f"{cn_t_med[i]:.2f}M\nTop1%:{cn_t_t1[i]:.1f}%", ha="center", color="#FDE68A", fontsize=7.8, fontweight="bold")

ax4.text(
    0.04, 2.85,
    "核心结构差异：\n• 底层托底 (T1)：中国中位 39.6万 > 美国 17.2万（普惠医保+低学费+高就业稳定）\n• 顶豪冲顶倍率 (T5÷T1 Top1%)：美国 62倍（16.2% vs 0.26%） vs 中国 30倍（11.5% vs 0.38%）\n• 共同铁律：算法解释力均高达 76%~79%，看懂规则比抱怨出身更关键！",
    color="#F8FAFC", fontsize=8.6, fontweight="bold",
    bbox=dict(boxstyle="round,pad=0.4", fc="#1E293B", ec="#64748B", alpha=0.93)
)
ax4.legend(loc="upper left", bbox_to_anchor=(0.01, 0.99), frameon=True, facecolor="#0F172A", edgecolor="#334155", labelcolor=TEXT, fontsize=8.6)

out_png = os.path.join(OUT_DIR, "us_vs_china_comparison.png")
plt.savefig(out_png, dpi=180, facecolor=BG)
plt.close()
print("Saved:", out_png)
