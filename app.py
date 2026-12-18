#!/usr/bin/env python3
"""
中美 300 种人生算法社会模拟器 · 本地静态 + Python 服务入口
支持两种玩法：
1. 打开网页即用全部 5 大模块（含浏览器本地算力平行世界实验室，零延迟）；
2. 若想用 Python 跑 300,000 / 600,000 人次完整基线并重绘 3 张高清 PNG，运行 `python3 run_all.py` 即可自动刷新。
"""

import argparse
import functools
import os
import socket
import threading
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
WEB_DIR = os.path.join(ROOT_DIR, "web")


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def find_free_port(preferred: int = 8765) -> int:
    for port in range(preferred, preferred + 30):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return 0


def main():
    parser = argparse.ArgumentParser(description="中美 300 种人生算法社会模拟器 · 本地 Web 界面")
    parser.add_argument("--host", type=str, default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    parser.add_argument("--no-browser", action="store_true", help="启动时不自动打开浏览器")
    args = parser.parse_args()

    port = find_free_port(args.port) if args.host == "127.0.0.1" else args.port
    handler = functools.partial(QuietHandler, directory=WEB_DIR)
    server = ThreadingHTTPServer((args.host, port), handler)
    actual_port = server.server_address[1]
    url = f"http://{args.host}:{actual_port}"

    print("================================================================", flush=True)
    print("  中美 300 种人生算法社会模拟器已启动！", flush=True)
    print(f"  浏览器访问地址：{url}", flush=True)
    print("  提示：关闭本窗口即可停止程序（或按 Ctrl+C 退出）。", flush=True)
    print("================================================================", flush=True)

    if not args.no_browser:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止本地服务。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
