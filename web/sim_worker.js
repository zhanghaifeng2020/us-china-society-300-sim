/*
 * 中美 300 种人生算法 40 年社会模拟器 · 浏览器端本地算力引擎 (Web Worker)
 * 100% 运行在用户自己的手机/电脑浏览器中，零云服务器 CPU 消耗。
 * 忠实移植自 engine/simulate_us_society.py 与 engine/simulate_us_vs_china.py 的核心经济机制。
 */

const CAREER_NAMES = [
  ["W1", "稳定打工"],
  ["W2", "专业深耕"],
  ["W3", "创业杠杆"],
  ["W4", "资本套利"],
  ["W5", "灰区投机"],
];
const RISK_NAMES = [
  ["R1", "保守避险"],
  ["R2", "理性杠杆"],
  ["R3", "激进梭哈"],
];
const SOCIAL_NAMES = [
  ["S1", "孤狼单干"],
  ["S2", "熟人抱团"],
  ["S3", "开放信用"],
  ["S4", "精致利己"],
];
const ALLOC_NAMES = [
  ["C1", "月光透支"],
  ["C2", "极致省钱"],
  ["C3", "技能复投"],
  ["C4", "资产复投"],
  ["C5", "形象杠杆"],
];
const TIER_META = [
  ["T1", "底层负债"],
  ["T2", "普通工薪"],
  ["T3", "中产家庭"],
  ["T4", "富裕精英"],
  ["T5", "顶豪金钥匙"],
];

function createRNG(seed) {
  let a = Number.isFinite(seed) ? seed >>> 0 : 42;
  let hasSpare = false;
  let spare = 0;

  function rand() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  function normal(mean = 0, std = 1) {
    if (hasSpare) {
      hasSpare = false;
      return mean + std * spare;
    }
    let u = 0;
    let v = 0;
    while (u <= 1e-12) u = rand();
    while (v <= 1e-12) v = rand();
    const mag = Math.sqrt(-2.0 * Math.log(u));
    spare = mag * Math.sin(2.0 * Math.PI * v);
    hasSpare = true;
    return mean + std * (mag * Math.cos(2.0 * Math.PI * v));
  }

  function uniform(lo, hi) {
    return lo + (hi - lo) * rand();
  }

  function choice4(probs) {
    const r = rand();
    let acc = probs[0];
    if (r < acc) return 0;
    acc += probs[1];
    if (r < acc) return 1;
    acc += probs[2];
    if (r < acc) return 2;
    return 3;
  }

  return { rand, normal, uniform, choice4 };
}

function clamp(x, lo, hi) {
  return x < lo ? lo : x > hi ? hi : x;
}

function buildTierPattern(agentsPerArch) {
  let counts;
  if (agentsPerArch === 50) {
    counts = [15, 20, 10, 4, 1];
  } else {
    const n4 = Math.max(1, Math.round(agentsPerArch * 0.02));
    const n3 = Math.max(1, Math.round(agentsPerArch * 0.08));
    const n2 = Math.max(1, Math.round(agentsPerArch * 0.20));
    let n0 = Math.max(1, Math.round(agentsPerArch * 0.30));
    let n1 = agentsPerArch - (n0 + n2 + n3 + n4);
    if (n1 < 1) {
      n0 = Math.max(1, n0 - (1 - n1));
      n1 = agentsPerArch - (n0 + n2 + n3 + n4);
    }
    counts = [n0, n1, n2, n3, n4];
  }
  const pat = new Int32Array(agentsPerArch);
  let k = 0;
  for (let t = 0; t < 5; t++) {
    for (let j = 0; j < counts[t]; j++) pat[k++] = t;
  }
  return pat;
}

function generateMacroPath(rng, country, equityReturnMult, T = 160) {
  const P =
    country === "CN"
      ? [
          [0.82, 0.08, 0.06, 0.04],
          [0.20, 0.66, 0.09, 0.05],
          [0.24, 0.04, 0.62, 0.10],
          [0.28, 0.05, 0.07, 0.60],
        ]
      : [
          [0.85, 0.07, 0.045, 0.035],
          [0.18, 0.70, 0.07, 0.05],
          [0.20, 0.03, 0.66, 0.11],
          [0.32, 0.06, 0.07, 0.55],
        ];

  const regimes = new Int32Array(T);
  const inflQ = new Float64Array(T);
  const rfQ = new Float64Array(T);
  const eqRetQ = new Float64Array(T);
  const gdpMult = new Float64Array(T);
  const priceLevel = new Float64Array(T);

  let state = 0;
  let pl = 1.0;

  for (let t = 0; t < T; t++) {
    regimes[t] = state;
    const r = state;
    if (country === "CN") {
      if (r === 0) {
        inflQ[t] = Math.max(0.0, rng.normal(0.0045, 0.0016));
        rfQ[t] = Math.max(0.002, rng.normal(0.0075, 0.0015));
        eqRetQ[t] = rng.normal(0.0155 * equityReturnMult, 0.062);
        gdpMult[t] = 1.0;
      } else if (r === 1) {
        inflQ[t] = Math.max(0.002, rng.normal(0.0085, 0.0022));
        rfQ[t] = Math.max(0.002, rng.normal(0.006, 0.0015));
        eqRetQ[t] = rng.normal(0.062 * equityReturnMult, 0.095);
        gdpMult[t] = 1.18;
      } else if (r === 2) {
        inflQ[t] = Math.max(0.001, rng.normal(0.0055, 0.002));
        rfQ[t] = Math.max(0.006, rng.normal(0.0115, 0.002));
        eqRetQ[t] = rng.normal(-0.032, 0.082);
        gdpMult[t] = 0.92;
      } else {
        inflQ[t] = rng.normal(0.0005, 0.002);
        rfQ[t] = Math.max(0.002, rng.normal(0.0045, 0.0012));
        eqRetQ[t] = rng.normal(-0.065, 0.095);
        gdpMult[t] = 0.84;
      }
    } else {
      if (r === 0) {
        inflQ[t] = Math.max(0.002, rng.normal(0.006, 0.0014));
        rfQ[t] = Math.max(0.002, rng.normal(0.0095, 0.0018));
        eqRetQ[t] = rng.normal(0.0235 * equityReturnMult, 0.042);
        gdpMult[t] = 1.0;
      } else if (r === 1) {
        inflQ[t] = Math.max(0.002, rng.normal(0.0068, 0.0018));
        rfQ[t] = Math.max(0.001, rng.normal(0.0055, 0.0014));
        eqRetQ[t] = rng.normal(0.048 * equityReturnMult, 0.055);
        gdpMult[t] = 1.13;
      } else if (r === 2) {
        inflQ[t] = Math.max(0.008, rng.normal(0.015, 0.0028));
        rfQ[t] = Math.max(0.01, rng.normal(0.0175, 0.0022));
        eqRetQ[t] = rng.normal(-0.014, 0.058);
        gdpMult[t] = 0.94;
      } else {
        inflQ[t] = rng.normal(0.002, 0.0028);
        rfQ[t] = Math.max(0.001, rng.normal(0.004, 0.0018));
        eqRetQ[t] = rng.normal(-0.08, 0.085);
        gdpMult[t] = 0.82;
      }
    }
    pl *= 1.0 + inflQ[t];
    priceLevel[t] = pl;
    state = rng.choice4(P[state]);
  }
  return { regimes, inflQ, rfQ, eqRetQ, gdpMult, priceLevel };
}

function incomeTaxQuarterly(grossQ, pl, isCN) {
  const ann = Math.max(grossQ * 4.0, 0.0) / pl;
  let tax = 0.0;
  if (isCN) {
    tax += Math.min(ann, 20000.0) * 0.06;
    tax += clamp(ann - 20000.0, 0.0, 55000.0) * 0.14;
    tax += clamp(ann - 75000.0, 0.0, 100000.0) * 0.25;
    tax += clamp(ann - 175000.0, 0.0, 180000.0) * 0.35;
    tax += Math.max(ann - 355000.0, 0.0) * 0.45;
  } else {
    tax += Math.min(ann, 15000.0) * 0.09;
    tax += clamp(ann - 15000.0, 0.0, 45000.0) * 0.21;
    tax += clamp(ann - 60000.0, 0.0, 100000.0) * 0.31;
    tax += clamp(ann - 160000.0, 0.0, 240000.0) * 0.38;
    tax += Math.max(ann - 400000.0, 0.0) * 0.44;
  }
  return (tax * pl) / 4.0;
}

function medianOf(arr) {
  if (!arr.length) return 0;
  const s = Float64Array.from(arr).sort();
  const m = s.length >> 1;
  return s.length % 2 === 1 ? s[m] : 0.5 * (s[m - 1] + s[m]);
}

function percentileSorted(sorted, q) {
  const idx = clamp((sorted.length - 1) * q, 0, sorted.length - 1);
  const lo = Math.floor(idx);
  const hi = Math.ceil(idx);
  if (lo === hi) return sorted[lo];
  return sorted[lo] * (hi - idx) + sorted[hi] * (idx - lo);
}

function runSimulation(cfg) {
  const t0 = performance.now();
  const country = cfg.country === "CN" ? "CN" : "US";
  const isCN = country === "CN";
  const worldMode = cfg.worldMode === "B" ? "B" : "A";
  const parsedAgents = Number(cfg.agentsPerArch);
  const parsedSeed = Number(cfg.seed);
  const parsedEq = Number(cfg.equityReturnMult);
  const parsedExit = Number(cfg.startupExitMult);
  const parsedCg = Number(cfg.cgTaxRate);

  const agentsPerArch = clamp(Number.isFinite(parsedAgents) ? Math.trunc(parsedAgents) : 20, 10, 50);
  const seed = Number.isFinite(parsedSeed) ? Math.trunc(parsedSeed) : 42;
  const bankruptcyMode = cfg.bankruptcyMode || (isCN ? "blacklist" : "chapter7");
  const equityReturnMult = clamp(Number.isFinite(parsedEq) ? parsedEq : 1.0, 0.4, 1.8);
  const startupExitMult = clamp(Number.isFinite(parsedExit) ? parsedExit : 1.0, 0.4, 1.8);
  const safetyNetLevel = cfg.safetyNetLevel || (isCN ? "cn" : "us");
  const cgTaxRate = clamp(Number.isFinite(parsedCg) ? parsedCg : isCN ? 0.2 : 0.19, 0.0, 0.45);
  const socialMode = cfg.socialMode || (isCN ? "cn" : "us");

  const useBlacklist = bankruptcyMode === "blacklist";
  const highSafety = safetyNetLevel === "cn";
  const cnSocial = socialMode === "cn";

  const T = 160;
  const N_ARCH = 300;
  const N = N_ARCH * agentsPerArch;

  const rng = createRNG(seed);
  const initRng = createRNG(seed + 100000);
  const macro = generateMacroPath(rng, country, equityReturnMult, T);

  const archId = new Int32Array(N);
  const W = new Uint8Array(N);
  const R = new Uint8Array(N);
  const S = new Uint8Array(N);
  const C = new Uint8Array(N);
  const originTier = new Uint8Array(N);

  const cash = new Float64Array(N);
  const safeAssets = new Float64Array(N);
  const riskAssets = new Float64Array(N);
  const goodDebt = new Float64Array(N);
  const badDebt = new Float64Array(N);
  const bizVal = new Float64Array(N);
  const bizAge = new Int32Array(N);
  const bizActive = new Uint8Array(N);
  const skill = new Float64Array(N);
  const credit = new Float64Array(N);
  const netCap = new Float64Array(N);
  const status = new Float64Array(N);
  const talent = new Float64Array(N);
  const restrictedQ = new Int32Array(N);
  const bkEvents = new Int32Array(N);

  const eLearn = new Float64Array(N);
  const eWork = new Float64Array(N);
  const soloIcBonus = new Float64Array(N);

  const tierPat = buildTierPattern(agentsPerArch);

  for (let a = 0; a < N_ARCH; a++) {
    const cVal = a % 5;
    const sVal = ((a / 5) | 0) % 4;
    const rVal = ((a / 20) | 0) % 3;
    const wVal = ((a / 60) | 0) % 5;

    const es = sVal === 0 ? 0.0 : sVal === 1 ? (cnSocial ? 0.08 : 0.07) : sVal === 2 ? 0.11 : 0.1;
    const el = cVal === 2 ? 0.12 : wVal === 1 ? 0.08 : 0.03;
    const ew = clamp(1.0 - es - el, 0.65, 1.0);
    const sb = sVal === 0 ? 1.06 : 1.0;

    for (let j = 0; j < agentsPerArch; j++) {
      const i = a * agentsPerArch + j;
      archId[i] = a;
      W[i] = wVal;
      R[i] = rVal;
      S[i] = sVal;
      C[i] = cVal;
      eLearn[i] = el;
      eWork[i] = ew;
      soloIcBonus[i] = sb;
      skill[i] = 1.0;
      talent[i] = clamp(rng.normal(1.0, 0.07), 0.78, 1.25);

      if (worldMode === "A") {
        originTier[i] = 0;
        cash[i] = 30000.0;
        safeAssets[i] = 10000.0;
        riskAssets[i] = 10000.0;
        credit[i] = 700.0;
        netCap[i] = 1.0;
        status[i] = 1.0;
      } else {
        const tier = tierPat[j];
        originTier[i] = tier;
        if (tier === 0) {
          cash[i] = initRng.uniform(1500, 5000);
          goodDebt[i] = initRng.uniform(3000, 22000);
          badDebt[i] = initRng.uniform(0, 5000);
          credit[i] = 620.0;
          netCap[i] = cnSocial ? 0.78 : 0.8;
          status[i] = 0.75;
        } else if (tier === 1) {
          const nw1 = initRng.uniform(5000, 35000);
          cash[i] = nw1 * 0.65;
          safeAssets[i] = nw1 * 0.2;
          riskAssets[i] = nw1 * 0.15;
          credit[i] = 680.0;
          netCap[i] = 0.95;
          status[i] = 0.95;
        } else if (tier === 2) {
          const nw2 = initRng.uniform(60000, 180000);
          cash[i] = nw2 * 0.35;
          safeAssets[i] = nw2 * 0.25;
          riskAssets[i] = nw2 * 0.4;
          credit[i] = 725.0;
          netCap[i] = cnSocial ? 1.25 : 1.2;
          status[i] = 1.25;
        } else if (tier === 3) {
          const nw3 = initRng.uniform(350000, 1200000);
          cash[i] = nw3 * 0.18;
          safeAssets[i] = nw3 * 0.22;
          riskAssets[i] = nw3 * 0.6;
          credit[i] = 760.0;
          netCap[i] = cnSocial ? 1.75 : 1.65;
          status[i] = 1.85;
        } else {
          const nw4 = initRng.uniform(3000000, 12000000);
          cash[i] = nw4 * 0.12;
          safeAssets[i] = nw4 * 0.18;
          riskAssets[i] = nw4 * 0.7;
          credit[i] = 790.0;
          netCap[i] = cnSocial ? 2.55 : 2.35;
          status[i] = 2.8;
        }
      }
    }
  }

  const matchScore = new Float64Array(N);
  const order = new Int32Array(N);
  const dealBonus = new Float64Array(N);
  const s2TierCaps = [2.2, 2.7, 3.4, 4.2, 5.0];

  for (let t = 0; t < T; t++) {
    const reg = macro.regimes[t];
    const pl = macro.priceLevel[t];
    const rf = macro.rfQ[t];
    const eqRet = macro.eqRetQ[t];
    const gdp = macro.gdpMult[t];

    // 1. Crowding & updates
    let activeBizCount = 0;
    let totPosNw = 1e-9;
    let w4PosNw = 0.0;
    let w5PosNw = 0.0;
    for (let i = 0; i < N; i++) {
      if (restrictedQ[i] > 0) restrictedQ[i]--;
      if (bizActive[i]) activeBizCount++;
      const nwi = cash[i] + safeAssets[i] + riskAssets[i] + bizVal[i] - goodDebt[i] - badDebt[i];
      if (nwi > 0) {
        totPosNw += nwi;
        if (W[i] === 3) w4PosNw += nwi;
        else if (W[i] === 4) w5PosNw += nwi;
      }
    }
    const bizCrowd = clamp(1.06 - 0.55 * (activeBizCount / N), 0.85, 1.05);
    const w4Crowd = clamp(1.06 - 0.45 * (w4PosNw / totPosNw), 0.82, 1.05);
    const w5Crowd = clamp(1.05 - 0.5 * (w5PosNw / totPosNw), 0.8, 1.05);

    const skillDecay = reg !== 1 ? 0.0055 : 0.0085;
    const minCredit = useBlacklist ? 300.0 : 340.0;
    const w2TrainEnd = highSafety ? 12 : 16;

    // 2. Skill, credit, network & match score
    for (let i = 0; i < N; i++) {
      const w = W[i];
      const s = S[i];
      const c = C[i];
      const rest = restrictedQ[i] > 0;
      const sk = skill[i];
      const dim = clamp(1.0 - (sk - 1.0) / 3.0, 0.15, 1.0);
      let sg = eLearn[i] * 0.135 * dim * talent[i];
      if (w === 1 && t < w2TrainEnd) {
        sg += (highSafety ? 0.06 : 0.055) * talent[i];
      }
      if (c === 2) {
        const c3Cost = (highSafety ? 1100.0 : 1500.0) * pl;
        if (cash[i] > c3Cost + (highSafety ? 2000.0 : 2500.0) * pl) {
          cash[i] -= c3Cost;
          sg += 0.028 * dim * talent[i];
        }
      }
      skill[i] = clamp(sk * (1.0 - skillDecay) + sg, 0.65, 3.2);

      const crDrift = cnSocial
        ? s === 2
          ? 2.0
          : s === 1
          ? 1.6
          : s === 0
          ? 0.4
          : -0.4
        : s === 2
        ? 2.5
        : s === 1
        ? 1.0
        : s === 0
        ? 0.4
        : -0.3;
      const dDrag = badDebt[i] > 6000.0 * pl || rest ? (useBlacklist ? -4.5 : -3.5) : 0.0;
      const cr = clamp(credit[i] + crDrift + dDrag, minCredit, 850.0);
      credit[i] = cr;

      const st = status[i];
      let ncAdd = 0.0;
      if (cnSocial) {
        if (s === 2) ncAdd = cr >= 670 ? 0.025 * (1.0 + 0.18 * Math.log1p(st)) : 0.006;
        else if (s === 1) ncAdd = cr >= 640 ? 0.028 * (1.0 + 0.22 * Math.log1p(st)) : 0.01;
        else if (s === 3) ncAdd = cr >= 600 ? 0.026 * (1.0 + 0.28 * st) : -0.028;
        else ncAdd = -0.007;
        if (c === 4) ncAdd += 0.03;
      } else {
        if (s === 2) ncAdd = cr >= 670 ? 0.032 * (1.0 + 0.22 * Math.log1p(st)) : 0.008;
        else if (s === 1) ncAdd = 0.014;
        else if (s === 3) ncAdd = cr >= 600 ? 0.028 * (1.0 + 0.25 * st) : -0.025;
        else ncAdd = -0.006;
        if (c === 4) ncAdd += 0.024;
      }
      let nc = clamp(netCap[i] * 0.99 + ncAdd, 0.55, 5.2);
      if (s === 1) {
        const cap = cnSocial ? (worldMode === "A" ? 3.3 : s2TierCaps[originTier[i]]) : 2.1;
        if (nc > cap) nc = cap;
      } else if (s === 0) {
        const cap = cnSocial ? 1.1 : 1.15;
        if (nc > cap) nc = cap;
      }
      netCap[i] = nc;

      const nwi = cash[i] + safeAssets[i] + riskAssets[i] + bizVal[i] - goodDebt[i] - badDebt[i];
      const ws = 0.7 + 0.35 * Math.log1p(Math.max(nwi / pl, 0.0) / 50000.0);
      status[i] = c === 4 ? ws * (cnSocial ? 1.6 : 1.55) + (cnSocial ? 0.6 : 0.55) : ws;

      matchScore[i] = 0.5 * Math.log1p(status[i]) + 0.5 * Math.log1p(nc) + rng.normal(0.0, 0.51);
      order[i] = i;
      dealBonus[i] = 0.0;
    }

    // 3. Pairwise social matching
    order.sort((a, b) => matchScore[a] - matchScore[b]);
    const half = N >> 1;
    for (let k = 0; k < half; k++) {
      const a = order[k * 2];
      const b = order[k * 2 + 1];
      const sa = S[a];
      const sb = S[b];
      if (sa === 0 || sb === 0) continue;

      const baseDeal =
        2200.0 *
        pl *
        gdp *
        Math.sqrt(skill[a] * skill[b]) *
        Math.pow(Math.sqrt(netCap[a] * netCap[b]), 1.15);

      if (sa !== 3 && sb !== 3) {
        let syn;
        if (cnSocial) {
          syn = sa === 1 && sb === 1 ? 1.38 : sa === 2 && sb === 2 ? 1.25 : 1.05;
        } else {
          syn = sa === 2 && sb === 2 ? 1.45 : sa === 2 || sb === 2 ? 1.05 : 0.75;
        }
        const g = baseDeal * syn;
        dealBonus[a] += g;
        dealBonus[b] += g;
        if (cnSocial) {
          if (sa === 1 || sa === 2) credit[a] = Math.min(850.0, credit[a] + 1.2);
          if (sb === 1 || sb === 2) credit[b] = Math.min(850.0, credit[b] + 1.2);
        } else {
          if (sa === 2) credit[a] = Math.min(850.0, credit[a] + 1.4);
          if (sb === 2) credit[b] = Math.min(850.0, credit[b] + 1.4);
        }
      } else if (sa === 3 && sb !== 3) {
        const effCr = credit[a] + (C[a] === 4 ? (cnSocial ? 58.0 : 50.0) : 0.0);
        if (effCr > 580.0) {
          dealBonus[a] += baseDeal * (cnSocial ? 1.9 : 1.95);
          dealBonus[b] -= baseDeal * (cnSocial ? 0.42 : 0.4);
          const exposed = rng.rand() < (C[a] === 4 ? 0.35 : 0.54);
          credit[a] = Math.max(minCredit, credit[a] - (exposed ? 25.0 : 4.0));
        }
      } else if (sb === 3 && sa !== 3) {
        const effCr = credit[b] + (C[b] === 4 ? (cnSocial ? 58.0 : 50.0) : 0.0);
        if (effCr > 580.0) {
          dealBonus[b] += baseDeal * (cnSocial ? 1.9 : 1.95);
          dealBonus[a] -= baseDeal * (cnSocial ? 0.42 : 0.4);
          const exposed = rng.rand() < (C[b] === 4 ? 0.35 : 0.54);
          credit[b] = Math.max(minCredit, credit[b] - (exposed ? 25.0 : 4.0));
        }
      } else {
        dealBonus[a] -= baseDeal * 0.15;
        dealBonus[b] -= baseDeal * 0.15;
      }
    }

    // 4-9. Career, Taxes, Assets, Living, Leverage, Insolvency
    const baseLiving = (highSafety ? 7200.0 : 7800.0) * pl;
    const medProb = highSafety ? 0.013 : 0.018;
    const medLogMu = Math.log(highSafety ? 7000.0 : 12000.0);
    const medLogSig = highSafety ? 0.5 : 0.55;
    const safeKeep = isCN ? 0.92 : 0.76;

    for (let i = 0; i < N; i++) {
      const w = W[i];
      const r = R[i];
      const s = S[i];
      const c = C[i];
      const sk = skill[i];
      const nc = netCap[i];
      const st = status[i];
      const cr = credit[i];
      const tal = talent[i];
      const rest = restrictedQ[i] > 0;

      let w2Gross = 0.0;
      let cgRealized = 0.0;

      // Layoff check
      let lp = w === 0 ? (highSafety ? 0.0065 : 0.012) : w === 1 ? 0.005 : w === 3 ? 0.014 : 0.0;
      if (lp > 0) {
        if (reg === 3) lp *= highSafety ? 2.4 : 2.8;
        else if (reg === 2) lp *= 1.45;
        if (s === 1) lp *= highSafety ? 0.55 : 0.65;
        lp *= clamp(1.22 - 0.14 * sk, 0.55, 1.15);
      }
      const laidOff = lp > 0 && rng.rand() < lp;

      if (w === 0) {
        let earn =
          (highSafety ? 16500.0 : 16200.0) *
          pl *
          (highSafety ? 0.7 + 0.3 * gdp : gdp) *
          Math.pow(sk, 0.72) *
          (0.82 + 0.21 * Math.min(nc, 3.1)) *
          (eWork[i] / 0.88) *
          soloIcBonus[i] *
          tal;
        if (laidOff) earn *= highSafety ? 0.45 : 0.4;
        w2Gross += earn;
      } else if (w === 1) {
        if (t < w2TrainEnd) {
          w2Gross += (highSafety ? 11500.0 : 10500.0) * pl * tal;
          const tuit = (highSafety ? 1200.0 : 3500.0) * pl;
          const payCash = Math.min(Math.max(cash[i] - 2500.0 * pl, 0.0), tuit);
          cash[i] -= payCash;
          goodDebt[i] += tuit - payCash;
        } else {
          const repF = clamp(0.79 + 0.29 * ((cr - 500.0) / 350.0), 0.69, 1.12);
          let earn =
            (highSafety ? 27800.0 : 31000.0) *
            pl *
            (0.78 + 0.22 * gdp) *
            Math.pow(sk, highSafety ? 0.88 : 0.9) *
            (0.8 + 0.23 * Math.min(nc, 3.3)) *
            repF *
            (eWork[i] / 0.84) *
            soloIcBonus[i] *
            tal;
          if (laidOff) earn *= 0.49;
          w2Gross += earn;
        }
      } else if (w === 2) {
        // Founder / Startup
        if (!bizActive[i] && !(useBlacklist && rest)) {
          const liq =
            cash[i] +
            0.6 * safeAssets[i] +
            (c === 3 ? 0.45 * Math.max(riskAssets[i] - goodDebt[i], 0.0) : 0.0);
          const need = (r === 0 ? 35000.0 : r === 1 ? 19000.0 : 7500.0) * pl;
          const hasVc = cr >= (isCN ? 700 : 690) && (nc >= (isCN ? 1.6 : 1.4) || st >= 2.0);
          if (liq >= need || hasVc) {
            const lpBiz = r === 2 ? 0.6 : r === 1 ? 0.4 : 0.22;
            if (rng.rand() < lpBiz) {
              const seedTarget = Math.min(
                Math.max(liq * (r === 2 ? 0.56 : r === 1 ? 0.35 : 0.25), 0.0),
                150000.0 * pl
              );
              const takeCash = Math.min(cash[i], seedTarget);
              cash[i] -= takeCash;
              let rem = seedTarget - takeCash;
              const takeSafe = Math.min(safeAssets[i], rem);
              safeAssets[i] -= takeSafe;
              rem -= takeSafe;
              const takeRisk = Math.min(Math.max(riskAssets[i] - goodDebt[i], 0.0), rem);
              riskAssets[i] -= takeRisk;
              const seedEq = takeCash + takeSafe + takeRisk;

              const vcBase = hasVc
                ? ((isCN ? 22000 : 35000) * nc + (isCN ? 18000 : 25000) * st) *
                  pl *
                  (r === 2 ? 1.55 : r === 1 ? 1.08 : 0.52) *
                  startupExitMult
                : 7000.0 * pl * nc;
              const recDebt =
                r === 2
                  ? seedEq * (useBlacklist ? 1.45 : 1.15) + (useBlacklist ? 25000 : 18000) * pl
                  : r === 1
                  ? seedEq * (useBlacklist ? 0.45 : 0.3)
                  : 0.0;
              goodDebt[i] += recDebt;
              bizVal[i] = seedEq * 1.25 + vcBase + recDebt * 0.85;
              bizActive[i] = 1;
              bizAge[i] = 1;
            }
          }
        }

        if (bizActive[i]) {
          let bf = bizAge[i] <= 12 ? 0.07 : bizAge[i] <= 28 ? 0.034 : 0.016;
          if (reg === 3) bf *= 2.25;
          else if (reg === 2) bf *= isCN ? 1.6 : 1.35;
          else if (reg === 1) bf *= 0.68;

          let fm = r === 2 ? 1.67 : r === 0 ? 0.65 : 0.93;
          fm *= clamp(1.32 - 0.17 * sk - 0.15 * Math.log1p(nc), 0.47, 1.35);
          if (s === 0) fm *= 1.25;
          else if (cnSocial && s === 1) fm *= 0.88;
          if (cr < 580) fm *= 1.48;

          if (rng.rand() < clamp(bf * fm, 0.006, 0.45)) {
            bizVal[i] = 0.0;
            bizActive[i] = 0;
            bizAge[i] = 0;
            w2Gross += 12800.0 * pl * gdp * Math.pow(sk, 0.65) * tal;
          } else {
            bizAge[i]++;
            const sizeDrag = clamp(1.0 - 0.195 * Math.log1p(bizVal[i] / (3800000.0 * pl)), 0.21, 1.0);
            const sBiz = cnSocial
              ? s === 0
                ? 0.74
                : s === 1
                ? 1.1
                : s === 2
                ? 1.08
                : 1.0
              : s === 0
              ? 0.78
              : s === 2
              ? 1.12
              : 1.0;
            let gMean =
              (0.042 +
                0.021 * Math.log1p(sk) +
                0.03 * Math.log1p(nc) +
                0.016 * Math.log1p(st) +
                (reg === 1 ? (isCN ? 0.062 : 0.048) : reg === 3 ? -0.07 : reg === 2 ? -0.022 : 0.0)) *
              bizCrowd *
              sizeDrag *
              sBiz *
              (eWork[i] / 0.84) *
              tal;
            if (r === 0) gMean *= 0.58;
            else if (r === 2) gMean *= 1.18;
            const gSig = r === 0 ? 0.09 : r === 1 ? 0.21 : 0.39;
            let gShock = rng.normal(gMean, gSig);
            if (r !== 0 && sk > 1.2 && nc > 1.4) {
              let boP = (reg === 1 ? 0.023 : 0.01) * startupExitMult;
              if (r === 2) boP *= 1.42;
              if (rng.rand() < boP) gShock += rng.uniform(0.42, 1.02) * sizeDrag;
            }
            bizVal[i] = Math.max(bizVal[i] * Math.exp(gShock), 0.0);
            w2Gross += clamp(bizVal[i] * 0.03, 10500.0 * pl, 58000.0 * pl);

            const minExitAge = isCN ? 20 : 16;
            const exitValBar = (isCN ? 600000.0 : 500000.0) * pl;
            if (bizAge[i] >= minExitAge && bizVal[i] > exitValBar) {
              const ep = (reg === 0 || reg === 1 ? (isCN ? 0.03 : 0.05) : 0.012) * startupExitMult;
              if (rng.rand() < ep) {
                cgRealized += bizVal[i] * 0.85;
                cash[i] += bizVal[i];
                bizVal[i] = 0.0;
                bizActive[i] = 0;
                bizAge[i] = 0;
              }
            }
          }
        } else {
          w2Gross += 12800.0 * pl * gdp * Math.pow(sk, 0.65) * tal;
        }
      } else if (w === 3) {
        let earn = 12000.0 * pl * gdp * Math.pow(sk, 0.6) * (0.88 + 0.14 * Math.min(nc, 2.8)) * tal;
        if (laidOff) earn *= 0.45;
        w2Gross += earn;
      } else {
        // W5 Speculator
        const nwi = cash[i] + safeAssets[i] + riskAssets[i] + bizVal[i] - goodDebt[i] - badDebt[i];
        const w5Base = 11000.0 * pl * (0.85 + 0.21 * st) * tal;
        const stake = Math.min(Math.max(nwi, 25000.0 * pl) * 0.22 + 10000.0 * pl * (0.7 + 0.35 * st), 2000000.0 * pl);
        const sMu = (reg === 1 ? 0.41 : reg === 0 ? 0.07 : reg === 2 ? -0.23 : -0.45) * w5Crowd;
        const sSig = r === 2 ? 0.91 : r === 1 ? 0.55 : 0.28;
        const pnl = stake * rng.normal(sMu, sSig);
        w2Gross += w5Base + Math.max(pnl, 0.0);
        cash[i] += Math.min(pnl, 0.0);

        let ap = r === 2 ? 0.05 : r === 1 ? 0.03 : 0.014;
        if (isCN && reg === 2) ap *= 1.9;
        if (cr < 600) ap *= 1.35;
        if (rng.rand() < ap) {
          cash[i] -= Math.max(cash[i], 0.0) * 0.48 + 19000.0 * pl;
          riskAssets[i] *= 0.48;
          credit[i] = Math.max(minCredit, credit[i] - 150.0);
        }
      }

      w2Gross += Math.max(dealBonus[i], 0.0);
      cash[i] += Math.min(dealBonus[i], 0.0);

      // 5. Taxes & Wage Garnishment
      const w2Tax = incomeTaxQuarterly(w2Gross, pl, isCN);
      const cgTax = Math.max(cgRealized, 0.0) * cgTaxRate;
      const afterTax = w2Gross - w2Tax;

      let garnish = 0.0;
      if (useBlacklist && rest && goodDebt[i] + badDebt[i] > 0) {
        garnish = Math.max(afterTax - 6200.0 * pl, 0.0) * 0.3;
        const pb = Math.min(badDebt[i], garnish);
        badDebt[i] -= pb;
        const pg = Math.min(goodDebt[i], garnish - pb);
        goodDebt[i] -= pg;
      }
      cash[i] += afterTax - garnish - cgTax;

      // 6. Asset Returns & Leverage Interest
      safeAssets[i] += safeAssets[i] * rf * safeKeep;
      let w4Alpha = 0.0;
      if (w === 3) {
        const w4Drag = clamp(1.0 - 0.11 * Math.log1p(riskAssets[i] / (13500000.0 * pl)), 0.43, 1.0);
        w4Alpha =
          ((isCN ? 0.0028 : 0.004) +
            (isCN ? 0.0042 : 0.0052) * Math.log1p(sk) +
            0.0055 * Math.log1p(nc) +
            0.0021 * Math.log1p(st)) *
          w4Crowd *
          w4Drag *
          (eWork[i] / 0.84) *
          tal;
      }
      const beta = r === 0 ? 0.55 : r === 1 ? 1.0 : 1.05;
      const idioVol = isCN
        ? r === 0
          ? 0.015
          : r === 1
          ? 0.042
          : 0.155
        : r === 0
        ? 0.012
        : r === 1
        ? 0.03
        : 0.135;
      const aRet = Math.max(eqRet * beta + w4Alpha + rng.normal(0.0, idioVol), -0.85);
      const divTax = Math.max(riskAssets[i] * 0.004 * (cgTaxRate * 0.75), 0.0);
      riskAssets[i] = riskAssets[i] * (1.0 + aRet) - divTax;

      const spread = clamp((800.0 - credit[i]) / 350.0, 0.0, 1.5) * 0.0115 + 0.0042;
      const goodRate = useBlacklist && rest ? rf * 0.5 : rf + spread;
      const badRate = useBlacklist && rest ? 0.015 : 0.05 + 0.28 * rf;
      cash[i] -= goodDebt[i] * goodRate + badDebt[i] * badRate;

      // Margin call
      const studentGrace = !highSafety && w === 1 && t < 24;
      const col = riskAssets[i] + safeAssets[i] + 0.45 * bizVal[i];
      const ltv = col > 1.0 ? goodDebt[i] / col : goodDebt[i] > 10000.0 * pl ? 2.0 : 0.0;
      if (!studentGrace && !rest && goodDebt[i] > 5000.0 * pl && ltv > 0.78) {
        const fire = riskAssets[i] * 0.85;
        const pay = Math.min(goodDebt[i], fire);
        riskAssets[i] = 0.0;
        goodDebt[i] -= pay;
        cash[i] += Math.max(fire - pay, 0.0);
        credit[i] = Math.max(minCredit, credit[i] - 58.0);
      }

      // 7. Living Costs & Medical Shock
      const nwNow = cash[i] + safeAssets[i] + riskAssets[i] + bizVal[i] - goodDebt[i] - badDebt[i];
      const wCreep = 0.0026 * Math.max(nwNow, 0.0);
      let living;
      if (c === 0) {
        living = baseLiving * 1.1 + Math.max(afterTax - baseLiving, 0.0) * 0.9 + 0.005 * Math.max(nwNow, 0.0);
      } else if (c === 1) {
        living = baseLiving * (highSafety ? 0.8 : 0.84) + wCreep * 0.19;
      } else if (c === 2) {
        living = baseLiving * 0.93 + wCreep * 0.43;
      } else if (c === 3) {
        living = baseLiving * 0.855 + wCreep * 0.35;
      } else {
        living = baseLiving * 1.39 + Math.max(afterTax - baseLiving, 0.0) * 0.36 + wCreep * 0.85;
      }
      if (useBlacklist && rest) living = Math.min(living, baseLiving * 0.88);
      if (c === 0 && !(useBlacklist && rest)) living += 620.0 * pl;
      cash[i] -= living;

      if (rng.rand() < medProb) {
        let bill = Math.exp(rng.normal(medLogMu, medLogSig)) * pl;
        if (s === 1) bill *= highSafety ? 0.55 : 0.68;
        cash[i] -= bill;
      }

      if (cash[i] < 0) {
        let def = -cash[i];
        const fs = Math.min(safeAssets[i], def);
        safeAssets[i] -= fs;
        cash[i] += fs;
        def -= fs;
        if (def > 0) {
          const sellG = Math.min(riskAssets[i], def / 0.93);
          riskAssets[i] -= sellG;
          cash[i] += sellG * 0.93;
          def = Math.max(-cash[i], 0.0);
        }
        if (def > 0) {
          badDebt[i] += def;
          cash[i] = 0.0;
        }
      }

      // 8. Surplus deployment & leverage
      let minBuf = r === 0 ? 5.5 * baseLiving : r === 1 ? 2.5 * baseLiving : 0.5 * baseLiving;
      if (c === 1 && minBuf < 4.0 * baseLiving) minBuf = 4.0 * baseLiving;

      if (badDebt[i] > 0) {
        const spBad = Math.max(cash[i] - baseLiving * 0.5, 0.0);
        const pb = Math.min(badDebt[i], spBad);
        badDebt[i] -= pb;
        cash[i] -= pb;
      }
      if (goodDebt[i] > 0) {
        const spGood = Math.max(cash[i] - minBuf, 0.0);
        const targetPay = r === 0 || (useBlacklist && rest) ? goodDebt[i] : w === 1 ? goodDebt[i] * 0.09 : 0.0;
        const pg = Math.min(targetPay, spGood);
        goodDebt[i] -= pg;
        cash[i] -= pg;
      }

      const surplus = Math.max(cash[i] - minBuf, 0.0);
      if (surplus > 0) {
        let rs;
        if (c === 1) rs = r === 0 ? 0.12 : r === 1 ? 0.25 : 0.45;
        else if (c === 3) rs = 0.92;
        else if (c === 2) rs = 0.72;
        else if (c === 4) rs = 0.65;
        else rs = 0.4;
        if (r === 0 || (useBlacklist && rest)) rs = Math.min(rs, 0.32);
        if (r === 2 && c !== 1 && !(useBlacklist && rest)) rs = Math.max(rs, 0.88);
        const toRisk = surplus * rs;
        riskAssets[i] += toRisk;
        safeAssets[i] += surplus - toRisk;
        cash[i] -= surplus;
      }

      const invEq = riskAssets[i] + safeAssets[i] - goodDebt[i];
      if (invEq > 15000.0 * pl && badDebt[i] < 1000.0 * pl && c !== 1 && !(useBlacklist && rest)) {
        const tLtv =
          r === 2 && credit[i] >= 605 ? 0.65 : r === 1 && credit[i] >= 672 ? 0.34 : 0.0;
        if (tLtv > 0) {
          const desDebt = invEq * (tLtv / (1.0 - tLtv));
          const borrow = Math.min(Math.max(desDebt - goodDebt[i], 0.0) * 0.35, invEq * 1.4);
          goodDebt[i] += borrow;
          riskAssets[i] += borrow;
        }
      }

      // 9. Insolvency check
      const nwEnd = cash[i] + safeAssets[i] + riskAssets[i] + bizVal[i] - goodDebt[i] - badDebt[i];
      const insolv =
        !studentGrace &&
        !(useBlacklist && rest) &&
        (nwEnd < -45000.0 * pl || (badDebt[i] > 55000.0 * pl && nwEnd < -15000.0 * pl));
      if (insolv) {
        bkEvents[i]++;
        if (useBlacklist) {
          const remDef = Math.max(-nwEnd, 0.0);
          cash[i] = 2000.0 * pl;
          safeAssets[i] = 0.0;
          riskAssets[i] = 0.0;
          bizVal[i] = 0.0;
          bizActive[i] = 0;
          bizAge[i] = 0;
          goodDebt[i] = Math.min(remDef * 0.6, 220000.0 * pl);
          badDebt[i] = 0.0;
          restrictedQ[i] = 16;
          credit[i] = 380.0;
          netCap[i] = Math.max(netCap[i] * 0.68, 0.55);
        } else {
          cash[i] = 3000.0 * pl;
          safeAssets[i] = 0.0;
          riskAssets[i] = 0.0;
          bizVal[i] = 0.0;
          bizActive[i] = 0;
          bizAge[i] = 0;
          goodDebt[i] = 0.0;
          badDebt[i] = 0.0;
          credit[i] = 450.0;
          netCap[i] = Math.max(netCap[i] * 0.78, 0.55);
        }
      }
    }

    if ((t + 1) % 16 === 0) {
      self.postMessage({
        type: "progress",
        progress: Math.round(((t + 1) / T) * 92),
        year: (t + 1) / 4,
      });
    }
  }

  // Summarize results
  const finalPl = macro.priceLevel[T - 1];
  const finalNw = new Float64Array(N);
  const wPos = new Float64Array(N);
  let totPos = 1e-9;
  let totalBk = 0;

  for (let i = 0; i < N; i++) {
    const nw = (cash[i] + safeAssets[i] + riskAssets[i] + bizVal[i] - goodDebt[i] - badDebt[i]) / finalPl;
    finalNw[i] = nw;
    const p = nw > 0 ? nw : 0;
    wPos[i] = p;
    totPos += p;
    if (bkEvents[i] > 0) totalBk++;
  }

  const nwSorted = Float64Array.from(finalNw).sort();
  const p50 = percentileSorted(nwSorted, 0.5);
  const p90 = percentileSorted(nwSorted, 0.9);
  const p99 = percentileSorted(nwSorted, 0.99);

  wPos.sort();
  let giniNum = 0.0;
  for (let i = 0; i < N; i++) giniNum += (i + 1) * wPos[i];
  const gini = (2.0 * giniNum) / (N * totPos) - (N + 1) / N;

  let top1Sum = 0.0;
  let top10Sum = 0.0;
  for (let i = Math.floor(0.9 * N); i < N; i++) top10Sum += wPos[i];
  for (let i = Math.floor(0.99 * N); i < N; i++) top1Sum += wPos[i];

  // Build 300-archetype stats
  const archetypes = [];
  for (let a = 0; a < N_ARCH; a++) {
    const cVal = a % 5;
    const sVal = ((a / 5) | 0) % 4;
    const rVal = ((a / 20) | 0) % 3;
    const wVal = ((a / 60) | 0) % 5;

    const vals = [];
    const t1Vals = [];
    let sum = 0;
    let t10 = 0;
    let t1 = 0;
    let bk = 0;
    let maxV = -Infinity;

    for (let j = 0; j < agentsPerArch; j++) {
      const i = a * agentsPerArch + j;
      const v = finalNw[i];
      vals.push(v);
      sum += v;
      if (v > maxV) maxV = v;
      if (v >= p90) t10++;
      if (v >= p99) t1++;
      if (bkEvents[i] > 0) bk++;
      if (worldMode === "B" && originTier[i] === 0) t1Vals.push(v);
    }

    archetypes.push({
      arch_id: a,
      code: `${CAREER_NAMES[wVal][0]}-${RISK_NAMES[rVal][0]}-${SOCIAL_NAMES[sVal][0]}-${ALLOC_NAMES[cVal][0]}`,
      label_zh: `${CAREER_NAMES[wVal][1]}·${RISK_NAMES[rVal][1]}·${SOCIAL_NAMES[sVal][1]}·${ALLOC_NAMES[cVal][1]}`,
      W_code: CAREER_NAMES[wVal][0],
      R_code: RISK_NAMES[rVal][0],
      S_code: SOCIAL_NAMES[sVal][0],
      C_code: ALLOC_NAMES[cVal][0],
      median_nw: medianOf(vals),
      mean_nw: sum / agentsPerArch,
      max_nw: maxV,
      top10_rate: t10 / agentsPerArch,
      top1_rate: t1 / agentsPerArch,
      bk_rate: bk / agentsPerArch,
      t1_median_nw: t1Vals.length ? medianOf(t1Vals) : null,
    });
  }

  // Assign ranks by median_nw
  const byMed = [...archetypes].sort((x, y) => y.median_nw - x.median_nw);
  byMed.forEach((row, idx) => {
    row.rank_median = idx + 1;
  });

  // Dimension marginals
  const dims = { W: [], R: [], S: [], C: [] };
  const dimSpecs = [
    ["W", W, CAREER_NAMES],
    ["R", R, RISK_NAMES],
    ["S", S, SOCIAL_NAMES],
    ["C", C, ALLOC_NAMES],
  ];
  for (const [key, arr, names] of dimSpecs) {
    for (let k = 0; k < names.length; k++) {
      const vs = [];
      let bkCnt = 0;
      let t1Cnt = 0;
      for (let i = 0; i < N; i++) {
        if (arr[i] === k) {
          vs.push(finalNw[i]);
          if (bkEvents[i] > 0) bkCnt++;
          if (finalNw[i] >= p99) t1Cnt++;
        }
      }
      dims[key].push({
        code: names[k][0],
        name_zh: names[k][1],
        median_nw: medianOf(vs),
        bk_rate: bkCnt / vs.length,
        top1_rate: t1Cnt / vs.length,
      });
    }
  }

  // World B tier breakdown & R2 variance decomposition on percentile rank
  let tiers = null;
  let vd = null;
  if (worldMode === "B") {
    tiers = [];
    for (let k = 0; k < 5; k++) {
      const vs = [];
      let bkCnt = 0;
      let t1Cnt = 0;
      for (let i = 0; i < N; i++) {
        if (originTier[i] === k) {
          vs.push(finalNw[i]);
          if (bkEvents[i] > 0) bkCnt++;
          if (finalNw[i] >= p99) t1Cnt++;
        }
      }
      tiers.push({
        tier: TIER_META[k][0],
        name_zh: TIER_META[k][1],
        final_median: medianOf(vs),
        top1_rate: t1Cnt / vs.length,
        bk_rate: bkCnt / vs.length,
      });
    }

    // Rank percentile of each agent
    const idxArr = new Int32Array(N);
    for (let i = 0; i < N; i++) idxArr[i] = i;
    idxArr.sort((a, b) => finalNw[a] - finalNw[b]);
    const pctRank = new Float64Array(N);
    for (let k = 0; k < N; k++) pctRank[idxArr[k]] = (k / (N - 1)) * 100.0;

    let grandMean = 50.0;
    let ssTot = 0.0;
    const archSum = new Float64Array(N_ARCH);
    const tierSum = new Float64Array(5);
    const tierCnt = new Int32Array(5);
    for (let i = 0; i < N; i++) {
      const d = pctRank[i] - grandMean;
      ssTot += d * d;
      archSum[archId[i]] += pctRank[i];
      tierSum[originTier[i]] += pctRank[i];
      tierCnt[originTier[i]]++;
    }
    let ssArch = 0.0;
    for (let a = 0; a < N_ARCH; a++) {
      const m = archSum[a] / agentsPerArch - grandMean;
      ssArch += agentsPerArch * m * m;
    }
    let ssTier = 0.0;
    for (let k = 0; k < 5; k++) {
      if (tierCnt[k] > 0) {
        const m = tierSum[k] / tierCnt[k] - grandMean;
        ssTier += tierCnt[k] * m * m;
      }
    }
    const r2Algo = ssArch / ssTot;
    const r2Origin = ssTier / ssTot;
    vd = {
      R2_algorithm_300: r2Algo,
      R2_origin_tier: r2Origin,
      R2_luck_and_macro: Math.max(0, 1.0 - r2Algo - r2Origin),
    };
  }

  return {
    config: {
      country,
      worldMode,
      agentsPerArch,
      totalAgents: N,
      seed,
      bankruptcyMode,
      equityReturnMult,
      startupExitMult,
      safetyNetLevel,
      cgTaxRate,
      socialMode,
    },
    elapsedMs: Math.round(performance.now() - t0),
    macroSummary: {
      median_nw: p50,
      p90_nw: p90,
      p99_nw: p99,
      gini,
      top1_share: top1Sum / totPos,
      top10_share: top10Sum / totPos,
      bk_rate: totalBk / N,
    },
    top10: byMed.slice(0, 10),
    bottom5: byMed.slice(-5).reverse(),
    dims,
    tiers,
    vd,
    archetypes,
  };
}

self.onmessage = (e) => {
  try {
    const result = runSimulation(e.data || {});
    self.postMessage({ type: "done", result });
  } catch (err) {
    self.postMessage({ type: "error", message: String(err && err.stack ? err.stack : err) });
  }
};
