#!/usr/bin/env python3
"""
World B (Real US Wealth Inequality Start) vs World A (Fair $50k Start) Controlled Comparison.
Uses the EXACT SAME 7-mechanism US society rules, 5 macro seeds (75,000 lifetimes each),
and 300 strategy archetypes as simulate_us_society.py — ONLY the Age-25 starting distribution differs!

World B Starting Distribution (SCF-grounded 5 Origin Tiers, balanced identically across all 300 archetypes):
  T1 底层负债起点 (Bottom 30%, 15/arch): NW ~$ -25k to +$2k  (mean ~ -$10k), credit=620, net_cap=0.80
  T2 普通工薪起点 (30%-70%,    20/arch): NW ~$  5k to +$35k  (mean ~ +$18k), credit=680, net_cap=0.95
  T3 中产家庭起点 (70%-90%,    10/arch): NW ~$ 60k to +$180k (mean ~ +$110k), credit=725, net_cap=1.20
  T4 富裕精英起点 (90%-98%,     4/arch): NW ~$350k to +$1.2M (mean ~ +$680k), credit=760, net_cap=1.65
  T5 顶豪金钥匙   (Top 2%,      1/arch): NW ~$3.0M to +$12M  (mean ~ +$6.0M), credit=790, net_cap=2.35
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
    us_w2_tax_quarterly,
    generate_macro_path,
    build_archetype_table,
)

TIER_NAMES = [
    ("T1", "底层负债", "Bottom 30% (~-$10k)"),
    ("T2", "普通工薪", "Working Class (~$18k)"),
    ("T3", "中产家庭", "Middle Class (~$110k)"),
    ("T4", "富裕精英", "Affluent (~$680k)"),
    ("T5", "顶豪金钥匙", "Top 2% (~$6.0M)"),
]


def run_world_b_single(seed: int, agents_per_arch: int = 50, T: int = 160, record_history: bool = False):
    """
    Identical rules & macro path to World A (`run_single_world`), with SCF-calibrated
    unequal Age-25 starting wealth, credit, and family network access.
    """
    rng = np.random.default_rng(seed)
    macro = generate_macro_path(rng, T)

    N_arch = 300
    N = N_arch * agents_per_arch
    arch_id = np.repeat(np.arange(N_arch, dtype=np.int32), agents_per_arch)

    C = arch_id % 5
    S = (arch_id // 5) % 4
    R = (arch_id // 20) % 3
    W = (arch_id // 60) % 5

    # Stratified origin tier per archetype (exact 15 / 20 / 10 / 4 / 1 = 50 per archetype)
    tier_pattern = build_tier_pattern(agents_per_arch)
    origin_tier = np.tile(tier_pattern, N_arch)

    # Separate RNG stream for initial endowments so macro path is 100% identical to World A!
    init_rng = np.random.default_rng(seed + 100_000)

    cash = np.zeros(N, dtype=np.float64)
    safe_assets = np.zeros(N, dtype=np.float64)
    risk_assets = np.zeros(N, dtype=np.float64)
    good_debt = np.zeros(N, dtype=np.float64)
    bad_debt = np.zeros(N, dtype=np.float64)

    # T1: Bottom 30% (-$25k to +$2k; small cash + student/consumer debt)
    m0 = origin_tier == 0
    cash[m0] = init_rng.uniform(1_500.0, 5_000.0, size=m0.sum())
    good_debt[m0] = init_rng.uniform(3_000.0, 22_000.0, size=m0.sum())
    bad_debt[m0] = init_rng.uniform(0.0, 5_000.0, size=m0.sum())

    # T2: Working class ($5k to $35k)
    m1 = origin_tier == 1
    nw1 = init_rng.uniform(5_000.0, 35_000.0, size=m1.sum())
    cash[m1] = nw1 * 0.65
    safe_assets[m1] = nw1 * 0.20
    risk_assets[m1] = nw1 * 0.15

    # T3: Middle class ($60k to $180k)
    m2 = origin_tier == 2
    nw2 = init_rng.uniform(60_000.0, 180_000.0, size=m2.sum())
    cash[m2] = nw2 * 0.35
    safe_assets[m2] = nw2 * 0.25
    risk_assets[m2] = nw2 * 0.40

    # T4: Affluent ($350k to $1.2M)
    m3 = origin_tier == 3
    nw3 = init_rng.uniform(350_000.0, 1_200_000.0, size=m3.sum())
    cash[m3] = nw3 * 0.18
    safe_assets[m3] = nw3 * 0.22
    risk_assets[m3] = nw3 * 0.60

    # T5: Top 2% Trust-fund / Old Money ($3.0M to $12.0M)
    m4 = origin_tier == 4
    nw4 = init_rng.uniform(3_000_000.0, 12_000_000.0, size=m4.sum())
    cash[m4] = nw4 * 0.12
    safe_assets[m4] = nw4 * 0.18
    risk_assets[m4] = nw4 * 0.70

    init_nw = cash + safe_assets + risk_assets - good_debt - bad_debt

    biz_val = np.zeros(N, dtype=np.float64)
    biz_age = np.zeros(N, dtype=np.int32)
    biz_active = np.zeros(N, dtype=bool)

    # Human capital starts equal (pure strategy + wealth/network origin test),
    # while initial credit & family network reflect real US origin advantages
    skill = np.ones(N, dtype=np.float64)
    credit = np.select(
        [m0, m1, m2, m3, m4],
        [620.0, 680.0, 725.0, 760.0, 790.0],
    )
    net_cap = np.select(
        [m0, m1, m2, m3, m4],
        [0.80, 0.95, 1.20, 1.65, 2.35],
    )
    status = np.select(
        [m0, m1, m2, m3, m4],
        [0.75, 0.95, 1.25, 1.85, 2.75],
    )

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

    e_social = np.where(is_S1, 0.00, np.where(is_S2, 0.07, np.where(is_S3, 0.11, 0.10)))
    e_learn = np.where(is_C3, 0.12, np.where(is_W2, 0.08, 0.03))
    e_work = np.clip(1.0 - e_social - e_learn, 0.65, 1.00)
    solo_ic_bonus = np.where(is_S1, 1.06, 1.00)

    history = None
    if record_history:
        history = {
            "years": [],
            "gini": [],
            "top1_share": [],
            "top10_share": [],
            "bottom50_share": [],
            "tier_median_real": [],
            "tier_mean_real": [],
        }

    def compute_net_worth():
        return cash + safe_assets + risk_assets + biz_val - good_debt - bad_debt

    def record_snapshot(yr, pl):
        nw_real = compute_net_worth() / pl
        w_pos = np.sort(np.maximum(nw_real, 0.0))
        tot = w_pos.sum() + 1e-9
        gini = (2.0 * np.sum(np.arange(1, N + 1) * w_pos) / (N * tot)) - (N + 1) / N
        history["years"].append(yr)
        history["gini"].append(float(gini))
        history["top1_share"].append(float(w_pos[int(0.99 * N):].sum() / tot))
        history["top10_share"].append(float(w_pos[int(0.90 * N):].sum() / tot))
        history["bottom50_share"].append(float(w_pos[:int(0.50 * N)].sum() / tot))
        history["tier_median_real"].append([float(np.median(nw_real[origin_tier == k])) for k in range(5)])
        history["tier_mean_real"].append([float(np.mean(nw_real[origin_tier == k])) for k in range(5)])

    if record_history:
        record_snapshot(0, 1.0)

    # ============================================================
    # EXACT SAME 160-QUARTER SIMULATION LOOP AS WORLD A
    # ============================================================
    for t in range(T):
        reg = macro["regimes"][t]
        pl = macro["price_level"][t]
        rf = macro["rf_q"][t]
        eq_ret = macro["eq_ret_q"][t]
        gdp = macro["gdp_mult"][t]

        nw = compute_net_worth()

        # 1. Endogenous crowding
        active_biz_frac = biz_active.mean()
        biz_crowd = np.clip(1.06 - 0.55 * active_biz_frac, 0.86, 1.05)

        tot_pos_nw = np.maximum(nw, 0.0).sum() + 1e-9
        w4_share = np.maximum(nw[is_W4], 0.0).sum() / tot_pos_nw
        w4_crowd = np.clip(1.06 - 0.45 * w4_share, 0.82, 1.05)

        w5_share = np.maximum(nw[is_W5], 0.0).sum() / tot_pos_nw
        w5_crowd = np.clip(1.05 - 0.50 * w5_share, 0.82, 1.05)

        # 2. Skill, credit & network
        skill_decay = 0.0055 if reg != 1 else 0.0085
        diminish = np.clip(1.0 - (skill - 1.0) / 3.0, 0.15, 1.0)
        skill_gain = e_learn * 0.135 * diminish * talent
        w2_train = is_W2 & (t < 16)
        skill_gain = np.where(w2_train, skill_gain + 0.055 * talent, skill_gain)

        c3_cost = np.where(is_C3, 1_500.0 * pl, 0.0)
        c3_can_pay = is_C3 & (cash > c3_cost + 2_500.0 * pl)
        cash -= np.where(c3_can_pay, c3_cost, 0.0)
        skill_gain = np.where(c3_can_pay, skill_gain + 0.028 * diminish * talent, skill_gain)
        skill = np.clip(skill * (1.0 - skill_decay) + skill_gain, 0.65, 3.20)

        credit_drift = np.where(is_S3, 2.5, np.where(is_S2, 1.0, np.where(is_S1, 0.4, -0.3)))
        debt_drag = np.where(bad_debt > 6_000.0 * pl, -3.5, 0.0)
        credit = np.clip(credit + credit_drift + debt_drag, 340.0, 850.0)

        s3_gain = np.where(is_S3 & (credit >= 670), 0.032 * (1.0 + 0.22 * np.log1p(status)), 0.008)
        s2_gain = np.where(is_S2, 0.014, 0.0)
        s4_gain = np.where(is_S4 & (credit >= 600), 0.028 * (1.0 + 0.25 * status), -0.025)
        s1_gain = np.where(is_S1, -0.006, 0.0)
        c5_net_boost = np.where(is_C5, 0.024, 0.0)

        net_cap = np.clip(
            net_cap * 0.990 + np.where(is_S3, s3_gain, 0.0) + s2_gain + np.where(is_S4, s4_gain, 0.0) + s1_gain + c5_net_boost,
            0.55, 5.2
        )
        # Note: Tribal S2 homophily caps around own tier's network ceiling (rich tribe > poor tribe!)
        s2_cap = np.select([m0, m1, m2, m3, m4], [1.6, 1.9, 2.2, 2.8, 3.6])
        net_cap = np.where(is_S2, np.minimum(net_cap, s2_cap), net_cap)
        net_cap = np.where(is_S1, np.minimum(net_cap, 1.15), net_cap)

        real_nw_pos = np.maximum(nw / pl, 0.0)
        wealth_status = 0.7 + 0.35 * np.log1p(real_nw_pos / 50_000.0)
        status = np.where(is_C5, wealth_status * 1.55 + 0.55, wealth_status)

        # 3. Pairwise social-economic matching
        match_score = 0.50 * np.log1p(status) + 0.50 * np.log1p(net_cap) + rng.normal(0.0, 0.52, size=N)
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
        syn = np.where((s_a == 2) & (s_b == 2), 1.45, np.where((s_a == 2) | (s_b == 2), 1.05, 0.75))
        gain_trust = np.where(both_trust, base_deal * syn, 0.0)
        deal_bonus[p1] += gain_trust
        deal_bonus[p2] += gain_trust
        credit[p1] += np.where(both_trust & (s_a == 2), 1.4, 0.0)
        credit[p2] += np.where(both_trust & (s_b == 2), 1.4, 0.0)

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

        # 4. Career income & venture dynamics
        w2_gross = np.zeros(N, dtype=np.float64)
        cg_realized = np.zeros(N, dtype=np.float64)

        layoff_p = np.where(is_W1, 0.012, np.where(is_W2, 0.005, np.where(is_W4, 0.014, 0.0)))
        if reg == 3:
            layoff_p = layoff_p * 2.8
        elif reg == 2:
            layoff_p = layoff_p * 1.4
        layoff_p = layoff_p * np.where(is_S2, 0.65, 1.0) * np.clip(1.22 - 0.14 * skill, 0.55, 1.15)
        laid_off = rng.random(N) < layoff_p

        w1_earn = 16_200.0 * pl * gdp * (skill ** 0.72) * (0.82 + 0.20 * np.minimum(net_cap, 3.0)) * (e_work / 0.88) * solo_ic_bonus * talent
        w1_earn = np.where(laid_off, w1_earn * 0.40, w1_earn)
        w2_gross += np.where(is_W1, w1_earn, 0.0)

        w2_early = 10_500.0 * pl * talent
        w2_tuition = np.where(w2_train, 3_500.0 * pl, 0.0)
        rep_factor = np.clip(0.78 + 0.30 * (credit - 500.0) / 350.0, 0.68, 1.12)
        w2_mature = 31_000.0 * pl * (0.78 + 0.22 * gdp) * (skill ** 0.90) * (0.80 + 0.22 * np.minimum(net_cap, 3.2)) * rep_factor * (e_work / 0.84) * solo_ic_bonus * talent
        w2_mature = np.where(laid_off, w2_mature * 0.48, w2_mature)
        w2_gross += np.where(is_W2, np.where(t < 16, w2_early, w2_mature), 0.0)

        pay_tuit_cash = np.minimum(np.maximum(cash - 3_000.0 * pl, 0.0), w2_tuition)
        cash -= pay_tuit_cash
        good_debt += (w2_tuition - pay_tuit_cash)

        # W3 Founder
        liquid_for_biz = cash + 0.60 * safe_assets + np.where(is_C4, 0.45 * np.maximum(risk_assets - good_debt, 0.0), 0.0)
        launch_need = np.where(is_R1, 35_000.0, np.where(is_R2, 18_000.0, 7_000.0)) * pl
        has_vc_access = is_W3 & (~biz_active) & (credit >= 690) & ((net_cap >= 1.40) | (status >= 1.9))
        can_launch = is_W3 & (~biz_active) & ((liquid_for_biz >= launch_need) | has_vc_access)
        launch_p = np.where(is_R3, 0.62, np.where(is_R2, 0.42, 0.24))
        do_launch = can_launch & (rng.random(N) < launch_p)

        if np.any(do_launch):
            seed_target = np.where(do_launch, np.minimum(np.maximum(liquid_for_biz * np.where(is_R3, 0.55, np.where(is_R2, 0.35, 0.25)), 0.0), 150_000.0 * pl), 0.0)
            take_cash = np.minimum(cash, seed_target)
            cash -= take_cash
            rem = seed_target - take_cash
            take_safe = np.minimum(safe_assets, rem)
            safe_assets -= take_safe
            rem -= take_safe
            take_risk = np.minimum(np.maximum(risk_assets - good_debt, 0.0), rem)
            risk_assets -= take_risk
            seed_eq = take_cash + take_safe + take_risk

            vc_seed = np.where(
                has_vc_access,
                (35_000.0 * net_cap + 25_000.0 * status) * pl * np.where(is_R3, 1.65, np.where(is_R2, 1.15, 0.55)),
                8_000.0 * pl * net_cap
            )
            recourse_debt = np.where(do_launch & is_R3, seed_eq * 1.15 + 18_000.0 * pl, np.where(do_launch & is_R2, seed_eq * 0.30, 0.0))
            good_debt += recourse_debt
            init_val = np.where(do_launch, seed_eq * 1.25 + vc_seed + recourse_debt * 0.85, 0.0)
            biz_val = np.where(do_launch, init_val, biz_val)
            biz_active = biz_active | do_launch
            biz_age = np.where(do_launch, 1, biz_age)
            ventures_started += do_launch.astype(np.int32)

        if np.any(biz_active):
            base_fail = np.where(biz_age <= 12, 0.068, np.where(biz_age <= 28, 0.032, 0.015))
            if reg == 3:
                base_fail = base_fail * 2.25
            elif reg == 2:
                base_fail = base_fail * 1.35
            elif reg == 1:
                base_fail = base_fail * 0.72
            fail_mult = np.where(is_R3, 1.65, np.where(is_R1, 0.65, 0.92))
            fail_mult *= np.clip(1.32 - 0.18 * skill - 0.14 * np.log1p(net_cap), 0.48, 1.35)
            fail_mult *= np.where(is_S1, 1.22, 1.0)
            fail_mult *= np.where(credit < 580, 1.45, 1.0)
            biz_fail = biz_active & (rng.random(N) < np.clip(base_fail * fail_mult, 0.006, 0.42))

            ventures_failed += biz_fail.astype(np.int32)
            biz_val = np.where(biz_fail, 0.0, biz_val)
            biz_active = biz_active & (~biz_fail)
            biz_age = np.where(biz_fail, 0, biz_age)

            surv = biz_active
            biz_age = np.where(surv, biz_age + 1, biz_age)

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
            bo_p = np.where(surv & (~is_R1) & (skill > 1.2) & (net_cap > 1.35), 0.022 if reg == 1 else 0.011, 0.0)
            bo_p = np.where(is_R3, bo_p * 1.45, bo_p)
            breakout = rng.random(N) < bo_p
            g_shock = np.where(breakout, g_shock + rng.uniform(0.45, 1.05, size=N) * size_drag, g_shock)

            biz_val = np.where(surv, np.maximum(biz_val * np.exp(g_shock), 0.0), biz_val)

            f_draw = np.where(surv, np.clip(biz_val * 0.030, 10_500.0 * pl, 60_000.0 * pl), 0.0)
            w2_gross += np.where(is_W3 & surv, f_draw, 0.0)
            w2_gross += np.where(is_W3 & (~surv), 13_000.0 * pl * gdp * (skill ** 0.65) * talent, 0.0)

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

        w4_base = 12_000.0 * pl * gdp * (skill ** 0.60) * (0.88 + 0.14 * np.minimum(net_cap, 2.8)) * talent
        w4_base = np.where(laid_off, w4_base * 0.45, w4_base)
        w2_gross += np.where(is_W4, w4_base, 0.0)

        w5_base = 11_000.0 * pl * (0.85 + 0.20 * status) * talent
        spec_stake = np.minimum(np.maximum(nw, 25_000.0 * pl) * 0.22 + 10_000.0 * pl * (0.7 + 0.35 * status), 2_000_000.0 * pl)
        spec_mu = (0.38 if reg == 1 else (0.08 if reg == 0 else (-0.18 if reg == 2 else -0.45))) * w5_crowd
        spec_sig = np.where(is_R3, 0.90, np.where(is_R2, 0.55, 0.28))
        spec_pnl = np.where(is_W5, spec_stake * rng.normal(spec_mu, spec_sig, size=N), 0.0)
        w2_gross += np.where(is_W5, w5_base + np.maximum(spec_pnl, 0.0), 0.0)
        cash += np.where(is_W5, np.minimum(spec_pnl, 0.0), 0.0)

        audit_p = np.where(is_W5, np.where(is_R3, 0.048, np.where(is_R2, 0.028, 0.014)), 0.0)
        audit_p = np.where(credit < 600, audit_p * 1.35, audit_p)
        caught = rng.random(N) < audit_p
        if np.any(caught):
            sec_penalties += caught.astype(np.int32)
            cash -= np.where(caught, np.maximum(cash, 0.0) * 0.45 + 18_000.0 * pl, 0.0)
            risk_assets -= np.where(caught, risk_assets * 0.50, 0.0)
            credit = np.clip(credit - np.where(caught, 140.0, 0.0), 340.0, 850.0)

        w2_gross += np.maximum(deal_bonus, 0.0)
        cash += np.minimum(deal_bonus, 0.0)

        # 5. Taxes
        w2_tax = us_w2_tax_quarterly(w2_gross, pl)
        cg_tax = np.maximum(cg_realized, 0.0) * 0.19
        after_tax_income = w2_gross - w2_tax
        cash += after_tax_income - cg_tax

        # 6. Asset returns, interest & margin calls
        safe_assets += safe_assets * rf * 0.76

        w4_size_drag = np.clip(1.0 - 0.10 * np.log1p(risk_assets / (15_000_000.0 * pl)), 0.45, 1.0)
        w4_alpha_q = np.where(
            is_W4,
            (0.0040 + 0.0052 * np.log1p(skill) + 0.0055 * np.log1p(net_cap) + 0.0020 * np.log1p(status))
            * w4_crowd * w4_size_drag * (e_work / 0.84) * talent,
            0.0
        )

        beta = np.where(is_R1, 0.55, np.where(is_R2, 1.00, 1.05))
        idio_vol = np.where(is_R1, 0.012, np.where(is_R2, 0.030, 0.135))
        asset_ret = eq_ret * beta + w4_alpha_q + rng.normal(0.0, idio_vol, size=N)
        asset_ret = np.maximum(asset_ret, -0.85)

        div_tax = np.maximum(risk_assets * 0.0045 * 0.15, 0.0)
        risk_assets = risk_assets * (1.0 + asset_ret) - div_tax

        credit_spread_q = np.clip((800.0 - credit) / 350.0, 0.0, 1.5) * 0.011 + 0.0040
        good_rate_q = rf + credit_spread_q
        bad_rate_q = 0.052 + 0.30 * rf
        cash -= (good_debt * good_rate_q + bad_debt * bad_rate_q)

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

        # 7. Living costs & shocks
        base_living = 7_800.0 * pl
        nw_now = compute_net_worth()
        wealth_creep = 0.0028 * np.maximum(nw_now, 0.0)

        living_cost = np.where(
            is_C1, base_living * 1.10 + np.maximum(after_tax_income - base_living, 0.0) * 0.90 + 0.005 * np.maximum(nw_now, 0.0),
            np.where(
                is_C2, base_living * 0.84 + wealth_creep * 0.20,
                np.where(
                    is_C3, base_living * 0.94 + wealth_creep * 0.45,
                    np.where(
                        is_C4, base_living * 0.86 + wealth_creep * 0.35,
                        base_living * 1.38 + np.maximum(after_tax_income - base_living, 0.0) * 0.36 + wealth_creep * 0.85
                    )
                )
            )
        )
        c1_impulse = np.where(is_C1, 650.0 * pl, 0.0)
        cash -= (living_cost + c1_impulse)

        med_shock = rng.random(N) < 0.018
        med_bill = np.where(med_shock, rng.lognormal(np.log(12_000.0), 0.55, size=N) * pl, 0.0)
        med_bill = np.where(is_S2, med_bill * 0.68, med_bill)
        cash -= med_bill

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

        # 8. Surplus deployment & leverage
        min_buf = np.where(is_R1, 5.5 * base_living, np.where(is_R2, 2.5 * base_living, 0.5 * base_living))
        min_buf = np.where(is_C2, np.maximum(min_buf, 4.0 * base_living), min_buf)

        spare_bad = np.maximum(cash - base_living * 0.5, 0.0)
        pay_bad = np.minimum(bad_debt, spare_bad)
        bad_debt -= pay_bad
        cash -= pay_bad

        spare_good = np.maximum(cash - min_buf, 0.0)
        pay_good_target = np.where(is_R1, good_debt, np.where(is_W2 & (good_debt > 0), good_debt * 0.08, 0.0))
        pay_good = np.minimum(pay_good_target, spare_good)
        good_debt -= pay_good
        cash -= pay_good

        surplus = np.maximum(cash - min_buf, 0.0)
        risk_share = np.where(
            is_C2, np.where(is_R1, 0.12, np.where(is_R2, 0.25, 0.45)),
            np.where(is_C4, 0.92, np.where(is_C3, 0.72, np.where(is_C5, 0.65, 0.40)))
        )
        risk_share = np.where(is_R1, np.minimum(risk_share, 0.35), risk_share)
        risk_share = np.where(is_R3 & (~is_C2), np.maximum(risk_share, 0.88), risk_share)

        to_risk = surplus * risk_share
        risk_assets += to_risk
        safe_assets += (surplus - to_risk)
        cash -= surplus

        investable_eq = risk_assets + safe_assets - good_debt
        target_ltv = np.where(
            is_R3 & (credit >= 600) & (bad_debt < 1_000.0 * pl) & (~is_C2),
            0.65,
            np.where(
                is_R2 & (credit >= 670) & (bad_debt < 1_000.0 * pl) & (~is_C2),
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

        # 9. Chapter 7 Bankruptcy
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
            record_snapshot((t + 1) // 4, pl)

    final_pl = macro["price_level"][-1]
    final_nw_real = compute_net_worth() / final_pl

    return {
        "seed": seed,
        "final_pl": float(final_pl),
        "init_nw": init_nw,
        "final_nw_real": final_nw_real,
        "arch_id": arch_id,
        "origin_tier": origin_tier,
        "W": W, "R": R, "S": S, "C": C,
        "bankruptcies": bankruptcies,
        "history": history,
    }


def main():
    t0 = time.time()
    arch_df = build_archetype_table()
    df_a = pd.read_csv(os.path.join(OUT_DIR, "archetypes_300_results.csv"))

    seeds = get_seeds()
    agents_per_arch = get_agents_per_arch(50)

    all_nw, all_init, all_arch, all_tier, all_bk = [], [], [], [], []
    all_t10, all_t1, all_t01, all_b50 = [], [], [], []
    all_pct_rank = []

    world_b_summaries = []
    flagship_b_hist = None

    for i, s in enumerate(seeds):
        res = run_world_b_single(seed=s, agents_per_arch=agents_per_arch, T=160, record_history=(i == 0))
        nw = res["final_nw_real"]
        p90 = np.percentile(nw, 90)
        p99 = np.percentile(nw, 99)
        p999 = np.percentile(nw, 99.9)
        p50 = np.percentile(nw, 50)

        # Within-world percentile rank (0 to 100)
        order = np.argsort(nw)
        ranks = np.empty_like(order, dtype=np.float64)
        ranks[order] = np.linspace(0.0, 100.0, len(nw))

        all_nw.append(nw)
        all_init.append(res["init_nw"])
        all_arch.append(res["arch_id"])
        all_tier.append(res["origin_tier"])
        all_bk.append(res["bankruptcies"] > 0)
        all_t10.append(nw >= p90)
        all_t1.append(nw >= p99)
        all_t01.append(nw >= p999)
        all_b50.append(nw <= p50)
        all_pct_rank.append(ranks)

        w_pos = np.sort(np.maximum(nw, 0.0))
        N = len(w_pos)
        tot = w_pos.sum() + 1e-9
        gini = (2.0 * np.sum(np.arange(1, N + 1) * w_pos) / (N * tot)) - (N + 1) / N

        w0_pos = np.sort(np.maximum(res["init_nw"], 0.0))
        tot0 = w0_pos.sum() + 1e-9
        gini0 = (2.0 * np.sum(np.arange(1, N + 1) * w0_pos) / (N * tot0)) - (N + 1) / N

        world_b_summaries.append({
            "seed": s,
            "init_gini": round(float(gini0), 4),
            "final_gini": round(float(gini), 4),
            "median_nw_real": round(float(np.median(nw)), 0),
            "mean_nw_real": round(float(np.mean(nw)), 0),
            "p90_real": round(float(p90), 0),
            "p99_real": round(float(p99), 0),
            "max_nw_real": round(float(np.max(nw)), 0),
            "top1_wealth_share": round(float(w_pos[int(0.99 * N):].sum() / tot), 4),
            "top10_wealth_share": round(float(w_pos[int(0.90 * N):].sum() / tot), 4),
            "bottom50_wealth_share": round(float(w_pos[:int(0.50 * N)].sum() / tot), 4),
            "overall_bankruptcy_rate": round(float(np.mean(res["bankruptcies"] > 0)), 4),
        })
        if i == 0:
            flagship_b_hist = res["history"]

    nw_all = np.concatenate(all_nw)
    init_all = np.concatenate(all_init)
    arch_all = np.concatenate(all_arch)
    tier_all = np.concatenate(all_tier)
    bk_all = np.concatenate(all_bk)
    t10_all = np.concatenate(all_t10)
    t1_all = np.concatenate(all_t1)
    t01_all = np.concatenate(all_t01)
    b50_all = np.concatenate(all_b50)
    pct_all = np.concatenate(all_pct_rank)

    # ============================================================
    # 1. VARIANCE DECOMPOSITION (R^2): ALGORITHM vs ORIGIN vs LUCK
    # ============================================================
    # Target Y = Final Wealth Percentile Rank (0..100) AND Signed-Log Wealth
    def variance_decomp(y):
        grand = y.mean()
        ss_tot = np.sum((y - grand) ** 2)

        # Group means by arch_id (300 levels)
        arch_means = np.array([y[arch_all == a].mean() for a in range(300)])
        ss_arch = np.sum((arch_means[arch_all] - grand) ** 2)

        # Group means by origin_tier (5 levels) — orthogonal to arch_id by design!
        tier_means = np.array([y[tier_all == k].mean() for k in range(5)])
        ss_tier = np.sum((tier_means[tier_all] - grand) ** 2)

        # Interaction (arch x tier): 1500 cells
        cell_id = arch_all * 5 + tier_all
        cell_sums = np.bincount(cell_id, weights=y, minlength=1500)
        cell_cnts = np.bincount(cell_id, minlength=1500)
        cell_means = cell_sums / np.maximum(cell_cnts, 1)
        ss_both = np.sum((cell_means[cell_id] - grand) ** 2)
        ss_inter = max(ss_both - ss_arch - ss_tier, 0.0)
        ss_resid = max(ss_tot - ss_both, 0.0)

        return {
            "R2_algorithm_300": round(float(ss_arch / ss_tot), 4),
            "R2_origin_tier": round(float(ss_tier / ss_tot), 4),
            "R2_interaction": round(float(ss_inter / ss_tot), 4),
            "R2_luck_and_macro": round(float(ss_resid / ss_tot), 4),
        }

    # Also decompose within the 4 strategy dimensions!
    W_all = arch_all // 60
    R_all = (arch_all // 20) % 3
    S_all = (arch_all // 5) % 4
    C_all = arch_all % 5

    def dim_r2(y):
        grand = y.mean()
        ss_tot = np.sum((y - grand) ** 2)
        out = {}
        for name, arr, K in [("Origin(出身)", tier_all, 5), ("C(资金分配)", C_all, 5), ("W(职业引擎)", W_all, 5), ("R(风险杠杆)", R_all, 3), ("S(社交信用)", S_all, 4)]:
            means = np.array([y[arr == k].mean() for k in range(K)])
            out[name] = round(float(np.sum((means[arr] - grand) ** 2) / ss_tot), 4)
        return out

    slog_nw = np.sign(nw_all) * np.log1p(np.abs(nw_all))
    vd_rank = variance_decomp(pct_all)
    vd_slog = variance_decomp(slog_nw)
    dim_rank_r2 = dim_r2(pct_all)

    # ============================================================
    # 2. ORIGIN TIER SUMMARY & MOBILITY MATRIX
    # ============================================================
    tier_rows = []
    for k, (tc, tzh, ten) in enumerate(TIER_NAMES):
        m = tier_all == k
        w = nw_all[m]
        tier_rows.append({
            "tier": tc,
            "name_zh": tzh,
            "pop_share": round(float(m.mean()), 3),
            "init_median": round(float(np.median(init_all[m])), 0),
            "init_mean": round(float(np.mean(init_all[m])), 0),
            "final_median": round(float(np.median(w)), 0),
            "final_mean": round(float(np.mean(w)), 0),
            "top10_rate": round(float(np.mean(t10_all[m])), 4),
            "top1_rate": round(float(np.mean(t1_all[m])), 4),
            "top01_rate": round(float(np.mean(t01_all[m])), 4),
            "bottom50_rate": round(float(np.mean(b50_all[m])), 4),
            "bankruptcy_rate": round(float(np.mean(bk_all[m])), 4),
            "avg_pct_rank": round(float(np.mean(pct_all[m])), 1),
        })

    # ============================================================
    # 3. ARCHETYPE RESULTS IN WORLD B + T1 (POOR) & T5 (RICH) SPECIFICS
    # ============================================================
    b_stats = []
    for aid in range(300):
        m = arch_all == aid
        m_t1 = m & (tier_all == 0)
        m_t45 = m & (tier_all >= 3)
        m_t5 = m & (tier_all == 4)
        w = nw_all[m]
        b_stats.append({
            "arch_id": aid,
            "b_median_nw": float(np.median(w)),
            "b_mean_nw": float(np.mean(w)),
            "b_top10_rate": float(np.mean(t10_all[m])),
            "b_top1_rate": float(np.mean(t1_all[m])),
            "b_top01_rate": float(np.mean(t01_all[m])),
            "b_bankruptcy_rate": float(np.mean(bk_all[m])),
            "b_avg_pct_rank": float(np.mean(pct_all[m])),
            # T1 Bottom 30% upward mobility stats (n=75 per arch across 5 worlds)
            "t1_median_nw": float(np.median(nw_all[m_t1])),
            "t1_mean_nw": float(np.mean(nw_all[m_t1])),
            "t1_top10_rate": float(np.mean(t10_all[m_t1])),
            "t1_top1_rate": float(np.mean(t1_all[m_t1])),
            "t1_bankruptcy_rate": float(np.mean(bk_all[m_t1])),
            # T4+T5 Rich preservation / destruction stats (n=25 per arch across 5 worlds)
            "rich_median_nw": float(np.median(nw_all[m_t45])),
            "rich_top10_rate": float(np.mean(t10_all[m_t45])),
            "rich_bottom50_rate": float(np.mean(b50_all[m_t45])),
            "rich_bankruptcy_rate": float(np.mean(bk_all[m_t45])),
            # T5 Top 2% ($6M start) stats (n=5 per arch)
            "t5_median_nw": float(np.median(nw_all[m_t5])),
            "t5_bankruptcy_rate": float(np.mean(bk_all[m_t5])),
        })

    df_b = arch_df.merge(pd.DataFrame(b_stats), on="arch_id")
    df_b["b_rank_median"] = df_b["b_median_nw"].rank(ascending=False).astype(int)
    df_b["b_rank_top1"] = df_b["b_top1_rate"].rank(ascending=False, method="min").astype(int)
    df_b["t1_rank_median"] = df_b["t1_median_nw"].rank(ascending=False).astype(int)

    # Merge World A and World B
    cmp_df = df_a[["arch_id", "code", "label_zh", "W_code", "W_zh", "R_code", "R_zh", "S_code", "S_zh", "C_code", "C_zh",
                    "median_nw", "mean_nw", "top10_rate", "top1_rate", "bankruptcy_rate", "rank_median"]].rename(columns={
        "median_nw": "a_median_nw", "mean_nw": "a_mean_nw",
        "top10_rate": "a_top10_rate", "top1_rate": "a_top1_rate",
        "bankruptcy_rate": "a_bankruptcy_rate", "rank_median": "a_rank_median",
    }).merge(df_b.drop(columns=["code", "label_zh", "W", "W_code", "W_zh", "R", "R_code", "R_zh", "S", "S_code", "S_zh", "C", "C_code", "C_zh"]), on="arch_id")

    cmp_df["rank_shift_a_to_b"] = cmp_df["a_rank_median"] - cmp_df["b_rank_median"]  # positive = rose in World B!
    cmp_df.to_csv(os.path.join(OUT_DIR, "world_a_vs_b_300.csv"), index=False, encoding="utf-8-sig")

    spearman_corr = float(cmp_df["a_rank_median"].corr(cmp_df["b_rank_median"]))

    # ============================================================
    # 4. CROSS-MATRIX: ORIGIN TIER (5) x ALGORITHM QUALITY QUINTILE (5)
    # ============================================================
    # Classify the 300 algorithms by their World A intrinsic rank into 5 quality bands:
    # Q1: Top 20 (Best 6.7%), Q2: Rank 21-60, Q3: Rank 61-150, Q4: Rank 151-240, Q5: Bottom 60 (Worst 20%)
    a_rank_map = cmp_df.set_index("arch_id")["a_rank_median"].to_dict()
    agent_a_rank = np.array([a_rank_map[a] for a in arch_all])
    alg_band = np.select(
        [agent_a_rank <= 20, agent_a_rank <= 60, agent_a_rank <= 150, agent_a_rank <= 240],
        [0, 1, 2, 3],
        default=4
    )
    band_labels = [
        "顶级算法 (Top 20)",
        "优秀算法 (21-60名)",
        "中等算法 (61-150名)",
        "偏弱算法 (151-240名)",
        "毁灭算法 (后60名)",
    ]

    cross_matrix = []
    for ti, (tc, tzh, _) in enumerate(TIER_NAMES):
        for bi, bname in enumerate(band_labels):
            m = (tier_all == ti) & (alg_band == bi)
            w = nw_all[m]
            cross_matrix.append({
                "tier_idx": ti,
                "tier_zh": f"{tc} {tzh}",
                "band_idx": bi,
                "band_zh": bname,
                "n": int(m.sum()),
                "median_nw": round(float(np.median(w)), 0),
                "mean_nw": round(float(np.mean(w)), 0),
                "top10_rate": round(float(np.mean(t10_all[m])), 4),
                "top1_rate": round(float(np.mean(t1_all[m])), 4),
                "bankruptcy_rate": round(float(np.mean(bk_all[m])), 4),
                "avg_pct_rank": round(float(np.mean(pct_all[m])), 1),
            })

    # Also check: T5 Top 2% ($6M gold-spoon) outcomes by C1 / R3 / W5!
    t5_mask = tier_all == 4
    t5_c1 = t5_mask & (C_all == 0)
    t5_r3 = t5_mask & (R_all == 2)
    t5_w5 = t5_mask & (W_all == 4)
    t5_good = t5_mask & (agent_a_rank <= 20)
    t1_good = (tier_all == 0) & (agent_a_rank <= 20)
    t1_best5 = (tier_all == 0) & (agent_a_rank <= 5)

    showdown_facts = {
        "T1_poor_with_Top5_alg": {
            "desc": "底层负债起点(-$1万) + 全社会Top5顶级算法",
            "median_nw": round(float(np.median(nw_all[t1_best5])), 0),
            "mean_nw": round(float(np.mean(nw_all[t1_best5])), 0),
            "top10_rate": round(float(np.mean(t10_all[t1_best5])), 4),
            "top1_rate": round(float(np.mean(t1_all[t1_best5])), 4),
            "bankruptcy_rate": round(float(np.mean(bk_all[t1_best5])), 4),
        },
        "T1_poor_with_Top20_alg": {
            "desc": "底层负债起点(-$1万) + 全社会Top20算法",
            "median_nw": round(float(np.median(nw_all[t1_good])), 0),
            "top10_rate": round(float(np.mean(t10_all[t1_good])), 4),
            "top1_rate": round(float(np.mean(t1_all[t1_good])), 4),
            "bankruptcy_rate": round(float(np.mean(bk_all[t1_good])), 4),
        },
        "T5_rich_with_C1_spender": {
            "desc": "顶豪金钥匙($600万起步) + C1月光透支",
            "median_nw": round(float(np.median(nw_all[t5_c1])), 0),
            "bottom50_fall_rate": round(float(np.mean(b50_all[t5_c1])), 4),
            "bankruptcy_rate": round(float(np.mean(bk_all[t5_c1])), 4),
        },
        "T5_rich_with_R3_allin": {
            "desc": "顶豪金钥匙($600万起步) + R3激进梭哈",
            "median_nw": round(float(np.median(nw_all[t5_r3])), 0),
            "bottom50_fall_rate": round(float(np.mean(b50_all[t5_r3])), 4),
            "bankruptcy_rate": round(float(np.mean(bk_all[t5_r3])), 4),
        },
        "T5_rich_with_W5_speculator": {
            "desc": "顶豪金钥匙($600万起步) + W5灰区投机",
            "median_nw": round(float(np.median(nw_all[t5_w5])), 0),
            "bottom50_fall_rate": round(float(np.mean(b50_all[t5_w5])), 4),
            "bankruptcy_rate": round(float(np.mean(bk_all[t5_w5])), 4),
        },
        "T5_rich_with_Top20_alg": {
            "desc": "顶豪金钥匙($600万起步) + Top20顶级算法",
            "median_nw": round(float(np.median(nw_all[t5_good])), 0),
            "mean_nw": round(float(np.mean(nw_all[t5_good])), 0),
            "top10_rate": round(float(np.mean(t10_all[t5_good])), 4),
            "top1_rate": round(float(np.mean(t1_all[t5_good])), 4),
        },
    }

    summary_b = {
        "spearman_rank_corr_A_vs_B": round(spearman_corr, 4),
        "variance_decomp_percentile_rank": vd_rank,
        "variance_decomp_signed_log_nw": vd_slog,
        "single_factor_R2_on_rank": dim_rank_r2,
        "worlds_b": world_b_summaries,
        "origin_tiers": tier_rows,
        "cross_matrix": cross_matrix,
        "showdown_facts": showdown_facts,
        "top10_world_b_median": cmp_df.sort_values("b_median_nw", ascending=False).head(10)[
            ["b_rank_median", "a_rank_median", "code", "label_zh", "b_median_nw", "a_median_nw", "b_top10_rate", "b_top1_rate", "b_bankruptcy_rate"]
        ].to_dict(orient="records"),
        "top10_t1_poor_comeback": cmp_df.sort_values("t1_median_nw", ascending=False).head(10)[
            ["t1_rank_median", "a_rank_median", "code", "label_zh", "t1_median_nw", "t1_top10_rate", "t1_top1_rate", "t1_bankruptcy_rate"]
        ].to_dict(orient="records"),
        "biggest_risers_in_world_b": cmp_df.sort_values("rank_shift_a_to_b", ascending=False).head(8)[
            ["code", "label_zh", "a_rank_median", "b_rank_median", "rank_shift_a_to_b", "a_median_nw", "b_median_nw"]
        ].to_dict(orient="records"),
        "biggest_fallers_in_world_b": cmp_df.sort_values("rank_shift_a_to_b", ascending=True).head(8)[
            ["code", "label_zh", "a_rank_median", "b_rank_median", "rank_shift_a_to_b", "a_median_nw", "b_median_nw"]
        ].to_dict(orient="records"),
    }

    with open(os.path.join(OUT_DIR, "world_b_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary_b, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "flagship_b_history.json"), "w", encoding="utf-8") as f:
        json.dump(flagship_b_hist, f)

    print(f"Done World B in {time.time() - t0:.2f}s!\n")
    print("=== WORLD B MACRO SUMMARIES (Real Inequality Start -> Age 65) ===")
    for ws in world_b_summaries:
        print(ws)

    print("\n=== VARIANCE DECOMPOSITION: 算法 vs 出身 vs 运气 ===")
    print("On Final Wealth Percentile Rank:", vd_rank)
    print("On Signed-Log Final Net Worth:  ", vd_slog)
    print("Single-Factor R^2 on Rank:      ", dim_rank_r2)
    print(f"World A vs World B 300-Algorithm Rank Correlation: r = {spearman_corr:.4f}")

    print("\n=== 5 ORIGIN TIERS (AGE 25 -> AGE 65) ===")
    for tr in tier_rows:
        print(f"  {tr['tier']} {tr['name_zh']:5s} (占比{tr['pop_share']*100:4.0f}%) | 初始中位:${tr['init_median']:>9,.0f} -> 65岁中位:${tr['final_median']:>10,.0f} | 均值:${tr['final_mean']:>11,.0f} | Top10%:{tr['top10_rate']*100:5.1f}% | Top1%:{tr['top1_rate']*100:5.2f}% | 跌入后50%:{tr['bottom50_rate']*100:4.1f}% | 破产:{tr['bankruptcy_rate']*100:4.1f}%")

    print("\n=== CROSS MATRIX: ORIGIN TIER x ALGORITHM QUALITY (Median NW & Top10% Rate) ===")
    for ti in range(5):
        row_items = [x for x in cross_matrix if x["tier_idx"] == ti]
        line = f"  {row_items[0]['tier_zh']:8s} | " + " | ".join(
            f"{x['band_zh'][:4]}:${x['median_nw']/1e6:5.2f}M({x['top10_rate']*100:4.0f}%)" for x in row_items
        )
        print(line)

    print("\n=== SHOWDOWN FACTS (底层好算法 vs 顶豪坏算法) ===")
    for k, v in showdown_facts.items():
        print(f"  {k}: {v}")

    print("\n=== TOP 10 底层负债起点(-$1万)逆袭最强算法 ===")
    for r in summary_b["top10_t1_poor_comeback"]:
        print(f"  #{r['t1_rank_median']:2d} (世界A#{r['a_rank_median']:2d}) {r['code']} {r['label_zh']:24s} | T1中位:${r['t1_median_nw']:>10,.0f} | Top10%:{r['t1_top10_rate']*100:5.1f}% | Top1%:{r['t1_top1_rate']*100:5.1f}% | 破产:{r['t1_bankruptcy_rate']*100:4.1f}%")

    print("\n=== TOP 10 世界B全社会稳赢榜 ===")
    for r in summary_b["top10_world_b_median"]:
        print(f"  #{r['b_rank_median']:2d} (世界A#{r['a_rank_median']:2d}) {r['code']} {r['label_zh']:24s} | B中位:${r['b_median_nw']:>10,.0f} (A:${r['a_median_nw']:>10,.0f}) | Top10%:{r['b_top10_rate']*100:5.1f}% | Top1%:{r['b_top1_rate']*100:5.1f}% | 破产:{r['b_bankruptcy_rate']*100:4.1f}%")


if __name__ == "__main__":
    main()
