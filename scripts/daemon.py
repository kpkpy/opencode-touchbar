#!/usr/bin/python3
"""OpenCode Touch Bar 主控（固定布局 + 动态内容，不因会话变化重启 MTMR）。

布局是固定写死的 9 个紧凑会话槽 + 各状态组件；会话数量变化只改缓存文件：
  - 空槽输出为空 -> MTMR 自动把宽度折叠为 0，不会闪屏/重启。
  - 状态组件按会话数决定是否显示（脚本读 ui_flags.json，不需要显示时输出空）：
      n<=3 : CPU/MEM + USAGE + RST + REM
      n<=5 : USAGE + RST + REM（CPU/MEM 让位）
      n<=7 : RST + REM（USAGE 让位）
      n<=9 : REM（RST 让位）
      n>=10: REM + 9 槽滚动窗口（双指左右滑）
"""
import base64
import json
import os
import subprocess
import time
import urllib.request

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(HOME, "Library/Caches/opencode-touchbar")
SLOTS_DIR = os.path.join(CACHE_DIR, "slots")
STATE_FILE = os.path.join(CACHE_DIR, "state.json")
FLAGS_FILE = os.path.join(CACHE_DIR, "ui_flags.json")
SCROLL_FILE = os.path.join(CACHE_DIR, "scroll_offset")
UI_MODE_FILE = os.path.join(CACHE_DIR, "ui_mode")
SERVICE_FILE = os.path.join(HOME, ".local/state/opencode/service.json")
CONFIG_DIR = os.path.join(HOME, ".config/opencode-touchbar")
ITEMS_FILE = os.path.join(HOME, "Library/Application Support/MTMR/items.json")
DAY_MS = 24 * 3600 * 1000
POLL_SEC = 1.2
SLOT_WIDTH = 94
MAX_SLOTS = 9
VISIBLE_SCROLL = 9
COL_PT = 8.6

RESET = "\x1b[0m"
GRAY = "\x1b[37m"
WHITE = "\x1b[97m"
BLUE = "\x1b[94m"


def api(service, path):
    auth = base64.b64encode(("opencode:" + service["password"]).encode()).decode()
    req = urllib.request.Request(
        service["url"].rstrip("/") + path,
        headers={"Authorization": "Basic " + auth, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=2.0) as r:
        body = r.read()
        if not body:
            return {}
        return json.loads(body.decode("utf-8")) or {}


def load_service():
    with open(SERVICE_FILE, encoding="utf-8") as f:
        return json.load(f)


def clip_title(raw, max_cols):
    text = "".join(ch for ch in (raw or "") if ch.isprintable())
    text = " ".join(text.split())
    return text[:max_cols]


def pending_confirmation_ids(service, candidate_ids):
    ids = set()
    if not service:
        return ids

    def collect(payload):
        data = (payload or {}).get("data") or []
        if isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    sid = item.get("sessionID") or item.get("sessionId")
                    if sid:
                        ids.add(sid)

    for path in ("/api/permission/request", "/api/form"):
        try:
            collect(api(service, path))
        except Exception:
            pass
    for sid in list(candidate_ids):
        for tpl in ("/api/session/%s/permission", "/api/session/%s/form"):
            try:
                collect(api(service, tpl % sid))
            except Exception:
                pass
    return ids


def ordered_sessions(service, active, sessions, now_ms):
    """返回 [(status, session_dict)]：confirm > unread(已完成未读) > working(运行中)。"""
    sessions = [s for s in sessions if isinstance(s, dict)]
    running = {
        sid for sid, v in (active or {}).items()
        if isinstance(v, dict) and v.get("type") == "running"
    }
    by_id = {s.get("id"): s for s in sessions if s.get("id")}
    run_list = [by_id[sid] for sid in running if sid in by_id]
    for sid in running:
        if sid not in by_id:
            run_list.append({"id": sid, "title": "", "time": {"updated": 0}})
    run_list.sort(key=lambda s: (((s.get("time") or {}).get("updated")) or 0), reverse=True)

    recent = sorted(
        sessions,
        key=lambda s: (((s.get("time") or {}).get("updated")) or 0),
        reverse=True,
    )
    unread = []
    for s in recent:
        sid = s.get("id")
        if not sid or sid in running:
            continue
        t = s.get("time") or {}
        idle = t.get("idle")
        viewed = t.get("viewed")
        if idle and now_ms - idle < DAY_MS and (viewed is None or idle > viewed + 500):
            unread.append(s)

    candidate_ids = set(running) | {s.get("id") for s in unread if s.get("id")}
    confirm_ids = pending_confirmation_ids(service, candidate_ids) if service else set()

    confirm_list, working_list, unread_list = [], [], []
    seen = set()
    for s in run_list:
        sid = s.get("id")
        (confirm_list if sid in confirm_ids else working_list).append(s)
        seen.add(sid)
    for s in unread:
        sid = s.get("id")
        if sid in seen:
            continue
        (confirm_list if sid in confirm_ids else unread_list).append(s)
        seen.add(sid)
    for sid in confirm_ids:
        if sid not in seen and sid in by_id:
            confirm_list.append(by_id[sid])
            seen.add(sid)
    return (
        [("confirm", s) for s in confirm_list]
        + [("unread", s) for s in unread_list]
        + [("working", s) for s in working_list]
    )


def make_slot(sid, title, status, width=SLOT_WIDTH):
    raw = " ".join("".join(ch for ch in (title or "") if ch.isprintable()).split())
    if len(raw) > 48:
        raw = raw[:48]
    return {"id": sid, "mode": status, "title": raw}


def read_offset():
    try:
        with open(SCROLL_FILE, encoding="utf-8") as f:
            return int(f.read().strip() or "0")
    except Exception:
        return 0


def esc_item():
    return {
        "type": "staticButton",
        "title": "ESC",
        "width": 60,
        "align": "left",
        "actions": [{"trigger": "singleTap", "action": "hidKey", "keycode": 53}],
    }


def slot_item(idx, width=SLOT_WIDTH):
    return {
        "type": "shellScriptTitledButton",
        "refreshInterval": 0.9,
        "align": "left",
        "bordered": False,
        "source": {"inline": "/bin/sh '%s/slot.sh' %d" % (CONFIG_DIR, idx)},
        "actions": [
            {
                "trigger": "singleTap",
                "action": "shellScript",
                "executablePath": "/usr/bin/python3",
                "shellArguments": ["%s/session_click.py" % CONFIG_DIR, str(idx)],
            }
        ],
    }


def status_items():
    return [
        {
            "type": "shellScriptTitledButton",
            "refreshInterval": 2,
            "align": "left",
            "bordered": False,
            "source": {"inline": "/usr/bin/python3 %s/sysinfo.py mini" % CONFIG_DIR},
            "actions": [
                {
                    "trigger": "singleTap",
                    "action": "shellScript",
                    "executablePath": "/usr/bin/python3",
                    "shellArguments": ["%s/sysinfo.py" % CONFIG_DIR, "open"],
                }
            ],
        },
        {
            "type": "shellScriptTitledButton",
            "refreshInterval": 2,
            "align": "right",
            "bordered": False,
            "source": {"inline": "/usr/bin/python3 %s/usage.py" % CONFIG_DIR},
            "actions": [
                {
                    "trigger": "singleTap",
                    "action": "shellScript",
                    "executablePath": "/usr/bin/python3",
                    "shellArguments": ["%s/usage.py" % CONFIG_DIR, "detail"],
                }
            ],
        },
        {
            "type": "shellScriptTitledButton",
            "refreshInterval": 2,
            "align": "right",
            "bordered": False,
            "source": {"inline": "/usr/bin/python3 %s/expiry.py" % CONFIG_DIR},
            "actions": [
                {
                    "trigger": "singleTap",
                    "action": "shellScript",
                    "executablePath": "/usr/bin/python3",
                    "shellArguments": ["%s/quota.py" % CONFIG_DIR, "refresh"],
                }
            ],
        },
        {
            "type": "shellScriptTitledButton",
            "refreshInterval": 2,
            "align": "right",
            "bordered": False,
            "source": {"inline": "/usr/bin/python3 %s/quota.py all" % CONFIG_DIR},
            "actions": [
                {
                    "trigger": "singleTap",
                    "action": "shellScript",
                    "executablePath": "/usr/bin/python3",
                    "shellArguments": ["%s/quota.py" % CONFIG_DIR, "refresh"],
                }
            ],
        },
    ]


def swipe_items():
    return [
        {
            "type": "swipe",
            "fingers": 2,
            "direction": "left",
            "minOffset": 18,
            "sourceBash": {"inline": "/usr/bin/python3 '%s/scroll_sessions.py' next" % CONFIG_DIR},
        },
        {
            "type": "swipe",
            "fingers": 2,
            "direction": "right",
            "minOffset": 18,
            "sourceBash": {"inline": "/usr/bin/python3 '%s/scroll_sessions.py' prev" % CONFIG_DIR},
        },
    ]


def static_items():
    """固定布局：ESC + 9 个会话槽 + 4 个状态组件 + 2 个滑动手势。"""
    items = [esc_item()]
    items += [slot_item(i) for i in range(1, MAX_SLOTS + 1)]
    items += status_items()
    items += swipe_items()
    return items


def write_if_changed(path, content):
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == content:
                return False
    except Exception:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
    os.replace(tmp, path)
    return True


def write_slot_files(entries):
    os.makedirs(SLOTS_DIR, exist_ok=True)
    for idx in range(1, MAX_SLOTS + 1):
        tile = entries.get(idx)
        mode = tile.get("mode") if tile else "empty"
        write_if_changed(os.path.join(SLOTS_DIR, "%d.mode" % idx), mode)
        write_if_changed(os.path.join(SLOTS_DIR, "%d.title" % idx), (tile or {}).get("title") or "")


def ui_is_detail():
    try:
        with open(UI_MODE_FILE, encoding="utf-8") as f:
            return f.read().strip() == "detail"
    except Exception:
        return False


def restart_mtmr():
    subprocess.Popen(
        ["/bin/sh", "-c", "sleep 0.2; pkill -x MTMR; sleep 0.35; /usr/bin/open -a /Applications/MTMR.app"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main():
    os.makedirs(CACHE_DIR, exist_ok=True)
    os.makedirs(SLOTS_DIR, exist_ok=True)
    if not ui_is_detail():
        layout = json.dumps(static_items(), ensure_ascii=False, indent=2)
        if write_if_changed(ITEMS_FILE, layout):
            restart_mtmr()

    failures = 0
    while True:
        online = True
        sessions = []
        active = {}
        service = None
        try:
            service = load_service()
            active = (api(service, "/api/session/active") or {}).get("data") or {}
            sessions = (api(service, "/api/session") or {}).get("data") or []
            failures = 0
        except Exception:
            failures += 1
            online = failures < 2

        now_ms = time.time() * 1000
        ordered = ordered_sessions(service, active, sessions, now_ms) if online else []
        n = len(ordered)

        flags = {
            "n": n,
            "cpu": n <= 3,
            "usage": n <= 5,
            "expiry": n <= 7,
            "quota": True,
        }
        write_if_changed(FLAGS_FILE, json.dumps(flags, ensure_ascii=False))

        entries = {}
        if n >= 10:
            raw = read_offset()
            max_off = max(0, n - VISIBLE_SCROLL)
            off = max(0, min(max_off, raw))
            if off != raw:
                write_if_changed(SCROLL_FILE, str(off))
            for i in range(VISIBLE_SCROLL):
                status, s = ordered[off + i]
                entries[i + 1] = make_slot(s.get("id") or "", s.get("title") or "", status)
        else:
            raw = read_offset()
            if raw != 0:
                write_if_changed(SCROLL_FILE, "0")
            for i in range(n):
                status, s = ordered[i]
                entries[i + 1] = make_slot(s.get("id") or "", s.get("title") or "", status)

        write_slot_files(entries)
        click_map = {
            str(idx): {"kind": "session", "id": tile["id"]}
            for idx, tile in entries.items()
        }
        write_if_changed(STATE_FILE, json.dumps({"slots": click_map}, ensure_ascii=False))
        time.sleep(POLL_SEC)


if __name__ == "__main__":
    main()
