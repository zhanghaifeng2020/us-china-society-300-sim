#!/usr/bin/env python3
"""
一键运行完整【中美 300 种人生算法 40 年社会模拟】流水线，并自动同步刷新本地网页数据 (web/assets)。
用法示例：
  python3 run_all.py                          # 默认 300,000 人次完整复现 + 3 张高清图 + 同步网页
  python3 run_all.py --agents 20              # 快速模式 120,000 人次（约 10 秒）
  python3 run_all.py --seed-offset 100        # 更换随机种子，开启全新平行世界
  python3 run_all.py --no-plots               # 只跑数据，不重绘图片
  python3 run_all.py --plots-only             # 只用现有数据重绘 3 张高清图
"""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(ROOT_DIR, "engine")
DATA_DIR = os.path.join(ROOT_DIR, "data")
WEB_ASSETS_DIR = os.path.join(ROOT_DIR, "web", "assets")

STRING_COLS = {
    "code",
    "label_zh",
    "W_code",
    "W_zh",
    "R_code",
    "R_zh",
    "S_code",
    "S_zh",
    "C_code",
    "C_zh",
}
INT_EXACT_COLS = {
    "arch_id",
    "W",
    "R",
    "S",
    "C",
    "n_lifetimes",
    "rank_shift_a_to_b",
    "rank_gain_in_cn_A",
    "rank_gain_in_cn_B",
}
SYNC_ASSET_FILES = (
    "overview_300_archetypes.png",
    "world_a_vs_b_comparison.png",
    "us_vs_china_comparison.png",
    "archetypes_300_results.csv",
    "world_a_vs_b_300.csv",
    "us_vs_china_300.csv",
)


def _read_json_safe(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _read_csv_records(path: str) -> list:
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            parsed = {}
            for k, v in row.items():
                if v is None or v == "":
                    parsed[k] = None
                elif k in STRING_COLS:
                    parsed[k] = v
                else:
                    try:
                        fv = float(v)
                        if fv.is_integer() and ("rank" in k or k in INT_EXACT_COLS):
                            parsed[k] = int(fv)
                        else:
                            parsed[k] = fv
                    except ValueError:
                        parsed[k] = v
            rows.append(parsed)
    return rows


def sync_web_assets(out_dir: str, web_assets_dir: str = WEB_ASSETS_DIR):
    """将最新仿真输出的 CSV / PNG 及合成的 baseline_data.json 同步至 web/assets/。"""
    if not os.path.isdir(os.path.dirname(web_assets_dir)):
        return
    os.makedirs(web_assets_dir, exist_ok=True)

    us_a = _read_json_safe(os.path.join(out_dir, "simulation_summary.json"))
    us_b = _read_json_safe(os.path.join(out_dir, "world_b_summary.json"))
    us_cn = _read_json_safe(os.path.join(out_dir, "us_vs_china_summary.json"))

    df_a = {r["code"]: r for r in _read_csv_records(os.path.join(out_dir, "archetypes_300_results.csv"))}
    df_ab = {r["code"]: r for r in _read_csv_records(os.path.join(out_dir, "world_a_vs_b_300.csv"))}
    df_cn = _read_csv_records(os.path.join(out_dir, "us_vs_china_300.csv"))

    if df_cn:
        archetypes = []
        for row in df_cn:
            code = row["code"]
            ra = df_a.get(code, {})
            rab = df_ab.get(code, {})
            merged = dict(row)
            merged["a_p25_nw"] = ra.get("p25_nw")
            merged["a_p75_nw"] = ra.get("p75_nw")
            merged["a_p90_nw"] = ra.get("p90_nw")
            merged["a_max_nw"] = ra.get("max_nw")
            merged["a_top01_rate"] = ra.get("top01_rate")
            merged["a_rank_top1"] = ra.get("rank_top1")
            merged["a_rank_mean"] = ra.get("rank_mean")
            merged["b_mean_nw"] = rab.get("b_mean_nw")
            merged["b_rank_top1"] = rab.get("b_rank_top1")
            merged["rich_median_nw"] = rab.get("rich_median_nw")
            merged["rich_top10_rate"] = rab.get("rich_top10_rate")
            merged["rich_bottom50_rate"] = rab.get("rich_bottom50_rate")
            merged["rich_bankruptcy_rate"] = rab.get("rich_bankruptcy_rate")
            merged["t5_median_nw"] = rab.get("t5_median_nw")
            merged["t5_bankruptcy_rate"] = rab.get("t5_bankruptcy_rate")
            merged["t1_bankruptcy_rate"] = rab.get("t1_bankruptcy_rate")
            merged["t1_top1_rate"] = rab.get("t1_top1_rate")
            archetypes.append(merged)

        chart_mtime = 0
        for fn in ("overview_300_archetypes.png", "world_a_vs_b_comparison.png", "us_vs_china_comparison.png"):
            p = os.path.join(out_dir, fn)
            if os.path.exists(p):
                chart_mtime = max(chart_mtime, int(os.path.getmtime(p)))

        total_us_a = int(us_a.get("total_lifetimes", 75000))
        payload = {
            "meta": {
                "chart_version": chart_mtime or int(time.time()),
                "total_lifetimes_4worlds": total_us_a * 4,
                "us_a_lifetimes": total_us_a,
            },
            "us_a_summary": us_a,
            "us_b_summary": us_b,
            "us_cn_summary": us_cn,
            "archetypes": archetypes,
        }
        baseline_path = os.path.join(web_assets_dir, "baseline_data.json")
        with open(baseline_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))

    copied = 0
    for fn in SYNC_ASSET_FILES:
        src = os.path.join(out_dir, fn)
        dst = os.path.join(web_assets_dir, fn)
        if os.path.exists(src) and os.path.abspath(src) != os.path.abspath(dst):
            shutil.copy2(src, dst)
            copied += 1

    print(f"[同步] 已自动更新网页静态资源目录 ({web_assets_dir}，共同步 {copied} 个文件 + baseline_data.json)", flush=True)


def run_step(title: str, script_name: str, env: dict):
    script_path = os.path.join(ENGINE_DIR, script_name)
    print(f"\n{'=' * 64}", flush=True)
    print(f"[开始] {title} ({script_name})", flush=True)
    print(f"{'=' * 64}", flush=True)
    t0 = time.time()
    proc = subprocess.run([sys.executable, script_path], env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"步骤失败：{title} (退出码 {proc.returncode})")
    print(f"[完成] {title}，耗时 {time.time() - t0:.2f} 秒", flush=True)


def main():
    parser = argparse.ArgumentParser(description="中美 300 种人生算法社会模拟器 · 本地一键运行工具")
    parser.add_argument("--agents", type=int, default=50, help="单世界每种算法人数（默认 50，合计 300,000 人次；建议 10~100）")
    parser.add_argument("--seed-offset", type=int, default=0, help="随机种子偏移量（默认 0 精确复现原实验）")
    parser.add_argument("--out-dir", type=str, default=DATA_DIR, help="输出数据与图表目录（默认 ./data）")
    parser.add_argument("--no-plots", action="store_true", help="跳过绘图步骤")
    parser.add_argument("--plots-only", action="store_true", help="只重绘 3 张高清图表（使用已有数据）")
    parser.add_argument("--no-sync-web", action="store_true", help="不同步更新 web/assets 网页数据")
    args = parser.parse_args()

    agents = max(10, min(200, args.agents))
    total_lifetimes = 300 * agents * 5 * 4

    out_dir_abs = os.path.abspath(args.out_dir)
    os.makedirs(out_dir_abs, exist_ok=True)
    env = os.environ.copy()
    env["SIM_OUT_DIR"] = out_dir_abs
    env["SIM_AGENTS_PER_ARCH"] = str(agents)
    env["SIM_SEED_OFFSET"] = str(args.seed_offset)
    env["PYTHONUTF8"] = "1"

    t_all = time.time()
    print("================================================================", flush=True)
    print("  中美 300 种人生算法社会模拟器（本地独立运行版）", flush=True)
    print(f"  单世界规模: 300 种算法 × {agents} 人 = {300 * agents:,} 人/世界", flush=True)
    print(f"  四世界总计: {total_lifetimes:,} 人次 × 40 年（160 季度）", flush=True)
    print(f"  随机种子偏移: {args.seed_offset} | 输出目录: {out_dir_abs}", flush=True)
    print("================================================================", flush=True)

    if not args.plots_only:
        run_step("1/6 模拟美国规则 · 世界 A（公平起点）", "simulate_us_society.py", env)
        run_step("2/6 模拟美国规则 · 世界 B（真实贫富起点）", "simulate_world_b_comparison.py", env)
        run_step("3/6 模拟中国规则 · 世界 A & 世界 B 对照", "simulate_us_vs_china.py", env)

    if not args.no_plots:
        run_step("4/6 绘制美国 300 种算法全景图", "plot_results.py", env)
        run_step("5/6 绘制世界 A vs 世界 B 对比图", "plot_world_b_comparison.py", env)
        run_step("6/6 绘制美国规则 vs 中国规则终极对比图", "plot_us_vs_china.py", env)

    if not args.no_sync_web:
        sync_web_assets(out_dir_abs, WEB_ASSETS_DIR)

    print(f"\n🎉 全部任务完成！总耗时 {time.time() - t_all:.2f} 秒。", flush=True)
    print(f"输出目录：{out_dir_abs}", flush=True)


if __name__ == "__main__":
    main()
