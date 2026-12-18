#!/usr/bin/env python3
"""
Cross-platform configuration, path resolution, tier stratification, and CJK font helpers.
Works out of the box on macOS, Windows, and Linux with zero hardcoded user paths.
"""

import os
import sys
import numpy as np

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(ENGINE_DIR)
DEFAULT_DATA_DIR = os.path.join(PROJECT_ROOT, "data")


def get_out_dir() -> str:
    out_dir = os.environ.get("SIM_OUT_DIR") or DEFAULT_DATA_DIR
    os.makedirs(out_dir, exist_ok=True)
    return out_dir


def get_agents_per_arch(default: int = 50) -> int:
    raw = os.environ.get("SIM_AGENTS_PER_ARCH")
    if not raw:
        return default
    try:
        val = int(raw)
        return max(10, min(200, val))
    except ValueError:
        return default


def get_seed_offset(default: int = 0) -> int:
    raw = os.environ.get("SIM_SEED_OFFSET")
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def get_seeds(base_seeds=(42, 108, 2025, 777, 999)) -> list:
    offset = get_seed_offset(0)
    return [int(s + offset) for s in base_seeds]


def build_tier_pattern(agents_per_arch: int) -> np.ndarray:
    """
    Build stratified 5-tier origin pattern matching SCF proportions (30% / 40% / 20% / 8% / 2%).
    Returns exact [15, 20, 10, 4, 1] when agents_per_arch == 50, and guarantees >= 1 agent per tier.
    """
    if agents_per_arch == 50:
        counts = [15, 20, 10, 4, 1]
    else:
        n4 = max(1, round(agents_per_arch * 0.02))
        n3 = max(1, round(agents_per_arch * 0.08))
        n2 = max(1, round(agents_per_arch * 0.20))
        n0 = max(1, round(agents_per_arch * 0.30))
        n1 = agents_per_arch - (n0 + n2 + n3 + n4)
        if n1 < 1:
            n0 = max(1, n0 - (1 - n1))
            n1 = agents_per_arch - (n0 + n2 + n3 + n4)
        counts = [n0, n1, n2, n3, n4]
    pattern = []
    for tier_idx, cnt in enumerate(counts):
        pattern.extend([tier_idx] * cnt)
    return np.array(pattern, dtype=np.int32)


def configure_chinese_fonts():
    """Configure Matplotlib Chinese fonts automatically across macOS, Windows, and Linux."""
    import matplotlib
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    candidates = [
        # macOS
        "PingFang SC",
        "Heiti SC",
        "STHeiti",
        "Arial Unicode MS",
        "Hiragino Sans GB",
        # Windows
        "Microsoft YaHei",
        "SimHei",
        "DengXian",
        "SimSun",
        # Linux / cross-platform
        "Noto Sans CJK SC",
        "Noto Sans SC",
        "WenQuanYi Micro Hei",
        "Source Han Sans SC",
        "DejaVu Sans",
    ]
    installed = {f.name for f in font_manager.fontManager.ttflist}
    available = [name for name in candidates if name in installed]
    if not available:
        available = candidates
    elif "DejaVu Sans" not in available:
        available.append("DejaVu Sans")

    plt.rcParams["font.sans-serif"] = available
    plt.rcParams["axes.unicode_minus"] = False
    return available


OUT_DIR = get_out_dir()
