#!/usr/bin/python3
"""额度重置时间：列出 5H / W / M 三个窗口的本地重置时间。"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quota import GRAY, RESET, refresh  # noqa: E402


def local_dt(raw):
    if not raw:
        return None
    try:
        when = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return when.astimezone()
    except Exception:
        return None



def _visible(key):
    try:
        with open(os.path.expanduser("~/Library/Caches/opencode-touchbar/ui_flags.json"), encoding="utf-8") as f:
            return bool(json.load(f).get(key, True))
    except Exception:
        return True

def main():
    if not _visible("expiry"):
        return
    snap = refresh()
    usage = (snap or {}).get("usage") or {}
    specs = (
        ("rolling", "5H", lambda d: d.strftime("%H:%M")),
        ("weekly", "W", lambda d: d.strftime("%a")),
        ("monthly", "M", lambda d: str(d.day)),
    )
    parts = []
    for key, label, fmt in specs:
        when = local_dt((usage.get(key) or {}).get("resetsAt"))
        stamp = fmt(when) if when else "--"
        parts.append(GRAY + label + RESET + " " + stamp)
    dot = GRAY + "·" + RESET
    print(GRAY + "RST" + RESET + " " + dot.join(parts))


if __name__ == "__main__":
    main()
