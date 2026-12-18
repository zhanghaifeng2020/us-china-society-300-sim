#!/usr/bin/env python3
"""
一键运行完整【中美 300 种人生算法 40 年社会模拟】流水线。
用法示例：
  python3 run_all.py                          # 默认 300,000 人次完整复现 + 3 张高清图
  python3 run_all.py --agents 20              # 快速模式 120,000 人次（约 10 秒）
  python3 run_all.py --seed-offset 100        # 更换随机种子，开启全新平行世界
  python3 run_all.py --no-plots               # 只跑数据，不重绘图片
  python3 run_all.py --plots-only             # 只用现有数据重绘 3 张高清图
"""

import argparse
import os
import subprocess
import sys
import time

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(ROOT_DIR, "engine")
DATA_DIR = os.path.join(ROOT_DIR, "data")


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
    args = parser.parse_args()

    agents = max(10, min(200, args.agents))
    total_lifetimes = 300 * agents * 5 * 4

    os.makedirs(args.out_dir, exist_ok=True)
    env = os.environ.copy()
    env["SIM_OUT_DIR"] = os.path.abspath(args.out_dir)
    env["SIM_AGENTS_PER_ARCH"] = str(agents)
    env["SIM_SEED_OFFSET"] = str(args.seed_offset)
    env["PYTHONUTF8"] = "1"

    t_all = time.time()
    print(f"================================================================", flush=True)
    print(f"  中美 300 种人生算法社会模拟器（本地独立运行版）", flush=True)
    print(f"  单世界规模: 300 种算法 × {agents} 人 = {300 * agents:,} 人/世界", flush=True)
    print(f"  四世界总计: {total_lifetimes:,} 人次 × 40 年（160 季度）", flush=True)
    print(f"  随机种子偏移: {args.seed_offset} | 输出目录: {env['SIM_OUT_DIR']}", flush=True)
    print(f"================================================================", flush=True)

    if not args.plots_only:
        run_step("1/6 模拟美国规则 · 世界 A（公平起点）", "simulate_us_society.py", env)
        run_step("2/6 模拟美国规则 · 世界 B（真实贫富起点）", "simulate_world_b_comparison.py", env)
        run_step("3/6 模拟中国规则 · 世界 A & 世界 B 对照", "simulate_us_vs_china.py", env)

    if not args.no_plots:
        run_step("4/6 绘制美国 300 种算法全景图", "plot_results.py", env)
        run_step("5/6 绘制世界 A vs 世界 B 对比图", "plot_world_b_comparison.py", env)
        run_step("6/6 绘制美国规则 vs 中国规则终极对比图", "plot_us_vs_china.py", env)

    print(f"\n🎉 全部任务完成！总耗时 {time.time() - t_all:.2f} 秒。", flush=True)
    print(f"输出目录：{env['SIM_OUT_DIR']}", flush=True)


if __name__ == "__main__":
    main()
