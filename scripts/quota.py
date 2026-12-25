#!/usr/bin/python3
"""OpenCode Go 额度小组件（点阵胶囊版）：5h / 周 / 月 剩余量用 Braille 点阵横条表示。

每个窗口：2 个 Braille 字符 = 4 列 × 4 行点阵；从左到右、每列从下到上点亮，
共 16 个点 ≈ 6.25% 一档。填得越满 = 余量越多。
用法：
  quota.py all       输出 Touch Bar 文案（默认）
  quota.py refresh   强制刷新（供点击/长按动作调用）
"""
import fcntl
import json
import os
import sys
import time
import urllib.request

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(HOME, "Library", "Caches", "opencode-touchbar")
CACHE = os.path.join(CACHE_DIR, "quota.json")
LOCK = os.path.join(CACHE_DIR, "quota.lock")
TTL = 20
USAGE_URL = "https://opencode.ai/zen/go/v1/usage"
WINDOWS = (("rolling", "5H"), ("weekly", "W"), ("monthly", "M"))
RESET = "\x1b[0m"
GRAY = "\x1b[37m"
WHITE = "\x1b[97m"
WARN = "\x1b[93m"   # 余量 < 20%：柔和琥珀
DANGER = "\x1b[91m" # 余量 < 10%：柔和珊瑚红

# Braille 点位：列内从上到下
COL_BITS = (0x01, 0x02, 0x04, 0x40, 0x08, 0x10, 0x20, 0x80)


def load_key():
    try:
        with open(os.path.join(HOME, ".config/opencode/opencode.json"), encoding="utf-8") as f:
            d = json.load(f)
        providers = d.get("provider") or {}
        for name in ("go", "opencode-go"):
            opts = (providers.get(name) or {}).get("options") or {}
            if opts.get("apiKey"):
                return opts["apiKey"]
    except Exception:
        pass
    try:
        with open(os.path.join(HOME, ".local/share/opencode/auth.json"), encoding="utf-8") as f:
            d = json.load(f)
        for name in ("opencode-go", "opencode"):
            v = d.get(name)
            if isinstance(v, dict) and v.get("key"):
                return v["key"]
    except Exception:
        pass
    return os.environ.get("OPENCODE_API_KEY", "")


def read_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def fetch():
    key = load_key()
    if not key:
        raise RuntimeError("no api key")
    req = urllib.request.Request(
        USAGE_URL,
        headers={
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
            "User-Agent": "opencode-touchbar/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=8) as r:
        data = json.loads(r.read().decode("utf-8"))
    usage = data.get("usage") or {}
    out = {"ts": time.time(), "usage": {}}
    for w, _ in WINDOWS:
        e = usage.get(w) or {}
        out["usage"][w] = {
            "percent": e.get("percent"),
            "status": e.get("status"),
            "resetsAt": e.get("resetsAt"),
        }
    return out


def refresh(force=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        cached = read_cache()
        if not force and cached and time.time() - cached.get("ts", 0) < TTL:
            return cached
        try:
            fresh = fetch()
            tmp = CACHE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(fresh, f, ensure_ascii=False)
            os.replace(tmp, CACHE)
            return fresh
        except Exception:
            return cached


def capsule(remaining):
    """16 个点从左到右填充，返回 2 个 Braille 字符。"""
    dots = int(round(max(0.0, min(100.0, remaining)) / 100.0 * 16))
    dots = max(0, min(16, dots))
    chars = []
    for cell in range(2):
        bits = 0
        for col_in_cell in range(2):
            col = cell * 2 + col_in_cell
            for row_from_bottom in range(4):
                idx = col * 4 + row_from_bottom
                if idx < dots:
                    # row_from_bottom: 0=最底行 -> 行号 3
                    dot_index = (3 - row_from_bottom) + col_in_cell * 4
                    bits |= COL_BITS[dot_index]
        chars.append(chr(0x2800 + bits))
    return "".join(chars)


def segment(snap, window, label):
    entry = ((snap or {}).get("usage") or {}).get(window) or {}
    used = entry.get("percent")
    if snap is None or used is None:
        return GRAY + label + RESET + " " + GRAY + "⠀⠀" + RESET
    try:
        remaining = max(0.0, min(100.0, 100.0 - float(used)))
    except (TypeError, ValueError):
        return GRAY + label + RESET + " " + GRAY + "⠀⠀" + RESET
    dots = int(round(remaining / 100.0 * 16))
    if remaining < 10:
        color = DANGER
    elif remaining < 20:
        color = WARN
    else:
        color = WHITE
    if dots <= 0:
        glyph = color + "⠀⠀" + RESET
    else:
        glyph = color + capsule(remaining) + RESET
    return color + label + RESET + " " + glyph


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    if arg == "refresh":
        refresh(force=True)
        return
    if arg == "json":
        snap = refresh()
        print(json.dumps(snap, ensure_ascii=False))
        return
    snap = refresh()
    parts = [segment(snap, w, label) for w, label in WINDOWS]
    print(GRAY + "REM" + RESET + " " + " ".join(parts))


if __name__ == "__main__":
    main()
