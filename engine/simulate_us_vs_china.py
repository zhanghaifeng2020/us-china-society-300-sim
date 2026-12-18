#!/usr/bin/env python3
"""
Head-to-Head Institutional Comparison: Modern US Society vs Modern China Society
EXACT SAME 300 Human Strategy Archetypes (5 Career x 3 Risk x 4 Social x 5 Allocation)
Running both World A (Fair 50,000 real-unit start) and World B (Real Inequality start)
across 5 independent 40-year macro histories (75,000 lifetimes each -> 300,000 total lifetimes!).

All values are denominated in Purchasing-Power-Parity (PPP) Real Units (1 unit = $1 US PPP ≈ ¥4 RMB),
so initial real endowments are 100% IDENTICAL between US and China — isolating PURE INSTITUTIONAL RULES:

Key Structural Differences Grounded in Empirical Economics (China vs US):
1. Tax & Tuition Structure:
   - Lower effective W-2 tax on low/middle brackets, steep 45% top marginal bracket.
   - Much lower W2 professional schooling/certification tuition (~35% of US med/law debt),
     slightly lower W2 top-end salary multiple than US physicians/BigLaw.
2. Employment & Social Safety Floor:
   - W1 steady employment (SOE/civil service/stable corp) has ~45% lower layoff risk than US at-will jobs.
   - Basic universal healthcare sharply lowers catastrophic out-of-pocket medical shock tail vs US.
3. Bankruptcy & Debt Enforcement (HUGE Institutional Contrast!):
   - US: Chapter 7 personal bankruptcy discharges unsecured debt cleanly -> fresh restart!
   - China: No broad personal bankruptcy discharge; severe insolvency triggers "失信限高" (debt workout +
     30% income garnishment + 5-year credit/leverage/directorship ban + slow partial restructuring).
4. Capital Markets & Real Assets:
   - US: Steady S&P 500 bull compounding (~9.7% nominal, moderate vol), deep VC/IPO exit market.
   - China: Higher equity volatility ("牛短熊长", higher dispersion, slightly lower passive index Sharpe),
     lower passive alpha for retail W4, narrower VC/IPO exit channel, stronger rapid-growth boom windows
     followed by slower-growth/low-inflation structural transition.
5. Social Trust & Network Architecture (差序格局 vs 陌生人契约):
   - S2 熟人抱团 (Strong-tie / Guanxi circle): Stronger mutual aid (-45% shock damage), higher deal synergy
     & higher network ceiling than US tribal circles (especially amplified by family tier in World B!).
   - S3 开放信用: Still highly valuable in modern platform/urban economy, but slightly higher cross-tier
     trust friction than mature US institutional credit markets.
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

from simulate_us_society import (
    OUT_DIR,
    CAREER_NAMES,
    RISK_NAMES,
    SOCIAL_NAMES,
    ALLOC_NAMES,
    build_archetype_table,
)
from simulate_world_b_comparison import TIER_NAMES


def cn_income_tax_quarterly(gross_q: np.ndarray, price_level: float) -> np.ndarray:
    """
    Modern China individual income tax + employee social insurance (PPP-normalized units).
    Lower burden on low/middle incomes than US Fed+FICA+State, steep top brackets up to 45%.
    """
    ann = np.maximum(gross_q * 4.0, 0.0) / price_level
    tax_ann = np.zeros_like(ann)
    # Basic exemption + low employee social contribution (~8% on base)
    tax_ann += np.minimum(ann, 20_000.0) * 0.06
    tax_ann += np.clip(ann - 20_000.0, 0.0, 55_000.0) * 0.14
    tax_ann += np.clip(ann - 75_000.0, 0.0, 100_000.0) * 0.25
    tax_ann += np.clip(ann - 175_000.0, 0.0, 180_000.0) * 0.35
    tax_ann += np.maximum(ann - 355_000.0, 0.0) * 0.45
    return (tax_ann * price_level) / 4.0


def generate_china_macro_path(rng: np.random.Generator, T: int = 160):
    """
    40-year China-style macro path (160 quarters):
      0 = Steady Growth / Structural Normal (~52%)
      1 = High-Growth Policy/Industry Boom (~20%)  (strong GDP & startup surge, volatile equity rally)
      2 = Regulatory Tightening / Deleveraging (~16%) (credit squeeze, asset drawdown)
      3 = Deflationary Slowdown / Asset Bust (~12%) (low inflation, weak equity/property, tight liquidity)
    Equity market reflects higher volatility ("牛短熊长") vs US S&P 500.
    """
    P = np.array([
        [0.82, 0.08, 0.06, 0.04],
        [0.20, 0.66, 0.09, 0.05],
        [0.24, 0.04, 0.62, 0.10],
        [0.28, 0.05, 0.07, 0.60],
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
        if r == 0:  # Steady growth
            infl_q[t] = max(0.000, rng.normal(0.0045, 0.0016))   # ~1.8%/yr
            rf_q[t] = max(0.002, rng.normal(0.0075, 0.0015))     # ~3.0%/yr deposits/bonds
            eq_ret_q[t] = rng.normal(0.0155, 0.062)              # ~6.3%/yr nominal, HIGHER vol than US!
            gdp_mult[t] = 1.00
        elif r == 1:  # Policy / Industry Boom
            infl_q[t] = max(0.002, rng.normal(0.0085, 0.0022))   # ~3.4%/yr
            rf_q[t] = max(0.002, rng.normal(0.0060, 0.0015))     # ~2.4%/yr
            eq_ret_q[t] = rng.normal(0.0620, 0.095)              # explosive short bull rallies!
            gdp_mult[t] = 1.18
        elif r == 2:  # Regulatory Tightening / Deleveraging
            infl_q[t] = max(0.001, rng.normal(0.0055, 0.0020))
            rf_q[t] = max(0.006, rng.normal(0.0115, 0.0020))     # ~4.7%/yr tighter credit
            eq_ret_q[t] = rng.normal(-0.032, 0.082)              # sharp equity/asset drawdown
            gdp_mult[t] = 0.92
        else:  # Deflationary Slowdown / Asset Bust
            infl_q[t] = rng.normal(0.0005, 0.0020)               # near-zero / slight deflation
            rf_q[t] = max(0.002, rng.normal(0.0045, 0.0012))     # low rates ~1.8%
            eq_ret_q[t] = rng.normal(-0.065, 0.095)              # prolonged bear / property drag
            gdp_mult[t] = 0.84

    price_level = np.cumprod(1.0 + infl_q)
    return {
        "regimes": regimes,
        "infl_q": infl_q,
        "rf_q": rf_q,
        "eq_ret_q": eq_ret_q,
        "gdp_mult": gdp_mult,
        "price_level": price_level,
    }


def run_china_world(seed: int, mode: str = "A", agents_per_arch: int = 50, T: int = 160, record_history: bool = False):
    """
    mode = "A": Fair 50,000 PPP-unit start (identical to US World A)
    mode = "B": Stratified 5-tier unequal start (identical distribution to US World B)
    """
    rng = np.random.default_rng(seed)
    macro = generate_china_macro_path(rng, T)

    N_arch = 300
    N = N_arch * agents_per_arch
    arch_id = np.repeat(np.arange(N_arch, dtype=np.int32), agents_per_arch)

    C = arch_id % 5
    S = (arch_id // 5) % 4
    R = (arch_id // 20) % 3
    W = (arch_id // 60) % 5

    tier_pattern = build_tier_pattern(agents_per_arch)
    origin_tier = np.tile(tier_pattern, N_arch) if mode == "B" else np.zeros(N, dtype=np.int32)

    if mode == "A":
        cash = np.full(N, 30_000.0, dtype=np.float64)
        safe_assets = np.full(N, 10_000.0, dtype=np.float64)
        risk_assets = np.full(N, 10_000.0, dtype=np.float64)
        good_debt = np.zeros(N, dtype=np.float64)
        bad_debt = np.zeros(N, dtype=np.float64)
        credit = np.full(N, 700.0, dtype=np.float64)
        net_cap = np.ones(N, dtype=np.float64)
        status = np.ones(N, dtype=np.float64)
    else:
        init_rng = np.random.default_rng(seed + 100_000)
        cash = np.zeros(N, dtype=np.float64)
        safe_assets = np.zeros(N, dtype=np.float64)
        risk_assets = np.zeros(N, dtype=np.float64)
        good_debt = np.zeros(N, dtype=np.float64)
        bad_debt = np.zeros(N, dtype=np.float64)

        m0, m1, m2, m3, m4 = (origin_tier == 0), (origin_tier == 1), (origin_tier == 2), (origin_tier == 3), (origin_tier == 4)
        cash[m0] = init_rng.uniform(1_500.0, 5_000.0, size=m0.sum())
        good_debt[m0] = init_rng.uniform(3_000.0, 22_000.0, size=m0.sum())
        bad_debt[m0] = init_rng.uniform(0.0, 5_000.0, size=m0.sum())

        nw1 = init_rng.uniform(5_000.0, 35_000.0, size=m1.sum())
        cash[m1], safe_assets[m1], risk_assets[m1] = nw1 * 0.65, nw1 * 0.20, nw1 * 0.15

        nw2 = init_rng.uniform(60_000.0, 180_000.0, size=m2.sum())
        cash[m2], safe_assets[m2], risk_assets[m2] = nw2 * 0.35, nw2 * 0.25, nw2 * 0.40

        nw3 = init_rng.uniform(350_000.0, 1_200_000.0, size=m3.sum())
        cash[m3], safe_assets[m3], risk_assets[m3] = nw3 * 0.18, nw3 * 0.22, nw3 * 0.60

        nw4 = init_rng.uniform(3_000_000.0, 12_000_000.0, size=m4.sum())
        cash[m4], safe_assets[m4], risk_assets[m4] = nw4 * 0.12, nw4 * 0.18, nw4 * 0.70

        credit = np.select([m0, m1, m2, m3, m4], [620.0, 680.0, 725.0, 760.0, 790.0])
        # Family guanxi network starts slightly more stratified in China World B
        net_cap = np.select([m0, m1, m2, m3, m4], [0.78, 0.95, 1.25, 1.75, 2.55])
        status = np.select([m0, m1, m2, m3, m4], [0.75, 0.95, 1.25, 1.85, 2.80])

    init_nw = cash + safe_assets + risk_assets - good_debt - bad_debt

    biz_val = np.zeros(N, dtype=np.float64)
    biz_age = np.zeros(N, dtype=np.int32)
    biz_active = np.zeros(N, dtype=bool)
    skill = np.ones(N, dtype=np.float64)

    # China-specific debt restriction ("失信限高" quarters remaining, vs US instant Chapter 7 discharge!)
    restricted_q = np.zeros(N, dtype=np.int32)
    insolvency_events = np.zeros(N, dtype=np.int32)
    sec_penalties = np.zeros(N, dtype=np.int32)
    margin_calls = np.zeros(N, dtype=np.int32)

    talent = np.clip(rng.normal(1.0, 0.07, size=N), 0.78, 1.25)

    is_W1, is_W2, is_W3, is_W4, is_W5 = (W == 0), (W == 1), (W == 2), (W == 3), (W == 4)
    is_R1, is_R2, is_R3 = (R == 0), (R == 1), (R == 2)
    is_S1, is_S2, is_S3, is_S4 = (S == 0), (S == 1), (S == 2), (S == 3)
    is_C1, is_C2, is_C3, is_C4, is_C5 = (C == 0), (C == 1), (C == 2), (C == 3), (C == 4)

    e_social = np.where(is_S1, 0.00, np.where(is_S2, 0.08, np.where(is_S3, 0.11, 0.10)))
    e_learn = np.where(is_C3, 0.12, np.where(is_W2, 0.08, 0.03))
    e_work = np.clip(1.0 - e_social - e_learn, 0.65, 1.00)
    solo_ic_bonus = np.where(is_S1, 1.06, 1.00)

    history = None
    if record_history:
        history = {"years": [], "gini": [], "top10_share": [], "w_median_real": [], "s_median_real": []}

    def compute_net_worth():
        return cash + safe_assets + risk_assets + biz_val - good_debt - bad_debt

    def record_snapshot(yr, pl):
        nw_real = compute_net_worth() / pl
        w_pos = np.sort(np.maximum(nw_real, 0.0))
        tot = w_pos.sum() + 1e-9
        gini = (2.0 * np.sum(np.arange(1, N + 1) * w_pos) / (N * tot)) - (N + 1) / N
        history["years"].append(yr)
        history["gini"].append(float(gini))
        history["top10_share"].append(float(w_pos[int(0.90 * N):].sum() / tot))
        history["w_median_real"].append([float(np.median(nw_real[W == k])) for k in range(5)])
        history["s_median_real"].append([float(np.median(nw_real[S == k])) for k in range(4)])

    if record_history:
        record_snapshot(0, 1.0)

    # ============================================================
    # 160-QUARTER CHINA INSTITUTIONAL SIMULATION LOOP
    # ============================================================
    for t in range(T):
        reg = macro["regimes"][t]
        pl = macro["price_level"][t]
        rf = macro["rf_q"][t]
        eq_ret = macro["eq_ret_q"][t]
        gdp = macro["gdp_mult"][t]

        restricted_q = np.maximum(restricted_q - 1, 0)
        is_restricted = restricted_q > 0

        nw = compute_net_worth()

        # 1. Endogenous crowding
        active_biz_frac = biz_active.mean()
        biz_crowd = np.clip(1.06 - 0.55 * active_biz_frac, 0.85, 1.05)

        tot_pos_nw = np.maximum(nw, 0.0).sum() + 1e-9
        w4_share = np.maximum(nw[is_W4], 0.0).sum() / tot_pos_nw
        w4_crowd = np.clip(1.05 - 0.45 * w4_share, 0.82, 1.04)

        w5_share = np.maximum(nw[is_W5], 0.0).sum() / tot_pos_nw
        w5_crowd = np.clip(1.05 - 0.50 * w5_share, 0.80, 1.05)

        # 2. Skill, credit & network (Guanxi S2 stronger than US!)
        skill_decay = 0.0055 if reg != 1 else 0.0085
        diminish = np.clip(1.0 - (skill - 1.0) / 3.0, 0.15, 1.0)
        skill_gain = e_learn * 0.135 * diminish * talent
        w2_train = is_W2 & (t < 12)  # 3 years master/specialist training (shorter & cheaper than US 4+yr med/law!)
        skill_gain = np.where(w2_train, skill_gain + 0.060 * talent, skill_gain)

        c3_cost = np.where(is_C3, 1_100.0 * pl, 0.0)
        c3_can_pay = is_C3 & (cash > c3_cost + 2_000.0 * pl)
        cash -= np.where(c3_can_pay, c3_cost, 0.0)
        skill_gain = np.where(c3_can_pay, skill_gain + 0.028 * diminish * talent, skill_gain)
        skill = np.clip(skill * (1.0 - skill_decay) + skill_gain, 0.65, 3.20)

        credit_drift = np.where(is_S3, 2.0, np.where(is_S2, 1.6, np.where(is_S1, 0.4, -0.4)))
        debt_drag = np.where((bad_debt > 6_000.0 * pl) | is_restricted, -4.5, 0.0)
        credit = np.clip(credit + credit_drift + debt_drag, 300.0, 850.0)

        # Social capital in China: S2 (Strong-tie Guanxi) grows faster & reaches higher ceiling than in US!
        # S3 (Open Credit) also grows solidly in urban/digital economy, slightly slower cross-tier than US.
        s3_gain = np.where(is_S3 & (credit >= 670), 0.025 * (1.0 + 0.18 * np.log1p(status)), 0.006)
        s2_gain = np.where(is_S2 & (credit >= 640), 0.028 * (1.0 + 0.22 * np.log1p(status)), 0.010)
        s4_gain = np.where(is_S4 & (credit >= 600), 0.026 * (1.0 + 0.28 * status), -0.028)
        s1_gain = np.where(is_S1, -0.007, 0.0)
        c5_net_boost = np.where(is_C5, 0.030, 0.0)  # "面子/体面" opens doors slightly stronger in China!

        net_cap = np.clip(
            net_cap * 0.990 + np.where(is_S3, s3_gain, 0.0) + np.where(is_S2, s2_gain, 0.0) + np.where(is_S4, s4_gain, 0.0) + s1_gain + c5_net_boost,
            0.55, 5.2
        )
        if mode == "A":
            net_cap = np.where(is_S2, np.minimum(net_cap, 3.3), net_cap)  # Much higher Guanxi ceiling than US (2.1)!
        else:
            s2_cap = np.select(
                [origin_tier == 0, origin_tier == 1, origin_tier == 2, origin_tier == 3, origin_tier == 4],
                [2.2, 2.7, 3.4, 4.2, 5.0]
            )
            net_cap = np.where(is_S2, np.minimum(net_cap, s2_cap), net_cap)
        net_cap = np.where(is_S1, np.minimum(net_cap, 1.10), net_cap)

        real_nw_pos = np.maximum(nw / pl, 0.0)
        wealth_status = 0.7 + 0.35 * np.log1p(real_nw_pos / 50_000.0)
        status = np.where(is_C5, wealth_status * 1.60 + 0.60, wealth_status)

        # 3. Pairwise Social-Economic Matching (China: Strong-tie S2 synergy elevated!)
        match_score = 0.52 * np.log1p(status) + 0.48 * np.log1p(net_cap) + rng.normal(0.0, 0.50, size=N)
        order = np.argsort(match_score)
        p1, p2 = order[0::2], order[1::2]

        deal_bonus = np.zeros(N, dtype=np.float64)
        s_a, s_b = S[p1], S[p2]
        cr_a, cr_b = credit[p1], credit[p2]
        nc_a, nc_b = net_cap[p1], net_cap[p2]
        sk_a, sk_b = skill[p1], skill[p2]
        c5_a, c5_b = is_C5[p1], is_C5[p2]

        base_deal = 2_200.0 * pl * gdp * np.sqrt(sk_a * sk_b) * (np.sqrt(nc_a * nc_b) ** 1.15)
        both_social = (s_a != 0) & (s_b != 0)
        both_trust = both_social & (s_a != 3) & (s_b != 3)

        # In China: S2+S2 strong-tie circle has HIGH trust & resource sharing (1.35x vs 0.75x in US);
        # S3+S3 open credit is solid (1.25x vs 1.45x in US).
        syn = np.where((s_a == 1) & (s_b == 1), 1.38,
              np.where((s_a == 2) & (s_b == 2), 1.25, 1.05))
        gain_trust = np.where(both_trust, base_deal * syn, 0.0)
        deal_bonus[p1] += gain_trust
        deal_bonus[p2] += gain_trust
        credit[p1] += np.where(both_trust & ((s_a == 2) | (s_a == 1)), 1.2, 0.0)
        credit[p2] += np.where(both_trust & ((s_b == 2) | (s_b == 1)), 1.2, 0.0)

        # S4 Machiavellian exploitation (slightly faster word-of-mouth exposure among S2, masked by C5 面子)
        eff_cr_a = cr_a + np.where(c5_a, 58.0, 0.0)
        eff_cr_b = cr_b + np.where(c5_b, 58.0, 0.0)
        a_exp_b = both_social & (s_a == 3) & (s_b != 3) & (eff_cr_a > 580.0)
        b_exp_a = both_social & (s_b == 3) & (s_a != 3) & (eff_cr_b > 580.0)

        deal_bonus[p1] += np.where(a_exp_b, base_deal * 1.90, 0.0)
        deal_bonus[p2] -= np.where(a_exp_b, base_deal * 0.42, 0.0)
        exp_a = a_exp_b & (rng.random(len(p1)) < np.where(c5_a, 0.36, 0.56))
        credit[p1] -= np.where(exp_a, 26.0, 4.0)

        deal_bonus[p2] += np.where(b_exp_a, base_deal * 1.90, 0.0)
        deal_bonus[p1] -= np.where(b_exp_a, base_deal * 0.42, 0.0)
        exp_b = b_exp_a & (rng.random(len(p1)) < np.where(c5_b, 0.36, 0.56))
        credit[p2] -= np.where(exp_b, 26.0, 4.0)

        both_s4 = (s_a == 3) & (s_b == 3)
        deal_bonus[p1] -= np.where(both_s4, base_deal * 0.15, 0.0)
        deal_bonus[p2] -= np.where(both_s4, base_deal * 0.15, 0.0)
        credit = np.clip(credit, 300.0, 850.0)

        # 4. Career Income Engine (China institutional parameters!)
        w2_gross = np.zeros(N, dtype=np.float64)
        cg_realized = np.zeros(N, dtype=np.float64)

        # Layoff risk: W1 (体制内/国企/稳健大厂) ~45% MORE stable than US at-will jobs!
        layoff_p = np.where(is_W1, 0.0065, np.where(is_W2, 0.0055, np.where(is_W4, 0.015, 0.0)))
        if reg == 3:
            layoff_p = layoff_p * 2.4
        elif reg == 2:
            layoff_p = layoff_p * 1.5
        layoff_p = layoff_p * np.where(is_S2, 0.55, 1.0) * np.clip(1.22 - 0.14 * skill, 0.55, 1.15)
        laid_off = rng.random(N) < layoff_p

        # W1: Steady Job (stable, good social benefits, moderate ceiling)
        w1_earn = 16_500.0 * pl * (0.70 + 0.30 * gdp) * (skill ** 0.72) * (0.82 + 0.22 * np.minimum(net_cap, 3.2)) * (e_work / 0.88) * solo_ic_bonus * talent
        w1_earn = np.where(laid_off, w1_earn * 0.45, w1_earn)
        w2_gross += np.where(is_W1, w1_earn, 0.0)

        # W2: Deep Specialist (low tuition ~$1,200/q vs US $3,500/q! High stability, slightly lower US top-end doctor ceiling)
        w2_early = 11_500.0 * pl * talent
        w2_tuition = np.where(w2_train, 1_200.0 * pl, 0.0)
        rep_factor = np.clip(0.80 + 0.28 * (credit - 500.0) / 350.0, 0.70, 1.12)
        w2_mature = 27_800.0 * pl * (0.78 + 0.22 * gdp) * (skill ** 0.88) * (0.80 + 0.24 * np.minimum(net_cap, 3.4)) * rep_factor * (e_work / 0.84) * solo_ic_bonus * talent
        w2_mature = np.where(laid_off, w2_mature * 0.50, w2_mature)
        w2_gross += np.where(is_W2, np.where(t < 12, w2_early, w2_mature), 0.0)

        pay_tuit_cash = np.minimum(np.maximum(cash - 2_000.0 * pl, 0.0), w2_tuition)
        cash -= pay_tuit_cash
        good_debt += (w2_tuition - pay_tuit_cash)

        # W3: Founder / Entrepreneur in China:
        # - Restricted ("失信限高") agents CANNOT launch new company!
        # - Higher personal joint liability (无限连带责任) on business loans when starting up!
        # - Stronger boom-phase growth in fast China cycles, but narrower VC/IPO exit channel than US!
        liquid_for_biz = cash + 0.60 * safe_assets + np.where(is_C4, 0.45 * np.maximum(risk_assets - good_debt, 0.0), 0.0)
        launch_need = np.where(is_R1, 35_000.0, np.where(is_R2, 20_000.0, 8_000.0)) * pl
        # Guanxi/network + credit unlocks angel/private backing (slightly higher bar than Silicon Valley)
        has_vc_access = is_W3 & (~biz_active) & (~is_restricted) & (credit >= 700) & ((net_cap >= 1.65) | (status >= 2.1))
        can_launch = is_W3 & (~biz_active) & (~is_restricted) & ((liquid_for_biz >= launch_need) | has_vc_access)
        launch_p = np.where(is_R3, 0.58, np.where(is_R2, 0.38, 0.20))
        do_launch = can_launch & (rng.random(N) < launch_p)

        if np.any(do_launch):
            seed_target = np.where(do_launch, np.minimum(np.maximum(liquid_for_biz * np.where(is_R3, 0.58, np.where(is_R2, 0.35, 0.25)), 0.0), 150_000.0 * pl), 0.0)
            take_cash = np.minimum(cash, seed_target)
            cash -= take_cash
            rem = seed_target - take_cash
            take_safe = np.minimum(safe_assets, rem)
            safe_assets -= take_safe
            rem -= take_safe
            take_risk = np.minimum(np.maximum(risk_assets - good_debt, 0.0), rem)
            risk_assets -= take_risk
            seed_eq = take_cash + take_safe + take_risk

            # Smaller non-recourse VC pool than Silicon Valley, MORE personal-guarantee recourse debt (连带担保!)
            vc_seed = np.where(
                has_vc_access,
                (22_000.0 * net_cap + 18_000.0 * status) * pl * np.where(is_R3, 1.45, np.where(is_R2, 1.00, 0.50)),
                6_000.0 * pl * net_cap
            )
            recourse_debt = np.where(do_launch & is_R3, seed_eq * 1.45 + 25_000.0 * pl, np.where(do_launch & is_R2, seed_eq * 0.45, 0.0))
            good_debt += recourse_debt
            init_val = np.where(do_launch, seed_eq * 1.25 + vc_seed + recourse_debt * 0.85, 0.0)
            biz_val = np.where(do_launch, init_val, biz_val)
            biz_active = biz_active | do_launch
            biz_age = np.where(do_launch, 1, biz_age)

        if np.any(biz_active):
            base_fail = np.where(biz_age <= 12, 0.072, np.where(biz_age <= 28, 0.036, 0.018))
            if reg == 3:
                base_fail = base_fail * 2.25
            elif reg == 2:
                base_fail = base_fail * 1.60  # Regulatory/credit tightening hits SMEs harder!
            elif reg == 1:
                base_fail = base_fail * 0.65  # Policy/market boom lifts survival!
            fail_mult = np.where(is_R3, 1.70, np.where(is_R1, 0.65, 0.94))
            fail_mult *= np.clip(1.32 - 0.16 * skill - 0.16 * np.log1p(net_cap), 0.46, 1.35)
            fail_mult *= np.where(is_S1, 1.28, np.where(is_S2, 0.88, 1.0))  # Guanxi helps SMEs survive!
            fail_mult *= np.where(credit < 580, 1.50, 1.0)
            biz_fail = biz_active & (rng.random(N) < np.clip(base_fail * fail_mult, 0.006, 0.45))

            biz_val = np.where(biz_fail, 0.0, biz_val)
            biz_active = biz_active & (~biz_fail)
            biz_age = np.where(biz_fail, 0, biz_age)

            surv = biz_active
            biz_age = np.where(surv, biz_age + 1, biz_age)

            size_drag = np.clip(1.0 - 0.20 * np.log1p(biz_val / (3_500_000.0 * pl)), 0.20, 1.0)
            # In China, both S2 (Guanxi) and S3 (Open credit) help scaling, S1 lone wolf handicapped
            s_biz_mult = np.where(is_S1, 0.74, np.where(is_S2, 1.10, np.where(is_S3, 1.08, 1.00)))
            g_mean = (
                0.041
                + 0.020 * np.log1p(skill)
                + 0.031 * np.log1p(net_cap)
                + 0.017 * np.log1p(status)
                + (0.062 if reg == 1 else (-0.068 if reg == 3 else (-0.030 if reg == 2 else 0.0)))
            ) * biz_crowd * size_drag * s_biz_mult * (e_work / 0.84) * talent
            g_mean = np.where(is_R1, g_mean * 0.58, np.where(is_R3, g_mean * 1.18, g_mean))
            g_sigma = np.where(is_R1, 0.09, np.where(is_R2, 0.22, 0.40))

            g_shock = rng.normal(g_mean, g_sigma, size=N)
            bo_p = np.where(surv & (~is_R1) & (skill > 1.2) & (net_cap > 1.45), 0.025 if reg == 1 else 0.009, 0.0)
            bo_p = np.where(is_R3, bo_p * 1.40, bo_p)
            breakout = rng.random(N) < bo_p
            g_shock = np.where(breakout, g_shock + rng.uniform(0.42, 0.98, size=N) * size_drag, g_shock)

            biz_val = np.where(surv, np.maximum(biz_val * np.exp(g_shock), 0.0), biz_val)

            f_draw = np.where(surv, np.clip(biz_val * 0.030, 10_500.0 * pl, 55_000.0 * pl), 0.0)
            w2_gross += np.where(is_W3 & surv, f_draw, 0.0)
            w2_gross += np.where(is_W3 & (~surv), 12_500.0 * pl * gdp * (skill ** 0.65) * talent, 0.0)

            # Narrower IPO/M&A exit channel than US (3.0% vs 5.0% in good times)
            exit_p = np.where(surv & (biz_age >= 20) & (biz_val > 600_000.0 * pl), 0.030 if reg in (0, 1) else 0.008, 0.0)
            do_exit = rng.random(N) < exit_p
            if np.any(do_exit):
                proceeds = np.where(do_exit, biz_val, 0.0)
                cg_realized += proceeds * 0.85
                cash += proceeds
                biz_val = np.where(do_exit, 0.0, biz_val)
                biz_active = biz_active & (~do_exit)
                biz_age = np.where(do_exit, 0, biz_age)
        else:
            w2_gross += np.where(is_W3, 12_500.0 * pl * gdp * (skill ** 0.65) * talent, 0.0)

        # W4: Capital Allocator (China: stock market more volatile & retail alpha harder vs US)
        w4_base = 12_000.0 * pl * gdp * (skill ** 0.60) * (0.88 + 0.14 * np.minimum(net_cap, 2.8)) * talent
        w4_base = np.where(laid_off, w4_base * 0.45, w4_base)
        w2_gross += np.where(is_W4, w4_base, 0.0)

        # W5: Grey Speculator (strong short-term boom spikes, severe periodic regulatory crackdowns!)
        w5_base = 11_000.0 * pl * (0.85 + 0.22 * status) * talent
        spec_stake = np.minimum(np.maximum(nw, 25_000.0 * pl) * 0.22 + 10_000.0 * pl * (0.7 + 0.35 * status), 2_000_000.0 * pl)
        spec_mu = (0.44 if reg == 1 else (0.06 if reg == 0 else (-0.28 if reg == 2 else -0.45))) * w5_crowd
        spec_sig = np.where(is_R3, 0.92, np.where(is_R2, 0.56, 0.28))
        spec_pnl = np.where(is_W5, spec_stake * rng.normal(spec_mu, spec_sig, size=N), 0.0)
        w2_gross += np.where(is_W5, w5_base + np.maximum(spec_pnl, 0.0), 0.0)
        cash += np.where(is_W5, np.minimum(spec_pnl, 0.0), 0.0)

        # Regulatory crackdown spikes sharply in regime 2 (tightening)!
        audit_p = np.where(is_W5, np.where(is_R3, 0.052, np.where(is_R2, 0.032, 0.015)), 0.0)
        if reg == 2:
            audit_p = audit_p * 1.9
        audit_p = np.where(credit < 600, audit_p * 1.35, audit_p)
        caught = rng.random(N) < audit_p
        if np.any(caught):
            sec_penalties += caught.astype(np.int32)
            cash -= np.where(caught, np.maximum(cash, 0.0) * 0.50 + 20_000.0 * pl, 0.0)
            risk_assets -= np.where(caught, risk_assets * 0.55, 0.0)
            credit = np.clip(credit - np.where(caught, 160.0, 0.0), 300.0, 850.0)

        w2_gross += np.maximum(deal_bonus, 0.0)
        cash += np.minimum(deal_bonus, 0.0)

        # 5. Taxes (China progressive IIT; 20% equity transfer tax; NO capital gains tax on A-share secondary trading!)
        w2_tax = cn_income_tax_quarterly(w2_gross, pl)
        cg_tax = np.maximum(cg_realized, 0.0) * 0.20
        after_tax_income = w2_gross - w2_tax

        # Wage garnishment for "失信限高" restricted debtors (30% of income above subsistence goes to creditors!)
        subsistence = 6_200.0 * pl
        garnish = np.where(is_restricted & (good_debt + bad_debt > 0), np.maximum(after_tax_income - subsistence, 0.0) * 0.30, 0.0)
        pay_g_bad = np.minimum(bad_debt, garnish)
        bad_debt -= pay_g_bad
        pay_g_good = np.minimum(good_debt, garnish - pay_g_bad)
        good_debt -= pay_g_good

        cash += (after_tax_income - garnish) - cg_tax

        # 6. Asset Returns (China: Higher safe deposit stability, higher equity vol, slightly lower W4 passive alpha)
        # Bank deposits / wealth management earn rf (~3% untaxed/low tax)
        safe_assets += safe_assets * rf * 0.92

        w4_size_drag = np.clip(1.0 - 0.12 * np.log1p(risk_assets / (12_000_000.0 * pl)), 0.42, 1.0)
        w4_alpha_q = np.where(
            is_W4,
            (0.0028 + 0.0042 * np.log1p(skill) + 0.0055 * np.log1p(net_cap) + 0.0022 * np.log1p(status))
            * w4_crowd * w4_size_drag * (e_work / 0.84) * talent,
            0.0
        )

        beta = np.where(is_R1, 0.55, np.where(is_R2, 1.00, 1.05))
        # Higher idiosyncratic dispersion in China equity/property markets
        idio_vol = np.where(is_R1, 0.015, np.where(is_R2, 0.042, 0.155))
        asset_ret = eq_ret * beta + w4_alpha_q + rng.normal(0.0, idio_vol, size=N)
        asset_ret = np.maximum(asset_ret, -0.85)
        # Secondary stock trading exempt from CG tax; minor dividend tax
        div_tax = np.maximum(risk_assets * 0.0035 * 0.10, 0.0)
        risk_assets = risk_assets * (1.0 + asset_ret) - div_tax

        credit_spread_q = np.clip((800.0 - credit) / 350.0, 0.0, 1.5) * 0.012 + 0.0045
        good_rate_q = rf + credit_spread_q
        # Consumer online loans / private usury (~18-24% APR)
        bad_rate_q = 0.048 + 0.25 * rf
        # Restricted debtors have frozen interest penalty cap (statutory workout cap)
        eff_good_rate = np.where(is_restricted, rf * 0.5, good_rate_q)
        eff_bad_rate = np.where(is_restricted, 0.015, bad_rate_q)
        cash -= (good_debt * eff_good_rate + bad_debt * eff_bad_rate)

        collateral = risk_assets + safe_assets + 0.45 * biz_val
        ltv = np.zeros(N, dtype=np.float64)
        pos_col = collateral > 1.0
        np.divide(good_debt, collateral, out=ltv, where=pos_col)
        ltv = np.where((~pos_col) & (good_debt > 10_000.0 * pl), 2.0, ltv)

        margin_hit = (good_debt > 5_000.0 * pl) & (ltv > 0.78) & (~is_restricted)
        if np.any(margin_hit):
            margin_calls += margin_hit.astype(np.int32)
            fire_proceeds = risk_assets * 0.84
            paydown = np.minimum(good_debt, fire_proceeds)
            leftover = np.maximum(fire_proceeds - paydown, 0.0)
            risk_assets = np.where(margin_hit, 0.0, risk_assets)
            good_debt = np.where(margin_hit, good_debt - paydown, good_debt)
            cash = np.where(margin_hit, cash + leftover, cash)
            credit = np.where(margin_hit, np.maximum(credit - 60.0, 300.0), credit)

        # 7. Living Costs & Medical Shocks (Lower catastrophic US-style medical shock!)
        base_living = 7_200.0 * pl  # Slightly lower basic subsistence cost in PPP terms
        nw_now = compute_net_worth()
        wealth_creep = 0.0025 * np.maximum(nw_now, 0.0)

        living_cost = np.where(
            is_C1, base_living * 1.10 + np.maximum(after_tax_income - base_living, 0.0) * 0.90 + 0.005 * np.maximum(nw_now, 0.0),
            np.where(
                is_C2, base_living * 0.80 + wealth_creep * 0.18,  # Strong Chinese frugality saving edge
                np.where(
                    is_C3, base_living * 0.92 + wealth_creep * 0.42,
                    np.where(
                        is_C4, base_living * 0.85 + wealth_creep * 0.35,
                        base_living * 1.40 + np.maximum(after_tax_income - base_living, 0.0) * 0.36 + wealth_creep * 0.85
                    )
                )
            )
        )
        # Restricted debtors forced into lean subsistence living ("限高")
        living_cost = np.where(is_restricted, np.minimum(living_cost, base_living * 0.88), living_cost)
        c1_impulse = np.where(is_C1 & (~is_restricted), 600.0 * pl, 0.0)
        cash -= (living_cost + c1_impulse)

        # Universal basic health insurance: lower catastrophic shock frequency & size (~55% of US out-of-pocket!)
        med_shock = rng.random(N) < 0.013
        med_bill = np.where(med_shock, rng.lognormal(np.log(7_000.0), 0.50, size=N) * pl, 0.0)
        # Strong family/Guanxi S2 mutual aid (-45% emergency shock!)
        med_bill = np.where(is_S2, med_bill * 0.55, med_bill)
        cash -= med_bill

        deficit = np.maximum(-cash, 0.0)
        if np.any(deficit > 0):
            from_safe = np.minimum(safe_assets, deficit)
            safe_assets -= from_safe
            cash += from_safe
            deficit -= from_safe

            need_risk = deficit > 0
            sell_gross = np.minimum(risk_assets, deficit / 0.94)
            risk_assets -= np.where(need_risk, sell_gross, 0.0)
            cash += np.where(need_risk, sell_gross * 0.94, 0.0)
            deficit = np.maximum(-cash, 0.0)

            bad_debt += deficit
            cash = np.maximum(cash, 0.0)

        # 8. Surplus Deployment & Leverage (Blocked if "失信限高"!)
        min_buf = np.where(is_R1, 5.5 * base_living, np.where(is_R2, 2.5 * base_living, 0.5 * base_living))
        min_buf = np.where(is_C2, np.maximum(min_buf, 4.0 * base_living), min_buf)

        spare_bad = np.maximum(cash - base_living * 0.5, 0.0)
        pay_bad = np.minimum(bad_debt, spare_bad)
        bad_debt -= pay_bad
        cash -= pay_bad

        spare_good = np.maximum(cash - min_buf, 0.0)
        pay_good_target = np.where(is_R1 | is_restricted, good_debt, np.where(is_W2 & (good_debt > 0), good_debt * 0.10, 0.0))
        pay_good = np.minimum(pay_good_target, spare_good)
        good_debt -= pay_good
        cash -= pay_good

        surplus = np.maximum(cash - min_buf, 0.0)
        risk_share = np.where(
            is_C2, np.where(is_R1, 0.12, np.where(is_R2, 0.25, 0.45)),
            np.where(is_C4, 0.92, np.where(is_C3, 0.72, np.where(is_C5, 0.65, 0.40)))
        )
        risk_share = np.where(is_R1 | is_restricted, np.minimum(risk_share, 0.30), risk_share)
        risk_share = np.where(is_R3 & (~is_C2) & (~is_restricted), np.maximum(risk_share, 0.88), risk_share)

        to_risk = surplus * risk_share
        risk_assets += to_risk
        safe_assets += (surplus - to_risk)
        cash -= surplus

        investable_eq = risk_assets + safe_assets - good_debt
        target_ltv = np.where(
            is_R3 & (credit >= 610) & (bad_debt < 1_000.0 * pl) & (~is_C2) & (~is_restricted),
            0.65,
            np.where(
                is_R2 & (credit >= 675) & (bad_debt < 1_000.0 * pl) & (~is_C2) & (~is_restricted),
                0.34,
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

        # 9. CHINA INSOLVENCY / "失信限高" MECHANIC (NO INSTANT CHAPTER 7 DEBT WIPE!)
        nw_end = compute_net_worth()
        insolvent = (~is_restricted) & (
            (nw_end < -45_000.0 * pl) | ((bad_debt > 55_000.0 * pl) & (nw_end < -15_000.0 * pl))
        )
        if np.any(insolvent):
            insolvency_events += insolvent.astype(np.int32)
            # Liquidate all assets to pay creditors, BUT 60% of remaining net deficit STAYS ON THE BOOKS (连带债务!)
            # and debtor enters 16-quarter (4-year) "失信限高" restriction!
            rem_deficit = np.maximum(-(nw_end), 0.0)
            cash = np.where(insolvent, 2_000.0 * pl, cash)
            safe_assets = np.where(insolvent, 0.0, safe_assets)
            risk_assets = np.where(insolvent, 0.0, risk_assets)
            biz_val = np.where(insolvent, 0.0, biz_val)
            biz_active = biz_active & (~insolvent)
            biz_age = np.where(insolvent, 0, biz_age)
            good_debt = np.where(insolvent, np.minimum(rem_deficit * 0.60, 220_000.0 * pl), good_debt)
            bad_debt = np.where(insolvent, 0.0, bad_debt)
            restricted_q = np.where(insolvent, 16, restricted_q)  # 4 years 限高/禁贷/禁任法人
            credit = np.where(insolvent, 380.0, credit)
            net_cap = np.where(insolvent, np.maximum(net_cap * 0.68, 0.55), net_cap)

        if record_history and ((t + 1) % 4 == 0):
            record_snapshot((t + 1) // 4, pl)

    final_pl = macro["price_level"][-1]
    final_nw_real = compute_net_worth() / final_pl

    return {
        "seed": seed,
        "final_nw_real": final_nw_real,
        "init_nw": init_nw,
        "arch_id": arch_id,
        "origin_tier": origin_tier,
        "W": W, "R": R, "S": S, "C": C,
        "insolvency": insolvency_events,
        "history": history,
    }


def aggregate_mode(mode: str, seeds):
    all_nw, all_arch, all_tier, all_bk, all_t10, all_t1, all_t01, all_pct = [], [], [], [], [], [], [], []
    world_sums = []
    flag_hist = None

    for i, s in enumerate(seeds):
        res = run_china_world(seed=s, mode=mode, agents_per_arch=get_agents_per_arch(50), T=160, record_history=(i == 0))
        nw = res["final_nw_real"]
        p90, p99, p999 = np.percentile(nw, [90, 99, 99.9])
        order = np.argsort(nw)
        ranks = np.empty_like(order, dtype=np.float64)
        ranks[order] = np.linspace(0.0, 100.0, len(nw))

        all_nw.append(nw)
        all_arch.append(res["arch_id"])
        all_tier.append(res["origin_tier"])
        all_bk.append(res["insolvency"] > 0)
        all_t10.append(nw >= p90)
        all_t1.append(nw >= p99)
        all_t01.append(nw >= p999)
        all_pct.append(ranks)

        w_pos = np.sort(np.maximum(nw, 0.0))
        N = len(w_pos)
        tot = w_pos.sum() + 1e-9
        gini = (2.0 * np.sum(np.arange(1, N + 1) * w_pos) / (N * tot)) - (N + 1) / N
        world_sums.append({
            "seed": s,
            "gini": round(float(gini), 4),
            "median_nw": round(float(np.median(nw)), 0),
            "mean_nw": round(float(np.mean(nw)), 0),
            "top1_share": round(float(w_pos[int(0.99 * N):].sum() / tot), 4),
            "top10_share": round(float(w_pos[int(0.90 * N):].sum() / tot), 4),
            "insolvency_rate": round(float(np.mean(res["insolvency"] > 0)), 4),
        })
        if i == 0:
            flag_hist = res["history"]

    return {
        "nw": np.concatenate(all_nw),
        "arch": np.concatenate(all_arch),
        "tier": np.concatenate(all_tier),
        "bk": np.concatenate(all_bk),
        "t10": np.concatenate(all_t10),
        "t1": np.concatenate(all_t1),
        "t01": np.concatenate(all_t01),
        "pct": np.concatenate(all_pct),
        "worlds": world_sums,
        "hist": flag_hist,
    }


def main():
    t0 = time.time()
    seeds = get_seeds()
    arch_df = build_archetype_table()

    # Load US World A and World B results for direct comparison
    us_a = pd.read_csv(os.path.join(OUT_DIR, "archetypes_300_results.csv"))
    us_ab = pd.read_csv(os.path.join(OUT_DIR, "world_a_vs_b_300.csv"))
    with open(os.path.join(OUT_DIR, "simulation_summary.json"), encoding="utf-8") as f:
        us_sum_a = json.load(f)
    with open(os.path.join(OUT_DIR, "world_b_summary.json"), encoding="utf-8") as f:
        us_sum_b = json.load(f)

    cn_a = aggregate_mode("A", seeds)
    cn_b = aggregate_mode("B", seeds)

    # Build 300-archetype China table
    rows = []
    for aid in range(300):
        ma = cn_a["arch"] == aid
        mb = cn_b["arch"] == aid
        mt1 = mb & (cn_b["tier"] == 0)
        rows.append({
            "arch_id": aid,
            "cn_a_median": float(np.median(cn_a["nw"][ma])),
            "cn_a_mean": float(np.mean(cn_a["nw"][ma])),
            "cn_a_top10": float(np.mean(cn_a["t10"][ma])),
            "cn_a_top1": float(np.mean(cn_a["t1"][ma])),
            "cn_a_bk": float(np.mean(cn_a["bk"][ma])),
            "cn_b_median": float(np.median(cn_b["nw"][mb])),
            "cn_b_mean": float(np.mean(cn_b["nw"][mb])),
            "cn_b_top10": float(np.mean(cn_b["t10"][mb])),
            "cn_b_top1": float(np.mean(cn_b["t1"][mb])),
            "cn_b_bk": float(np.mean(cn_b["bk"][mb])),
            "cn_t1_median": float(np.median(cn_b["nw"][mt1])),
            "cn_t1_top10": float(np.mean(cn_b["t10"][mt1])),
            "cn_t1_bk": float(np.mean(cn_b["bk"][mt1])),
        })
    cn_df = arch_df.merge(pd.DataFrame(rows), on="arch_id")
    cn_df["cn_a_rank"] = cn_df["cn_a_median"].rank(ascending=False).astype(int)
    cn_df["cn_b_rank"] = cn_df["cn_b_median"].rank(ascending=False).astype(int)
    cn_df["cn_t1_rank"] = cn_df["cn_t1_median"].rank(ascending=False).astype(int)

    # Merge US vs China
    full = us_ab[["arch_id", "code", "label_zh", "W_code", "W_zh", "R_code", "R_zh", "S_code", "S_zh", "C_code", "C_zh",
                  "a_median_nw", "a_mean_nw", "a_top10_rate", "a_top1_rate", "a_bankruptcy_rate", "a_rank_median",
                  "b_median_nw", "b_top10_rate", "b_top1_rate", "b_bankruptcy_rate", "b_rank_median",
                  "t1_median_nw", "t1_top10_rate", "t1_rank_median"]].merge(
        cn_df[["arch_id", "cn_a_median", "cn_a_mean", "cn_a_top10", "cn_a_top1", "cn_a_bk", "cn_a_rank",
               "cn_b_median", "cn_b_mean", "cn_b_top10", "cn_b_top1", "cn_b_bk", "cn_b_rank",
               "cn_t1_median", "cn_t1_top10", "cn_t1_bk", "cn_t1_rank"]],
        on="arch_id"
    )
    # Positive rank_gain_in_cn means this archetype ranks MUCH HIGHER in China than in the US!
    full["rank_gain_in_cn_A"] = full["a_rank_median"] - full["cn_a_rank"]
    full["rank_gain_in_cn_B"] = full["b_rank_median"] - full["cn_b_rank"]
    full.to_csv(os.path.join(OUT_DIR, "us_vs_china_300.csv"), index=False, encoding="utf-8-sig")

    # Dimension marginals in China World A
    cn_dim_a = {}
    for col, zh_col in [("W_code", "W_zh"), ("R_code", "R_zh"), ("S_code", "S_zh"), ("C_code", "C_zh")]:
        drows = []
        for code, grp in cn_df.groupby(col):
            m = np.isin(cn_a["arch"], grp["arch_id"].values)
            w = cn_a["nw"][m]
            drows.append({
                "code": code, "name_zh": grp[zh_col].iloc[0],
                "median_nw": round(float(np.median(w)), 0),
                "mean_nw": round(float(np.mean(w)), 0),
                "top10_rate": round(float(np.mean(cn_a["t10"][m])), 4),
                "top1_rate": round(float(np.mean(cn_a["t1"][m])), 4),
                "bk_rate": round(float(np.mean(cn_a["bk"][m])), 4),
            })
        cn_dim_a[col] = drows

    # Variance decomposition in China World B
    y = cn_b["pct"]
    grand = y.mean()
    ss_tot = np.sum((y - grand) ** 2)
    arch_means = np.array([y[cn_b["arch"] == a].mean() for a in range(300)])
    tier_means = np.array([y[cn_b["tier"] == k].mean() for k in range(5)])
    ss_arch = np.sum((arch_means[cn_b["arch"]] - grand) ** 2)
    ss_tier = np.sum((tier_means[cn_b["tier"]] - grand) ** 2)
    cell_id = cn_b["arch"] * 5 + cn_b["tier"]
    cell_means = np.bincount(cell_id, weights=y, minlength=1500) / np.maximum(np.bincount(cell_id, minlength=1500), 1)
    ss_both = np.sum((cell_means[cell_id] - grand) ** 2)

    cn_vd_b = {
        "R2_algorithm_300": round(float(ss_arch / ss_tot), 4),
        "R2_origin_tier": round(float(ss_tier / ss_tot), 4),
        "R2_interaction": round(float(max(ss_both - ss_arch - ss_tier, 0.0) / ss_tot), 4),
        "R2_luck_and_macro": round(float(max(ss_tot - ss_both, 0.0) / ss_tot), 4),
    }

    # China World B origin tiers
    cn_tiers = []
    for k, (tc, tzh, _) in enumerate(TIER_NAMES):
        m = cn_b["tier"] == k
        w = cn_b["nw"][m]
        cn_tiers.append({
            "tier": tc, "name_zh": tzh,
            "final_median": round(float(np.median(w)), 0),
            "final_mean": round(float(np.mean(w)), 0),
            "top10_rate": round(float(np.mean(cn_b["t10"][m])), 4),
            "top1_rate": round(float(np.mean(cn_b["t1"][m])), 4),
            "bk_rate": round(float(np.mean(cn_b["bk"][m])), 4),
        })

    corr_us_cn_a = float(full["a_rank_median"].corr(full["cn_a_rank"]))
    corr_us_cn_b = float(full["b_rank_median"].corr(full["cn_b_rank"]))

    # Save summary JSON
    out_json = {
        "corr_us_vs_cn_A": round(corr_us_cn_a, 4),
        "corr_us_vs_cn_B": round(corr_us_cn_b, 4),
        "cn_worlds_A": cn_a["worlds"],
        "cn_worlds_B": cn_b["worlds"],
        "cn_dim_A": cn_dim_a,
        "us_dim_A": us_sum_a["dimensions"],
        "cn_vd_B": cn_vd_b,
        "us_vd_B": us_sum_b["variance_decomp_percentile_rank"],
        "cn_tiers_B": cn_tiers,
        "us_tiers_B": us_sum_b["origin_tiers"],
        "cn_top10_A": full.sort_values("cn_a_median", ascending=False).head(10)[
            ["cn_a_rank", "a_rank_median", "code", "label_zh", "cn_a_median", "cn_a_mean", "cn_a_top10", "cn_a_top1", "cn_a_bk"]
        ].to_dict(orient="records"),
        "cn_top10_B": full.sort_values("cn_b_median", ascending=False).head(10)[
            ["cn_b_rank", "b_rank_median", "code", "label_zh", "cn_b_median", "cn_b_top10", "cn_b_top1", "cn_b_bk"]
        ].to_dict(orient="records"),
        "cn_top10_T1_poor": full.sort_values("cn_t1_median", ascending=False).head(10)[
            ["cn_t1_rank", "t1_rank_median", "code", "label_zh", "cn_t1_median", "cn_t1_top10", "cn_t1_bk"]
        ].to_dict(orient="records"),
        "biggest_winners_in_china": full.sort_values("rank_gain_in_cn_A", ascending=False).head(10)[
            ["code", "label_zh", "a_rank_median", "cn_a_rank", "rank_gain_in_cn_A", "a_median_nw", "cn_a_median"]
        ].to_dict(orient="records"),
        "biggest_winners_in_us": full.sort_values("rank_gain_in_cn_A", ascending=True).head(10)[
            ["code", "label_zh", "a_rank_median", "cn_a_rank", "rank_gain_in_cn_A", "a_median_nw", "cn_a_median"]
        ].to_dict(orient="records"),
    }
    with open(os.path.join(OUT_DIR, "us_vs_china_summary.json"), "w", encoding="utf-8") as f:
        json.dump(out_json, f, ensure_ascii=False, indent=2)

    print(f"Done China World A + World B (150,000 lifetimes) in {time.time() - t0:.2f}s!\n")
    print(f"US vs China 300-Algorithm Rank Correlation: World A r={corr_us_cn_a:.4f}, World B r={corr_us_cn_b:.4f}")
    print("US World A Avg Gini:", round(np.mean([w["gini"] for w in us_sum_a["worlds"]]), 4),
          "| CN World A Avg Gini:", round(np.mean([w["gini"] for w in cn_a["worlds"]]), 4))
    print("US World B Avg Gini:", round(np.mean([w["final_gini"] for w in us_sum_b["worlds_b"]]), 4),
          "| CN World B Avg Gini:", round(np.mean([w["gini"] for w in cn_b["worlds"]]), 4))
    print("US World B Variance Decomp:", us_sum_b["variance_decomp_percentile_rank"])
    print("CN World B Variance Decomp:", cn_vd_b)

    print("\n=== DIMENSION COMPARISON (WORLD A: FAIR START, US vs CHINA) ===")
    for col in ["W_code", "R_code", "S_code", "C_code"]:
        print(f"\n[{col}]")
        for ru, rc in zip(us_sum_a["dimensions"][col], cn_dim_a[col]):
            print(
                f"  {ru['code']} {ru['name_zh']:5s} | "
                f"US中位:${ru['median_nw']:>9,.0f} (Top1%:{ru['top1_rate']*100:4.2f}%,破产:{ru['bankruptcy_rate']*100:4.1f}%)  vs  "
                f"CN中位:{rc['median_nw']:>9,.0f} (Top1%:{rc['top1_rate']*100:4.2f}%,失信:{rc['bk_rate']*100:4.1f}%)"
            )

    print("\n=== CHINA WORLD A TOP 10 (vs US RANK) ===")
    for r in out_json["cn_top10_A"]:
        print(f"  CN#{r['cn_a_rank']:2d} (US#{r['a_rank_median']:3d}) {r['code']} {r['label_zh']:22s} | CN中位:{r['cn_a_median']:>10,.0f} | Top10%:{r['cn_a_top10']*100:5.1f}% | Top1%:{r['cn_a_top1']*100:4.1f}% | 失信:{r['cn_a_bk']*100:4.1f}%")

    print("\n=== CHINA WORLD B TOP 10 (REAL INEQUALITY START) ===")
    for r in out_json["cn_top10_B"]:
        print(f"  CN#{r['cn_b_rank']:2d} (US#{r['b_rank_median']:3d}) {r['code']} {r['label_zh']:22s} | CN中位:{r['cn_b_median']:>10,.0f} | Top10%:{r['cn_b_top10']*100:5.1f}% | Top1%:{r['cn_b_top1']*100:4.1f}% | 失信:{r['cn_b_bk']*100:4.1f}%")

    print("\n=== CHINA WORLD B: ORIGIN TIERS (US vs CN Top1% & Median) ===")
    for tu, tc in zip(us_sum_b["origin_tiers"], cn_tiers):
        print(f"  {tu['tier']} {tu['name_zh']:5s} | US中位:${tu['final_median']:>9,.0f} (Top1%:{tu['top1_rate']*100:5.2f}%)  vs  CN中位:{tc['final_median']:>9,.0f} (Top1%:{tc['top1_rate']*100:5.2f}%, 失信:{tc['bk_rate']*100:4.1f}%)")

    print("\n=== BIGGEST RANK GAINERS IN CHINA (比在美国排名暴涨的人格!) ===")
    for r in out_json["biggest_winners_in_china"][:8]:
        print(f"  US#{r['a_rank_median']:3d} -> CN#{r['cn_a_rank']:3d} (+{r['rank_gain_in_cn_A']:3d}名) | {r['code']} {r['label_zh']:22s} | US:${r['a_median_nw']:>9,.0f} vs CN:{r['cn_a_median']:>9,.0f}")

    print("\n=== BIGGEST RANK GAINERS IN US (比在中国排名暴涨的人格!) ===")
    for r in out_json["biggest_winners_in_us"][:8]:
        print(f"  US#{r['a_rank_median']:3d} -> CN#{r['cn_a_rank']:3d} ({r['rank_gain_in_cn_A']:4d}名) | {r['code']} {r['label_zh']:22s} | US:${r['a_median_nw']:>9,.0f} vs CN:{r['cn_a_median']:>9,.0f}")


if __name__ == "__main__":
    main()
