#!/usr/bin/python3
"""USAGE 点阵柱状图：最近 24 小时每小时 token 消耗。

每个 Braille 字符包含 2 列（2 小时），共 12 个字符 = 24 根细柱。
柱高按 24 小时内最忙的一小时归一化（满格 = 峰值小时）。
"""
import json
import os
import sqlite3
import subprocess
import sys
import time

DB = os.path.expanduser("~/.local/share/opencode/opencode.db")
BUCKETS = 24
GRAY = "\x1b[37m"
WHITE = "\x1b[97m"
RESET = "\x1b[0m"

LEFT_BITS = (0x01, 0x02, 0x04, 0x40)
RIGHT_BITS = (0x08, 0x10, 0x20, 0x80)


def token_total(tokens):
    if not isinstance(tokens, dict):
        return 0
    cache = tokens.get("cache") or {}
    return (
        int(tokens.get("input") or 0)
        + int(tokens.get("output") or 0)
        + int(tokens.get("reasoning") or 0)
        + int(cache.get("read") or 0)
        + int(cache.get("write") or 0)
    )


def hourly_totals(now_s):
    cur_hour = int(now_s // 3600)
    start_ms = (cur_hour - (BUCKETS - 1)) * 3600 * 1000
    totals = {}
    if not os.path.exists(DB):
        return [0] * BUCKETS
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=1.5)
    try:
        cur = con.cursor()
        cur.execute(
            "SELECT time_created, data FROM session_message "
            "WHERE time_created >= ? AND type = 'assistant'",
            (start_ms,),
        )
        base = cur_hour - (BUCKETS - 1)
        for t, data in cur.fetchall():
            try:
                obj = json.loads(data)
            except Exception:
                continue
            total = token_total(obj.get("tokens"))
            if total <= 0:
                continue
            idx = int(t // 3600000) - base
            if 0 <= idx < BUCKETS:
                totals[idx] = totals.get(idx, 0) + total
    finally:
        con.close()
    return [totals.get(i, 0) for i in range(BUCKETS)]


def braille_bars(values):
    """24 个小时值 -> 12 个 Braille 字符（24 根点阵细柱）。"""
    top = max(values) if values else 0
    if top <= 0:
        return ""
    heights = []
    for value in values:
        if value <= 0:
            heights.append(0)
        else:
            height = int((value / top) * 4 + 0.5)
            heights.append(max(1, min(4, height)))
    chars = []
    for i in range(0, len(heights), 2):
        bits = 0
        for col in range(2):
            h = heights[i + col] if i + col < len(heights) else 0
            for row in range(4):
                if row >= 4 - h:
                    bits |= (LEFT_BITS if col == 0 else RIGHT_BITS)[row]
        chars.append(chr(0x2800 + bits))
    return "".join(chars)


def human(n):
    if n >= 100_000_000:
        return "%.1f亿" % (n / 100_000_000)
    if n >= 10_000:
        return "%.1f万" % (n / 10_000)
    return str(n)


def detail():
    """点击 USAGE 点阵图时弹出说明与统计。"""
    try:
        values = hourly_totals(time.time())
        total = sum(values)
        peak = max(values) if values else 0
        peak_idx = values.index(peak) if peak else -1
        now_hour = values[-1] if values else 0
        hour_label = ""
        if peak_idx >= 0:
            ts = (int(time.time() // 3600) - (BUCKETS - 1) + peak_idx) * 3600
            hour_label = time.strftime("%m-%d %H:00", time.localtime(ts))
        msg = (
            "USAGE 点阵图 = 最近 %d 小时每小时 token 消耗\n"
            "• 每根细柱 = 1 小时（每个 Braille 字符含相邻 2 小时）\n"
            "• 柱高按窗口内峰值归一化：满格 = 峰值小时\n"
            "• 最近 %d 小时合计：%s tokens\n"
            "• 峰值：%s tokens/小时（%s）\n"
            "• 当前小时：%s tokens"
            % (BUCKETS, BUCKETS, human(total), human(peak), hour_label or "--", human(now_hour))
        )
    except Exception as exc:
        msg = "读取用量数据失败：%s" % exc
    script = (
        "on run argv\n"
        "  display dialog (item 1 of argv) with title \"OpenCode USAGE\" "
        "buttons {\"好\"} default button 1 with icon note\n"
        "end run"
    )
    subprocess.Popen(
        ["/usr/bin/osascript", "-e", script, msg],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )



def _visible(key):
    try:
        with open(os.path.expanduser("~/Library/Caches/opencode-touchbar/ui_flags.json"), encoding="utf-8") as f:
            return bool(json.load(f).get(key, True))
    except Exception:
        return True

def main():
    if len(sys.argv) > 1 and sys.argv[1] == "detail":
        detail()
        return
    if not _visible("usage"):
        return
    try:
        values = hourly_totals(time.time())
        chart = braille_bars(values)
        if not chart:
            print(GRAY + "USAGE --" + RESET)
        else:
            print(GRAY + "USAGE" + RESET + " " + WHITE + chart + RESET)
    except Exception:
        print(GRAY + "USAGE --" + RESET)


if __name__ == "__main__":
    main()
