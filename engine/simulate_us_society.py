#!/usr/bin/env python3
"""
Modern US Society Simulation (World A: Fair Start) — Calibrated v2
300 Human Strategy Archetypes (5 Career x 3 Risk x 4 Social x 5 Allocation)

Strictly zero-cheating, finance-grounded Agent-Based Model:
- 40-year lifecycle (Age 25 -> 65, 160 quarters)
- Fair Start: every individual starts at Age 25 with exact $50,000 net worth
- Realistic US progressive W-2 tax (Fed+FICA+State) vs preferential Long-Term Capital Gains tax
- No free alpha for aggressive risk: R3 gains upside via real leverage + concentrated variance
  (subject to volatility drag & margin calls), never free beta returns
- Strict diminishing returns on human capital (W-2 career ceilings) vs scalable equity (W3/W4)
- Real pairwise social-economic matching with reputation tracking, exploitation & ostracism
- Endogenous market crowding across Entrepreneurship (W3), Capital Allocation (W4), Speculation (W5)
- Realistic US macro Markov cycles (Expansion, Tech Boom, Inflation/Rate Hike, Financial Crisis)
- Chapter 7 bankruptcy & credit rebuilding

Runs 5 independent 40-year macro histories x 15,000 interacting agents = 75,000 simulated lifetimes
(250 lifetimes per archetype).
"""

import json
import os
import time
import numpy as np
import pandas as pd

import sys
_ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)
from config import get_out_dir, get_agents_per_arch, get_seeds, build_tier_pattern, configure_chinese_fonts
OUT_DIR = get_out_dir()

CAREER_NAMES = [
    ("W1", "稳定打工", "Steady Wage"),
    ("W2", "专业深耕", "Deep Specialist"),
    ("W3", "创业杠杆", "Founder"),
    ("W4", "资本套利", "Capital Allocator"),
    ("W5", "灰区投机", "Speculator"),
]

RISK_NAMES = [
    ("R1", "保守避险", "Conservative"),
    ("R2", "理性杠杆", "Rational Leverage"),
    ("R3", "激进梭哈", "Aggressive All-in"),
]

SOCIAL_NAMES = [
    ("S1", "孤狼单干", "Lone Wolf"),
    ("S2", "熟人抱团", "Tribal Circle"),
    ("S3", "开放信用", "Open High-Trust"),
    ("S4", "精致利己", "Machiavellian"),
]

ALLOC_NAMES = [
    ("C1", "月光透支", "Credit-Card Spender"),
    ("C2", "极致省钱", "Frugal Cash Saver"),
    ("C3", "技能复投", "Skill Reinvestor"),
    ("C4", "资产复投", "Asset Compounder"),
    ("C5", "形象杠杆", "Status Signaler"),
]


def us_w2_tax_quarterly(gross_q: np.ndarray, price_level: float) -> np.ndarray:
    """
    Realistic US progressive W-2 tax (Federal + FICA + avg State), inflation-indexed.
    """
    ann = np.maximum(gross_q * 4.0, 0.0) / price_level
    tax_ann = np.zeros_like(ann)
    tax_ann += np.minimum(ann, 15_000.0) * 0.09
    tax_ann += np.clip(ann - 15_000.0, 0.0, 45_000.0) * 0.21
    tax_ann += np.clip(ann - 60_000.0, 0.0, 100_000.0) * 0.31
    tax_ann += np.clip(ann - 160_000.0, 0.0, 240_000.0) * 0.38
    tax_ann += np.maximum(ann - 400_000.0, 0.0) * 0.44
    return (tax_ann * price_level) / 4.0


def generate_macro_path(rng: np.random.Generator, T: int = 160):
    """
    Generate a 40-year (160 quarters) realistic US macro history (4-state Markov chain):
      0 = Expansion / Normal (~60%)
      1 = Tech / Liquidity Boom (~18%)
      2 = Stagflation / Rate Hike (~13%)
      3 = Recession / Financial Crisis (~9%)
    """
    P = np.array([
        [0.85, 0.07, 0.045, 0.035],
        [0.18, 0.70, 0.070, 0.050],
        [0.20, 0.03, 0.660, 0.110],
        [0.32, 0.06, 0.070, 0.550],
    ])
    regimes = np.zeros(T, dtype=np.int32)
    state = 0
    for t in range(T):
        regimes[t] = state
        state = rng.choice(4, p=P[state])

    infl_q = np.zeros(T)
    rf_q = np.zeros(T)
    eq_ret_q = np.zeros(T)
    gdp_mult = np.zeros(T)

    for t in range(T):
        r = regimes[t]
        if r == 0:  # Expansion
            infl_q[t] = max(0.002, rng.normal(0.0060, 0.0014))   # ~2.4%/yr
            rf_q[t] = max(0.002, rng.normal(0.0095, 0.0018))     # ~3.8%/yr
            eq_ret_q[t] = rng.normal(0.0235, 0.042)              # ~9.7%/yr nominal
            gdp_mult[t] = 1.00
        elif r == 1:  # Tech / Liquidity Boom
            infl_q[t] = max(0.002, rng.normal(0.0068, 0.0018))   # ~2.7%/yr
            rf_q[t] = max(0.001, rng.normal(0.0055, 0.0014))     # ~2.2%/yr
            eq_ret_q[t] = rng.normal(0.0480, 0.055)              # ~20%/yr
            gdp_mult[t] = 1.13
        elif r == 2:  # Stagflation / Rate Hike
            infl_q[t] = max(0.008, rng.normal(0.0150, 0.0028))   # ~6.1%/yr
            rf_q[t] = max(0.010, rng.normal(0.0175, 0.0022))     # ~7.2%/yr
            eq_ret_q[t] = rng.normal(-0.014, 0.058)
            gdp_mult[t] = 0.94
        else:  # Recession / Financial Crisis
            infl_q[t] = rng.normal(0.0020, 0.0028)
            rf_q[t] = max(0.001, rng.normal(0.0040, 0.0018))
            eq_ret_q[t] = rng.normal(-0.080, 0.085)              # deep drawdown
            gdp_mult[t] = 0.82

    price_level = np.cumprod(1.0 + infl_q)
    return {
        "regimes": regimes,
        "infl_q": infl_q,
        "rf_q": rf_q,
        "eq_ret_q": eq_ret_q,
        "gdp_mult": gdp_mult,
        "price_level": price_level,
    }


def build_archetype_table():
    rows = []
    idx = 0
    for w_i, (wc, wzh, wen) in enumerate(CAREER_NAMES):
        for r_i, (rc, rzh, ren) in enumerate(RISK_NAMES):
            for s_i, (sc, szh, sen) in enumerate(SOCIAL_NAMES):
                for c_i, (cc, czh, cen) in enumerate(ALLOC_NAMES):
                    rows.append({
                        "arch_id": idx,
                        "code": f"{wc}-{rc}-{sc}-{cc}",
                        "label_zh": f"{wzh}·{rzh}·{szh}·{czh}",
                        "W": w_i, "W_code": wc, "W_zh": wzh,
                        "R": r_i, "R_code": rc, "R_zh": rzh,
                        "S": s_i, "S_code": sc, "S_zh": szh,
                        "C": c_i, "C_code": cc, "C_zh": czh,
                    })
                    idx += 1
    return pd.DataFrame(rows)


def run_single_world(seed: int, agents_per_arch: int = 50, T: int = 160, record_history: bool = False):
    rng = np.random.default_rng(seed)
    macro = generate_macro_path(rng, T)

    N_arch = 300
    N = N_arch * agents_per_arch
    arch_id = np.repeat(np.arange(N_arch, dtype=np.int32), agents_per_arch)

    C = arch_id % 5
    S = (arch_id // 5) % 4
    R = (arch_id // 20) % 3
    W = (arch_id // 60) % 5

    # Fair Start (World A): Everyone begins Age 25 with exact $50,000 net worth
    cash = np.full(N, 30_000.0, dtype=np.float64)
    safe_assets = np.full(N, 10_000.0, dtype=np.float64)
    risk_assets = np.full(N, 10_000.0, dtype=np.float64)
    good_debt = np.zeros(N, dtype=np.float64)
    bad_debt = np.zeros(N, dtype=np.float64)
    biz_val = np.zeros(N, dtype=np.float64)
    biz_age = np.zeros(N, dtype=np.int32)
    biz_active = np.zeros(N, dtype=bool)

    skill = np.ones(N, dtype=np.float64)
    credit = np.full(N, 700.0, dtype=np.float64)
    net_cap = np.ones(N, dtype=np.float64)
    status = np.ones(N, dtype=np.float64)

    bankruptcies = np.zeros(N, dtype=np.int32)
    sec_penalties = np.zeros(N, dtype=np.int32)
    margin_calls = np.zeros(N, dtype=np.int32)
    ventures_started = np.zeros(N, dtype=np.int32)
    ventures_failed = np.zeros(N, dtype=np.int32)
    exits_count = np.zeros(N, dtype=np.int32)

    talent = np.clip(rng.normal(1.0, 0.07, size=N), 0.78, 1.25)

    is_W1, is_W2, is_W3, is_W4, is_W5 = (W == 0), (W == 1), (W == 2), (W == 3), (W == 4)
    is_R1, is_R2, is_R3 = (R == 0), (R == 1), (R == 2)
    is_S1, is_S2, is_S3, is_S4 = (S == 0), (S == 1), (S == 2), (S == 3)
    is_C1, is_C2, is_C3, is_C4, is_C5 = (C == 0), (C == 1), (C == 2), (C == 3), (C == 4)

    # Energy budget conservation (Total = 1.00):
    # Social cost is realistic: S1=0%, S2=7%, S3=11%, S4=10%
    e_social = np.where(is_S1, 0.00, np.where(is_S2, 0.07, np.where(is_S3, 0.11, 0.10)))
    # Learning energy cost: C3 spends 12% time upskilling, W2 spends 8% maintaining credentials
    e_learn = np.where(is_C3, 0.12, np.where(is_W2, 0.08, 0.03))
    e_work = np.clip(1.0 - e_social - e_learn, 0.65, 1.00)
    # Solo execution bonus only applies to individual-contributor work (W1/W2), not team-based scaling (W3)
    solo_ic_bonus = np.where(is_S1, 1.06, 1.00)

    history = None
    if record_history:
        history = {
            "years": [],
            "price_level": [],
            "regime": [],
            "arch_median_real": [],
            "arch_mean_real": [],
            "arch_top10_rate": [],
            "gini": [],
            "top1_share": [],
            "top10_share": [],
            "bottom50_share": [],
            "w_median_real": [],
            "w_mean_real": [],
            "r_median_real": [],
            "s_median_real": [],
            "c_median_real": [],
        }

    def compute_net_worth():
        return cash + safe_assets + risk_assets + biz_val - good_debt - bad_debt

    def record_snapshot(yr, pl, reg):
        nw_real = compute_net_worth() / pl
        nw_mat = nw_real.reshape(N_arch, agents_per_arch)
        p90 = np.percentile(nw_real, 90)
        history["years"].append(yr)
        history["price_level"].append(float(pl))
        history["regime"].append(int(reg))
        history["arch_median_real"].append(np.median(nw_mat, axis=1).tolist())
        history["arch_mean_real"].append(np.mean(nw_mat, axis=1).tolist())
        history["arch_top10_rate"].append(np.mean(nw_mat >= p90, axis=1).tolist())

        w_pos = np.sort(np.maximum(nw_real, 0.0))
        tot = w_pos.sum() + 1e-9
        gini = (2.0 * np.sum(np.arange(1, N + 1) * w_pos) / (N * tot)) - (N + 1) / N
        history["gini"].append(float(gini))
        history["top1_share"].append(float(w_pos[int(0.99 * N):].sum() / tot))
        history["top10_share"].append(float(w_pos[int(0.90 * N):].sum() / tot))
        history["bottom50_share"].append(float(w_pos[:int(0.50 * N)].sum() / tot))

        history["w_median_real"].append([float(np.median(nw_real[W == k])) for k in range(5)])
        history["w_mean_real"].append([float(np.mean(nw_real[W == k])) for k in range(5)])
        history["r_median_real"].append([float(np.median(nw_real[R == k])) for k in range(3)])
        history["s_median_real"].append([float(np.median(nw_real[S == k])) for k in range(4)])
        history["c_median_real"].append([float(np.median(nw_real[C == k])) for k in range(5)])

    if record_history:
        record_snapshot(0, 1.0, 0)

    # ============================================================
    # MAIN 160-QUARTER SIMULATION LOOP (Age 25 -> 65)
    # ============================================================
    for t in range(T):
        reg = macro["regimes"][t]
        pl = macro["price_level"][t]
        rf = macro["rf_q"][t]
        eq_ret = macro["eq_ret_q"][t]
        gdp = macro["gdp_mult"][t]

        nw = compute_net_worth()

        # ------------------------------------------------------------
        # 1. ENDOGENOUS MARKET CROWDING
        # ------------------------------------------------------------
        active_biz_frac = biz_active.mean()
        biz_crowd = np.clip(1.06 - 0.55 * active_biz_frac, 0.86, 1.05)

        tot_pos_nw = np.maximum(nw, 0.0).sum() + 1e-9
        w4_share = np.maximum(nw[is_W4], 0.0).sum() / tot_pos_nw
        w4_crowd = np.clip(1.06 - 0.45 * w4_share, 0.82, 1.05)

        w5_share = np.maximum(nw[is_W5], 0.0).sum() / tot_pos_nw
        w5_crowd = np.clip(1.05 - 0.50 * w5_share, 0.82, 1.05)

        # ------------------------------------------------------------
        # 2. SKILL (WITH REALISTIC DIMINISHING RETURNS), CREDIT & NETWORK
        # ------------------------------------------------------------
        # Diminishing returns: harder to keep pushing human skill beyond ~2.5-3.0x average
        skill_decay = 0.0055 if reg != 1 else 0.0085  # Tech obsolescence faster in booms
        diminish = np.clip(1.0 - (skill - 1.0) / 3.0, 0.15, 1.0)
        skill_gain = e_learn * 0.135 * diminish * talent
        w2_train = is_W2 & (t < 16)
        skill_gain = np.where(w2_train, skill_gain + 0.055 * talent, skill_gain)

        # C3 pays real tuition/upskilling budget ($1,500/q indexed) for continuous skill upgrade
        c3_cost = np.where(is_C3, 1_500.0 * pl, 0.0)
        c3_can_pay = is_C3 & (cash > c3_cost + 2_500.0 * pl)
        cash -= np.where(c3_can_pay, c3_cost, 0.0)
        skill_gain = np.where(c3_can_pay, skill_gain + 0.028 * diminish * talent, skill_gain)
        skill = np.clip(skill * (1.0 - skill_decay) + skill_gain, 0.65, 3.20)

        # Reputation / Credit drift
        credit_drift = np.where(is_S3, 2.5, np.where(is_S2, 1.0, np.where(is_S1, 0.4, -0.3)))
        debt_drag = np.where(bad_debt > 6_000.0 * pl, -3.5, 0.0)
        credit = np.clip(credit + credit_drift + debt_drag, 340.0, 850.0)

        # Network capital accumulation (S3 compounds meaningfully across decades!)
        s3_gain = np.where(is_S3 & (credit >= 670), 0.032 * (1.0 + 0.22 * np.log1p(status)), 0.008)
        s2_gain = np.where(is_S2, 0.014, 0.0)
        s4_gain = np.where(is_S4 & (credit >= 600), 0.028 * (1.0 + 0.25 * status), -0.025)
        s1_gain = np.where(is_S1, -0.006, 0.0)
        c5_net_boost = np.where(is_C5, 0.024, 0.0)  # Status signaling genuinely buys access to rooms!

        net_cap = np.clip(
            net_cap * 0.990 + np.where(is_S3, s3_gain, 0.0) + s2_gain + np.where(is_S4, s4_gain, 0.0) + s1_gain + c5_net_boost,
            0.55, 5.2
        )
        # S2 tribal homophily ceiling; S1 lone wolf ceiling
        net_cap = np.where(is_S2, np.minimum(net_cap, 2.1), net_cap)
        net_cap = np.where(is_S1, np.minimum(net_cap, 1.15), net_cap)

        # Visible status tier
        real_nw_pos = np.maximum(nw / pl, 0.0)
        wealth_status = 0.7 + 0.35 * np.log1p(real_nw_pos / 50_000.0)
        status = np.where(is_C5, wealth_status * 1.55 + 0.55, wealth_status)

        # ------------------------------------------------------------
        # 3. PAIRWISE SOCIAL-ECONOMIC NETWORK MATCHING
        # ------------------------------------------------------------
        match_score = 0.50 * np.log1p(status) + 0.50 * np.log1p(net_cap) + rng.normal(0.0, 0.52, size=N)
        order = np.argsort(match_score)
        p1 = order[0::2]
        p2 = order[1::2]

        deal_bonus = np.zeros(N, dtype=np.float64)
        s_a, s_b = S[p1], S[p2]
        cr_a, cr_b = credit[p1], credit[p2]
        nc_a, nc_b = net_cap[p1], net_cap[p2]
        sk_a, sk_b = skill[p1], skill[p2]
        c5_a, c5_b = is_C5[p1], is_C5[p2]

        # Deal size scales with partners' combined skill & network capital
        base_deal = 2_200.0 * pl * gdp * np.sqrt(sk_a * sk_b) * (np.sqrt(nc_a * nc_b) ** 1.15)
        both_social = (s_a != 0) & (s_b != 0)

        # Trusting partners create real positive-sum opportunity
        both_trust = both_social & (s_a != 3) & (s_b != 3)
        syn = np.where((s_a == 2) & (s_b == 2), 1.45, np.where((s_a == 2) | (s_b == 2), 1.05, 0.75))
        gain_trust = np.where(both_trust, base_deal * syn, 0.0)
        deal_bonus[p1] += gain_trust
        deal_bonus[p2] += gain_trust
        credit[p1] += np.where(both_trust & (s_a == 2), 1.4, 0.0)
        credit[p2] += np.where(both_trust & (s_b == 2), 1.4, 0.0)

        # S4 Machiavellian exploitation (works while reputation intact; C5 masks decay partially)
        eff_cr_a = cr_a + np.where(c5_a, 50.0, 0.0)
        eff_cr_b = cr_b + np.where(c5_b, 50.0, 0.0)
        a_exp_b = both_social & (s_a == 3) & (s_b != 3) & (eff_cr_a > 580.0)
        b_exp_a = both_social & (s_b == 3) & (s_a != 3) & (eff_cr_b > 580.0)

        deal_bonus[p1] += np.where(a_exp_b, base_deal * 1.95, 0.0)
        deal_bonus[p2] -= np.where(a_exp_b, base_deal * 0.40, 0.0)
        exp_a = a_exp_b & (rng.random(len(p1)) < np.where(c5_a, 0.34, 0.52))
        credit[p1] -= np.where(exp_a, 24.0, 4.0)

        deal_bonus[p2] += np.where(b_exp_a, base_deal * 1.95, 0.0)
        deal_bonus[p1] -= np.where(b_exp_a, base_deal * 0.40, 0.0)
        exp_b = b_exp_a & (rng.random(len(p1)) < np.where(c5_b, 0.34, 0.52))
        credit[p2] -= np.where(exp_b, 24.0, 4.0)

        both_s4 = (s_a == 3) & (s_b == 3)
        deal_bonus[p1] -= np.where(both_s4, base_deal * 0.15, 0.0)
        deal_bonus[p2] -= np.where(both_s4, base_deal * 0.15, 0.0)

        credit = np.clip(credit, 340.0, 850.0)

        # ------------------------------------------------------------
        # 4. CAREER INCOME ENGINE & VENTURE DYNAMICS
        # ------------------------------------------------------------
        w2_gross = np.zeros(N, dtype=np.float64)
        cg_realized = np.zeros(N, dtype=np.float64)

        # Layoff risk
        layoff_p = np.where(is_W1, 0.012, np.where(is_W2, 0.005, np.where(is_W4, 0.014, 0.0)))
        if reg == 3:
            layoff_p = layoff_p * 2.8
        elif reg == 2:
            layoff_p = layoff_p * 1.4
        layoff_p = layoff_p * np.where(is_S2, 0.65, 1.0) * np.clip(1.22 - 0.14 * skill, 0.55, 1.15)
        laid_off = rng.random(N) < layoff_p

        # --- W1: Steady Wage (US median -> upper-middle wage, capped by hours) ---
        # Typical annual: $65k -> $140k with high skill + network
        w1_earn = 16_200.0 * pl * gdp * (skill ** 0.72) * (0.82 + 0.20 * np.minimum(net_cap, 3.0)) * (e_work / 0.88) * solo_ic_bonus * talent
        w1_earn = np.where(laid_off, w1_earn * 0.40, w1_earn)
        w2_gross += np.where(is_W1, w1_earn, 0.0)

        # --- W2: Deep Specialist (Doctors, Lawyers, Staff Engineers) ---
        # Years 1-4: $42k stipend + $14k/yr tuition/exam investment
        # Mature: $125k -> $320k/yr (realistic W-2 ceiling, taxed heavily at 35-44% marginal!)
        w2_early = 10_500.0 * pl * talent
        w2_tuition = np.where(w2_train, 3_500.0 * pl, 0.0)
        rep_factor = np.clip(0.78 + 0.30 * (credit - 500.0) / 350.0, 0.68, 1.12)
        w2_mature = 31_000.0 * pl * (0.78 + 0.22 * gdp) * (skill ** 0.90) * (0.80 + 0.22 * np.minimum(net_cap, 3.2)) * rep_factor * (e_work / 0.84) * solo_ic_bonus * talent
        w2_mature = np.where(laid_off, w2_mature * 0.48, w2_mature)
        w2_gross += np.where(is_W2, np.where(t < 16, w2_early, w2_mature), 0.0)

        pay_tuit_cash = np.minimum(np.maximum(cash - 3_000.0 * pl, 0.0), w2_tuition)
        cash -= pay_tuit_cash
        good_debt += (w2_tuition - pay_tuit_cash)

        # --- W3: Founder / Entrepreneur (High mortality + True Power-Law Upside!) ---
        # Founders can mobilize liquid wealth (cash + safe_assets, and for C4 also liquid brokerage equity)
        liquid_for_biz = cash + 0.60 * safe_assets + np.where(is_C4, 0.45 * np.maximum(risk_assets - good_debt, 0.0), 0.0)
        launch_need = np.where(is_R1, 35_000.0, np.where(is_R2, 18_000.0, 7_000.0)) * pl
        has_vc_access = is_W3 & (~biz_active) & (credit >= 690) & ((net_cap >= 1.40) | (status >= 1.9))
        can_launch = is_W3 & (~biz_active) & ((liquid_for_biz >= launch_need) | has_vc_access)
        launch_p = np.where(is_R3, 0.62, np.where(is_R2, 0.42, 0.24))
        do_launch = can_launch & (rng.random(N) < launch_p)

        if np.any(do_launch):
            seed_target = np.where(do_launch, np.minimum(np.maximum(liquid_for_biz * np.where(is_R3, 0.55, np.where(is_R2, 0.35, 0.25)), 0.0), 150_000.0 * pl), 0.0)
            # Draw seed capital sequentially from cash -> safe_assets -> risk_assets
            take_cash = np.minimum(cash, seed_target)
            cash -= take_cash
            rem = seed_target - take_cash
            take_safe = np.minimum(safe_assets, rem)
            safe_assets -= take_safe
            rem -= take_safe
            take_risk = np.minimum(np.maximum(risk_assets - good_debt, 0.0), rem)
            risk_assets -= take_risk
            seed_eq = take_cash + take_safe + take_risk
            # External angel/VC capital depends heavily on network + status + credit (non-recourse equity!)
            vc_seed = np.where(
                has_vc_access,
                (35_000.0 * net_cap + 25_000.0 * status) * pl * np.where(is_R3, 1.65, np.where(is_R2, 1.15, 0.55)),
                8_000.0 * pl * net_cap
            )
            # SBA / founder recourse debt (adds real bankruptcy risk for R3!)
            recourse_debt = np.where(do_launch & is_R3, seed_eq * 1.15 + 18_000.0 * pl, np.where(do_launch & is_R2, seed_eq * 0.30, 0.0))
            good_debt += recourse_debt
            init_val = np.where(do_launch, seed_eq * 1.25 + vc_seed + recourse_debt * 0.85, 0.0)
            biz_val = np.where(do_launch, init_val, biz_val)
            biz_active = biz_active | do_launch
            biz_age = np.where(do_launch, 1, biz_age)
            ventures_started += do_launch.astype(np.int32)

        if np.any(biz_active):
            # Realistic US startup mortality: ~45-55% fail within 4 years, higher under R3 / recessions
            base_fail = np.where(biz_age <= 12, 0.068, np.where(biz_age <= 28, 0.032, 0.015))
            if reg == 3:
                base_fail = base_fail * 2.25
            elif reg == 2:
                base_fail = base_fail * 1.35
            elif reg == 1:
                base_fail = base_fail * 0.72
            fail_mult = np.where(is_R3, 1.65, np.where(is_R1, 0.65, 0.92))
            # Skill + Open Network (customers/co-founders) + Credit meaningfully improve survival
            fail_mult *= np.clip(1.32 - 0.18 * skill - 0.14 * np.log1p(net_cap), 0.48, 1.35)
            # Lone wolf struggles more to scale a company alone
            fail_mult *= np.where(is_S1, 1.22, 1.0)
            fail_mult *= np.where(credit < 580, 1.45, 1.0)
            biz_fail = biz_active & (rng.random(N) < np.clip(base_fail * fail_mult, 0.006, 0.42))

            ventures_failed += biz_fail.astype(np.int32)
            biz_val = np.where(biz_fail, 0.0, biz_val)
            biz_active = biz_active & (~biz_fail)
            biz_age = np.where(biz_fail, 0, biz_age)

            surv = biz_active
            biz_age = np.where(surv, biz_age + 1, biz_age)

            # Growth dynamics: realistic diminishing returns once company scales past $10M-$100M
            size_drag = np.clip(1.0 - 0.19 * np.log1p(biz_val / (4_000_000.0 * pl)), 0.22, 1.0)
            s_biz_mult = np.where(is_S1, 0.78, np.where(is_S3, 1.12, 1.00))
            g_mean = (
                0.044
                + 0.022 * np.log1p(skill)
                + 0.029 * np.log1p(net_cap)
                + 0.015 * np.log1p(status)
                + (0.048 if reg == 1 else (-0.072 if reg == 3 else (-0.015 if reg == 2 else 0.0)))
            ) * biz_crowd * size_drag * s_biz_mult * (e_work / 0.84) * talent
            g_mean = np.where(is_R1, g_mean * 0.58, np.where(is_R3, g_mean * 1.18, g_mean))
            g_sigma = np.where(is_R1, 0.09, np.where(is_R2, 0.20, 0.38))

            g_shock = rng.normal(g_mean, g_sigma, size=N)
            # Power-law breakout (Series B / viral product-market fit, scales down for already-giant firms)
            bo_p = np.where(surv & (~is_R1) & (skill > 1.2) & (net_cap > 1.35), 0.022 if reg == 1 else 0.011, 0.0)
            bo_p = np.where(is_R3, bo_p * 1.45, bo_p)
            breakout = rng.random(N) < bo_p
            g_shock = np.where(breakout, g_shock + rng.uniform(0.45, 1.05, size=N) * size_drag, g_shock)

            biz_val = np.where(surv, np.maximum(biz_val * np.exp(g_shock), 0.0), biz_val)

            # Founder salary / profit draw (surviving business pays modest living draw -> rises as profitable)
            f_draw = np.where(surv, np.clip(biz_val * 0.030, 10_500.0 * pl, 60_000.0 * pl), 0.0)
            w2_gross += np.where(is_W3 & surv, f_draw, 0.0)
            # Between ventures: consulting / day-job income (~$52k/yr base)
            w2_gross += np.where(is_W3 & (~surv), 13_000.0 * pl * gdp * (skill ** 0.65) * talent, 0.0)

            # Acquisition / IPO exit (taxed at LTCG ~18-20%, QSBS-like advantage!)
            exit_p = np.where(surv & (biz_age >= 16) & (biz_val > 500_000.0 * pl), 0.050 if reg in (0, 1) else 0.015, 0.0)
            do_exit = rng.random(N) < exit_p
            if np.any(do_exit):
                proceeds = np.where(do_exit, biz_val, 0.0)
                exits_count += do_exit.astype(np.int32)
                cg_realized += proceeds * 0.85
                cash += proceeds
                biz_val = np.where(do_exit, 0.0, biz_val)
                biz_active = biz_active & (~do_exit)
                biz_age = np.where(do_exit, 0, biz_age)
        else:
            w2_gross += np.where(is_W3, 13_000.0 * pl * gdp * (skill ** 0.65) * talent, 0.0)

        # --- W4: Capital Allocator / Investor ---
        # Modest flexible base income ($48k/yr scaling gently) + genuine alpha on managed capital
        w4_base = 12_000.0 * pl * gdp * (skill ** 0.60) * (0.88 + 0.14 * np.minimum(net_cap, 2.8)) * talent
        w4_base = np.where(laid_off, w4_base * 0.45, w4_base)
        w2_gross += np.where(is_W4, w4_base, 0.0)

        # --- W5: Opportunist / Speculator ---
        w5_base = 11_000.0 * pl * (0.85 + 0.20 * status) * talent
        spec_stake = np.minimum(np.maximum(nw, 25_000.0 * pl) * 0.22 + 10_000.0 * pl * (0.7 + 0.35 * status), 2_000_000.0 * pl)
        spec_mu = (0.38 if reg == 1 else (0.08 if reg == 0 else (-0.18 if reg == 2 else -0.45))) * w5_crowd
        spec_sig = np.where(is_R3, 0.90, np.where(is_R2, 0.55, 0.28))
        spec_pnl = np.where(is_W5, spec_stake * rng.normal(spec_mu, spec_sig, size=N), 0.0)
        w2_gross += np.where(is_W5, w5_base + np.maximum(spec_pnl, 0.0), 0.0)
        cash += np.where(is_W5, np.minimum(spec_pnl, 0.0), 0.0)

        # SEC / Regulatory enforcement risk for W5
        audit_p = np.where(is_W5, np.where(is_R3, 0.048, np.where(is_R2, 0.028, 0.014)), 0.0)
        audit_p = np.where(credit < 600, audit_p * 1.35, audit_p)
        caught = rng.random(N) < audit_p
        if np.any(caught):
            sec_penalties += caught.astype(np.int32)
            cash -= np.where(caught, np.maximum(cash, 0.0) * 0.45 + 18_000.0 * pl, 0.0)
            risk_assets -= np.where(caught, risk_assets * 0.50, 0.0)
            credit = np.clip(credit - np.where(caught, 140.0, 0.0), 340.0, 850.0)

        # Add pairwise social deals
        w2_gross += np.maximum(deal_bonus, 0.0)
        cash += np.minimum(deal_bonus, 0.0)

        # ------------------------------------------------------------
        # 5. TAXES
        # ------------------------------------------------------------
        w2_tax = us_w2_tax_quarterly(w2_gross, pl)
        cg_tax = np.maximum(cg_realized, 0.0) * 0.19  # ~19% LTCG effective
        after_tax_income = w2_gross - w2_tax
        cash += after_tax_income - cg_tax

        # ------------------------------------------------------------
        # 6. ASSET RETURNS, LEVERAGE INTEREST & MARGIN CALLS
        #    (STRICTLY NO FREE BETA ALPHA FOR R3!)
        # ------------------------------------------------------------
        safe_assets += safe_assets * rf * 0.76

        # W4 genuine investment alpha (scaled by skill, network deal-flow, and crowding; diminishing on mega-funds)
        w4_size_drag = np.clip(1.0 - 0.10 * np.log1p(risk_assets / (15_000_000.0 * pl)), 0.45, 1.0)
        w4_alpha_q = np.where(
            is_W4,
            (0.0040 + 0.0052 * np.log1p(skill) + 0.0055 * np.log1p(net_cap) + 0.0020 * np.log1p(status))
            * w4_crowd * w4_size_drag * (e_work / 0.84) * talent,
            0.0
        )

        # Strict financial rule:
        # R1 holds conservative low-beta assets (0.55 beta, tiny vol)
        # R2 holds diversified productive index/real-estate (1.00 beta, low idio vol 0.03)
        # R3 holds concentrated high-variance bets (1.05 beta — NO free extra expected return! — high idio vol 0.135)
        # Note: Lognormal compounding of R3 creates genuine volatility drag on median + huge right tail!
        beta = np.where(is_R1, 0.55, np.where(is_R2, 1.00, 1.05))
        idio_vol = np.where(is_R1, 0.012, np.where(is_R2, 0.030, 0.135))
        asset_ret = eq_ret * beta + w4_alpha_q + rng.normal(0.0, idio_vol, size=N)
        asset_ret = np.maximum(asset_ret, -0.85)

        div_tax = np.maximum(risk_assets * 0.0045 * 0.15, 0.0)
        risk_assets = risk_assets * (1.0 + asset_ret) - div_tax

        # Dual-track debt interest
        credit_spread_q = np.clip((800.0 - credit) / 350.0, 0.0, 1.5) * 0.011 + 0.0040
        good_rate_q = rf + credit_spread_q
        bad_rate_q = 0.052 + 0.30 * rf  # ~22% APR credit card

        cash -= (good_debt * good_rate_q + bad_debt * bad_rate_q)

        # Margin call check (clean divide without warnings)
        collateral = risk_assets + safe_assets + 0.45 * biz_val
        ltv = np.zeros(N, dtype=np.float64)
        pos_col = collateral > 1.0
        np.divide(good_debt, collateral, out=ltv, where=pos_col)
        ltv = np.where((~pos_col) & (good_debt > 10_000.0 * pl), 2.0, ltv)

        student_grace = is_W2 & (t < 24)
        margin_hit = (~student_grace) & (good_debt > 5_000.0 * pl) & (ltv > 0.78)
        if np.any(margin_hit):
            margin_calls += margin_hit.astype(np.int32)
            fire_proceeds = risk_assets * 0.85
            paydown = np.minimum(good_debt, fire_proceeds)
            leftover = np.maximum(fire_proceeds - paydown, 0.0)
            risk_assets = np.where(margin_hit, 0.0, risk_assets)
            good_debt = np.where(margin_hit, good_debt - paydown, good_debt)
            cash = np.where(margin_hit, cash + leftover, cash)
            credit = np.where(margin_hit, np.maximum(credit - 55.0, 340.0), credit)

        # ------------------------------------------------------------
        # 7. LIVING COSTS, RANDOM MEDICAL SHOCKS & CONSUMPTION (C1-C5)
        # ------------------------------------------------------------
        # Realistic US single-adult living cost baseline: $31,200/yr ($7,800/q) indexed
        base_living = 7_800.0 * pl
        nw_now = compute_net_worth()
        wealth_creep = 0.0028 * np.maximum(nw_now, 0.0)

        living_cost = np.where(
            # C1: Paycheck-to-paycheck lifestyle creep + impulse credit-card spend
            is_C1, base_living * 1.10 + np.maximum(after_tax_income - base_living, 0.0) * 0.90 + 0.005 * np.maximum(nw_now, 0.0),
            np.where(
                # C2: Frugal living
                is_C2, base_living * 0.84 + wealth_creep * 0.20,
                np.where(
                    # C3: Moderate living (puts extra into tuition/upskilling)
                    is_C3, base_living * 0.94 + wealth_creep * 0.45,
                    np.where(
                        # C4: Disciplined asset compounder
                        is_C4, base_living * 0.86 + wealth_creep * 0.35,
                        # C5: Status signaler (high fixed image burn)
                        base_living * 1.38 + np.maximum(after_tax_income - base_living, 0.0) * 0.36 + wealth_creep * 0.85
                    )
                )
            )
        )
        c1_impulse = np.where(is_C1, 650.0 * pl, 0.0)
        cash -= (living_cost + c1_impulse)

        # Random US medical / emergency bill (~1.8%/quarter)
        med_shock = rng.random(N) < 0.018
        med_bill = np.where(med_shock, rng.lognormal(np.log(12_000.0), 0.55, size=N) * pl, 0.0)
        med_bill = np.where(is_S2, med_bill * 0.68, med_bill)  # Tribal mutual aid
        cash -= med_bill

        # Cover cash deficit: safe -> risk -> bad_debt
        deficit = np.maximum(-cash, 0.0)
        if np.any(deficit > 0):
            from_safe = np.minimum(safe_assets, deficit)
            safe_assets -= from_safe
            cash += from_safe
            deficit -= from_safe

            need_risk = deficit > 0
            sell_gross = np.minimum(risk_assets, deficit / 0.92)
            risk_assets -= np.where(need_risk, sell_gross, 0.0)
            cash += np.where(need_risk, sell_gross * 0.92, 0.0)
            deficit = np.maximum(-cash, 0.0)

            bad_debt += deficit
            cash = np.maximum(cash, 0.0)

        # ------------------------------------------------------------
        # 8. SURPLUS DEPLOYMENT & LEVERAGE REBALANCING
        # ------------------------------------------------------------
        min_buf = np.where(is_R1, 5.5 * base_living, np.where(is_R2, 2.5 * base_living, 0.5 * base_living))
        min_buf = np.where(is_C2, np.maximum(min_buf, 4.0 * base_living), min_buf)

        # Pay toxic 22% bad_debt first
        spare_bad = np.maximum(cash - base_living * 0.5, 0.0)
        pay_bad = np.minimum(bad_debt, spare_bad)
        bad_debt -= pay_bad
        cash -= pay_bad

        # Pay good debt if R1 or W2 student loan
        spare_good = np.maximum(cash - min_buf, 0.0)
        pay_good_target = np.where(is_R1, good_debt, np.where(is_W2 & (good_debt > 0), good_debt * 0.08, 0.0))
        pay_good = np.minimum(pay_good_target, spare_good)
        good_debt -= pay_good
        cash -= pay_good

        # Deploy surplus cash according to C & R (respecting C2's cash-saving preference!)
        surplus = np.maximum(cash - min_buf, 0.0)
        risk_share = np.where(
            is_C2, np.where(is_R1, 0.12, np.where(is_R2, 0.25, 0.45)),   # C2 keeps majority in safe cash/CDs!
            np.where(is_C4, 0.92, np.where(is_C3, 0.72, np.where(is_C5, 0.65, 0.40)))
        )
        risk_share = np.where(is_R1, np.minimum(risk_share, 0.35), risk_share)
        risk_share = np.where(is_R3 & (~is_C2), np.maximum(risk_share, 0.88), risk_share)

        to_risk = surplus * risk_share
        risk_assets += to_risk
        safe_assets += (surplus - to_risk)
        cash -= surplus

        # Collateralized Leverage (R2 moderate ~1.5x, R3 aggressive ~2.9x)
        investable_eq = risk_assets + safe_assets - good_debt
        target_ltv = np.where(
            is_R3 & (credit >= 600) & (bad_debt < 1_000.0 * pl) & (~is_C2),
            0.65,  # ~2.85x gross leverage -> high upside AND real margin-call risk!
            np.where(
                is_R2 & (credit >= 670) & (bad_debt < 1_000.0 * pl) & (~is_C2),
                0.34,  # ~1.5x prudent leverage
                0.0
            )
        )
        desired_debt = np.where(
            (target_ltv > 0) & (investable_eq > 15_000.0 * pl),
            investable_eq * (target_ltv / (1.0 - target_ltv)),
            0.0
        )
        new_borrow = np.minimum(np.maximum(desired_debt - good_debt, 0.0) * 0.35, np.maximum(investable_eq * 1.4, 0.0))
        good_debt += new_borrow
        risk_assets += new_borrow

        # ------------------------------------------------------------
        # 9. CHAPTER 7 BANKRUPTCY CHECK
        # ------------------------------------------------------------
        nw_end = compute_net_worth()
        insolvent = (~student_grace) & (
            (nw_end < -45_000.0 * pl) | ((bad_debt > 55_000.0 * pl) & (nw_end < -15_000.0 * pl))
        )
        if np.any(insolvent):
            bankruptcies += insolvent.astype(np.int32)
            cash = np.where(insolvent, 3_000.0 * pl, cash)
            safe_assets = np.where(insolvent, 0.0, safe_assets)
            risk_assets = np.where(insolvent, 0.0, risk_assets)
            biz_val = np.where(insolvent, 0.0, biz_val)
            biz_active = biz_active & (~insolvent)
            biz_age = np.where(insolvent, 0, biz_age)
            good_debt = np.where(insolvent, 0.0, good_debt)
            bad_debt = np.where(insolvent, 0.0, bad_debt)
            credit = np.where(insolvent, 450.0, credit)
            net_cap = np.where(insolvent, np.maximum(net_cap * 0.78, 0.55), net_cap)

        if record_history and ((t + 1) % 4 == 0):
            record_snapshot((t + 1) // 4, pl, reg)

    final_pl = macro["price_level"][-1]
    final_nw_real = compute_net_worth() / final_pl

    return {
        "seed": seed,
        "final_pl": float(final_pl),
        "final_nw_real": final_nw_real,
        "arch_id": arch_id,
        "W": W, "R": R, "S": S, "C": C,
        "bankruptcies": bankruptcies,
        "sec_penalties": sec_penalties,
        "margin_calls": margin_calls,
        "ventures_started": ventures_started,
        "ventures_failed": ventures_failed,
        "exits_count": exits_count,
        "final_credit": credit,
        "final_skill": skill,
        "final_net_cap": net_cap,
        "macro": macro,
        "history": history,
    }


def main():
    t0 = time.time()
    arch_df = build_archetype_table()
    seeds = get_seeds()
    agents_per_arch = get_agents_per_arch(50)

    all_nw, all_arch, all_bk, all_mc, all_sec, all_cr = [], [], [], [], [], []
    all_t10, all_t1, all_t01, all_b25 = [], [], [], []

    flagship_history = None
    world_summaries = []

    for i, s in enumerate(seeds):
        res = run_single_world(seed=s, agents_per_arch=agents_per_arch, T=160, record_history=(i == 0))
        nw = res["final_nw_real"]
        p90 = np.percentile(nw, 90)
        p99 = np.percentile(nw, 99)
        p999 = np.percentile(nw, 99.9)
        p25 = np.percentile(nw, 25)

        all_nw.append(nw)
        all_arch.append(res["arch_id"])
        all_bk.append(res["bankruptcies"] > 0)
        all_mc.append(res["margin_calls"] > 0)
        all_sec.append(res["sec_penalties"] > 0)
        all_cr.append(res["final_credit"])
        all_t10.append(nw >= p90)
        all_t1.append(nw >= p99)
        all_t01.append(nw >= p999)
        all_b25.append(nw <= p25)

        w_pos = np.sort(np.maximum(nw, 0.0))
        N = len(w_pos)
        tot = w_pos.sum() + 1e-9
        gini = (2.0 * np.sum(np.arange(1, N + 1) * w_pos) / (N * tot)) - (N + 1) / N
        reg_counts = np.bincount(res["macro"]["regimes"], minlength=4)
        world_summaries.append({
            "seed": s,
            "final_price_level": round(res["final_pl"], 2),
            "recession_quarters": int(reg_counts[3]),
            "boom_quarters": int(reg_counts[1]),
            "hike_quarters": int(reg_counts[2]),
            "median_nw_real": round(float(np.median(nw)), 0),
            "mean_nw_real": round(float(np.mean(nw)), 0),
            "p90_real": round(float(p90), 0),
            "p99_real": round(float(p99), 0),
            "max_nw_real": round(float(np.max(nw)), 0),
            "gini": round(float(gini), 4),
            "top1_wealth_share": round(float(w_pos[int(0.99 * N):].sum() / tot), 4),
            "top10_wealth_share": round(float(w_pos[int(0.90 * N):].sum() / tot), 4),
            "bottom50_wealth_share": round(float(w_pos[:int(0.50 * N)].sum() / tot), 4),
            "overall_bankruptcy_rate": round(float(np.mean(res["bankruptcies"] > 0)), 4),
        })
        if i == 0:
            flagship_history = res["history"]

    nw_all = np.concatenate(all_nw)
    arch_all = np.concatenate(all_arch)
    bk_all = np.concatenate(all_bk)
    mc_all = np.concatenate(all_mc)
    sec_all = np.concatenate(all_sec)
    cr_all = np.concatenate(all_cr)
    t10_all = np.concatenate(all_t10)
    t1_all = np.concatenate(all_t1)
    t01_all = np.concatenate(all_t01)
    b25_all = np.concatenate(all_b25)

    stats = []
    for aid in range(300):
        m = (arch_all == aid)
        w = nw_all[m]
        stats.append({
            "arch_id": aid,
            "n_lifetimes": int(m.sum()),
            "median_nw": float(np.median(w)),
            "mean_nw": float(np.mean(w)),
            "p25_nw": float(np.percentile(w, 25)),
            "p75_nw": float(np.percentile(w, 75)),
            "p90_nw": float(np.percentile(w, 90)),
            "p99_nw": float(np.percentile(w, 99)),
            "max_nw": float(np.max(w)),
            "top10_rate": float(np.mean(t10_all[m])),
            "top1_rate": float(np.mean(t1_all[m])),
            "top01_rate": float(np.mean(t01_all[m])),
            "bottom25_rate": float(np.mean(b25_all[m])),
            "bankruptcy_rate": float(np.mean(bk_all[m])),
            "margin_call_rate": float(np.mean(mc_all[m])),
            "sec_penalty_rate": float(np.mean(sec_all[m])),
            "avg_credit": float(np.mean(cr_all[m])),
        })

    res_df = arch_df.merge(pd.DataFrame(stats), on="arch_id")
    res_df["rank_median"] = res_df["median_nw"].rank(ascending=False).astype(int)
    res_df["rank_mean"] = res_df["mean_nw"].rank(ascending=False).astype(int)
    res_df["rank_top1"] = res_df["top1_rate"].rank(ascending=False, method="min").astype(int)
    res_df["rank_top10"] = res_df["top10_rate"].rank(ascending=False, method="min").astype(int)

    res_df.to_csv(os.path.join(OUT_DIR, "archetypes_300_results.csv"), index=False, encoding="utf-8-sig")

    dim_summaries = {}
    for col, zh_col in [("W_code", "W_zh"), ("R_code", "R_zh"), ("S_code", "S_zh"), ("C_code", "C_zh")]:
        rows = []
        for code, grp in res_df.groupby(col):
            aids = grp["arch_id"].values
            mask = np.isin(arch_all, aids)
            w = nw_all[mask]
            rows.append({
                "code": code,
                "name_zh": grp[zh_col].iloc[0],
                "median_nw": round(float(np.median(w)), 0),
                "mean_nw": round(float(np.mean(w)), 0),
                "p90_nw": round(float(np.percentile(w, 90)), 0),
                "max_nw": round(float(np.max(w)), 0),
                "top10_rate": round(float(np.mean(t10_all[mask])), 4),
                "top1_rate": round(float(np.mean(t1_all[mask])), 4),
                "top01_rate": round(float(np.mean(t01_all[mask])), 4),
                "bankruptcy_rate": round(float(np.mean(bk_all[mask])), 4),
            })
        dim_summaries[col] = rows

    summary = {
        "total_lifetimes": int(len(nw_all)),
        "worlds": world_summaries,
        "dimensions": dim_summaries,
        "top15_by_median": res_df.sort_values("median_nw", ascending=False).head(15)[
            ["rank_median", "code", "label_zh", "median_nw", "mean_nw", "p90_nw", "max_nw", "top10_rate", "top1_rate", "bankruptcy_rate"]
        ].to_dict(orient="records"),
        "top15_by_top1_rate": res_df.sort_values(["top1_rate", "top01_rate", "max_nw"], ascending=False).head(15)[
            ["rank_top1", "code", "label_zh", "top1_rate", "top01_rate", "max_nw", "median_nw", "mean_nw", "bankruptcy_rate"]
        ].to_dict(orient="records"),
        "top15_by_mean": res_df.sort_values("mean_nw", ascending=False).head(15)[
            ["rank_mean", "code", "label_zh", "mean_nw", "median_nw", "max_nw", "top1_rate", "bankruptcy_rate"]
        ].to_dict(orient="records"),
        "bottom10_by_median": res_df.sort_values("median_nw", ascending=True).head(10)[
            ["rank_median", "code", "label_zh", "median_nw", "mean_nw", "bankruptcy_rate", "bottom25_rate"]
        ].to_dict(orient="records"),
    }

    with open(os.path.join(OUT_DIR, "simulation_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    with open(os.path.join(OUT_DIR, "flagship_history.json"), "w", encoding="utf-8") as f:
        json.dump(flagship_history, f)

    elapsed = time.time() - t0
    print(f"Done! Simulated {len(nw_all):,} lifetimes (5 worlds x {300 * agents_per_arch:,} agents x 40 years) in {elapsed:.2f}s.\n")

    print("=== MACRO WORLD SUMMARIES (Real 2025 USD at Age 65) ===")
    for ws in world_summaries:
        print(ws)

    print("\n=== DIMENSION MARGINALS ===")
    for dim, rows in dim_summaries.items():
        print(f"\n[{dim}]")
        for r in rows:
            print(f"  {r['code']} {r['name_zh']:6s} | Median: ${r['median_nw']:>10,.0f} | Mean: ${r['mean_nw']:>11,.0f} | Top10%: {r['top10_rate']*100:5.1f}% | Top1%: {r['top1_rate']*100:5.2f}% | Top0.1%: {r['top01_rate']*100:5.2f}% | 破产率: {r['bankruptcy_rate']*100:5.1f}%")

    print("\n=== TOP 10 稳赢榜 (BY MEDIAN NET WORTH) ===")
    for r in summary["top15_by_median"][:10]:
        print(f"  #{r['rank_median']:2d} {r['code']} {r['label_zh']:24s} | Median: ${r['median_nw']:>11,.0f} | Mean: ${r['mean_nw']:>12,.0f} | Top10%: {r['top10_rate']*100:5.1f}% | Top1%: {r['top1_rate']*100:5.1f}% | 破产率: {r['bankruptcy_rate']*100:4.1f}%")

    print("\n=== TOP 10 首富制造机榜 (BY TOP 1% RATE) ===")
    for r in summary["top15_by_top1_rate"][:10]:
        print(f"  #{r['rank_top1']:2d} {r['code']} {r['label_zh']:24s} | Top1%: {r['top1_rate']*100:5.1f}% | Top0.1%: {r['top01_rate']*100:5.2f}% | Max: ${r['max_nw']:>13,.0f} | Median: ${r['median_nw']:>11,.0f} | 破产率: {r['bankruptcy_rate']*100:4.1f}%")

    print("\n=== TOP 10 群体均值榜 (BY MEAN NET WORTH) ===")
    for r in summary["top15_by_mean"][:10]:
        print(f"  #{r['rank_mean']:2d} {r['code']} {r['label_zh']:24s} | Mean: ${r['mean_nw']:>12,.0f} | Median: ${r['median_nw']:>11,.0f} | Max: ${r['max_nw']:>13,.0f} | Top1%: {r['top1_rate']*100:5.1f}% | 破产率: {r['bankruptcy_rate']*100:4.1f}%")

    print("\n=== BOTTOM 10 最惨垫底榜 (BY MEDIAN NET WORTH) ===")
    for r in summary["bottom10_by_median"]:
        print(f"  #{r['rank_median']:3d} {r['code']} {r['label_zh']:24s} | Median: ${r['median_nw']:>10,.0f} | Mean: ${r['mean_nw']:>11,.0f} | 破产率: {r['bankruptcy_rate']*100:5.1f}%")


if __name__ == "__main__":
    main()
