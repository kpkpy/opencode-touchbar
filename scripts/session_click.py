#!/usr/bin/python3
"""点击会话槽位：唤起 OpenCode，打开对应会话（深链），并标记已读。"""
import base64
import json
import os
import subprocess
import sys
import urllib.request

STATE_FILE = os.path.expanduser("~/Library/Caches/opencode-touchbar/state.json")
SERVICE_FILE = os.path.expanduser("~/.local/state/opencode/service.json")


def read_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def activate_only():
    subprocess.Popen(
        ["/usr/bin/open", "-a", "/Applications/OpenCode.app"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main():
    if len(sys.argv) < 2:
        return
    arg = sys.argv[1]
    sid = None
    if arg.startswith("ses_"):
        sid = arg
    else:
        slot = (read_state().get("slots") or {}).get(arg) or {}
        if slot.get("kind") == "session":
            sid = slot.get("id")
        else:
            activate_only()
            return
    if not sid:
        activate_only()
        return
    try:
        import time

        with open(SERVICE_FILE, encoding="utf-8") as f:
            service = json.load(f)
        auth = base64.b64encode(("opencode:" + service["password"]).encode()).decode()
        payload = json.dumps({"idle": int(time.time() * 1000)}).encode("utf-8")
        req = urllib.request.Request(
            service["url"].rstrip("/") + "/api/session/%s/view" % sid,
            data=payload,
            method="POST",
            headers={
                "Authorization": "Basic " + auth,
                "Content-Type": "application/json",
                "Content-Length": str(len(payload)),
            },
        )
        urllib.request.urlopen(req, timeout=1.5).read()
    except Exception:
        pass
    subprocess.Popen(
        ["/usr/bin/open", "opencode://session/%s" % sid],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


if __name__ == "__main__":
    main()
