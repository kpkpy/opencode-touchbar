#!/usr/bin/python3
"""1+2 会话滚动：2 指左右滑动切换小槽位里的会话窗口。"""
import fcntl
import os
import sys

CACHE_DIR = os.path.expanduser("~/Library/Caches/opencode-touchbar")
SCROLL_FILE = os.path.join(CACHE_DIR, "scroll_offset")
LOCK_FILE = os.path.join(CACHE_DIR, "scroll.lock")


def main():
    if len(sys.argv) < 2:
        return
    delta = 1 if sys.argv[1] == "next" else -1
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(LOCK_FILE, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            cur = int(open(SCROLL_FILE).read().strip() or "0")
        except Exception:
            cur = 0
        tmp = SCROLL_FILE + ".tmp"
        with open(tmp, "w") as f:
            f.write(str(cur + delta))
        os.replace(tmp, SCROLL_FILE)


if __name__ == "__main__":
    main()
