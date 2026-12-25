#!/usr/bin/python3
"""CPU / MEM 极简组件：各用一条 Braille 点阵横条表示当前利用率，点击看明细。

用法：
  sysinfo.py mini    输出 Touch Bar 的 CPU / MEM 单条点阵条（每 3 秒调用一次）
  sysinfo.py detail  弹出 CPU / 内存明细
"""
import ctypes
import json
import os
import re
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(HOME, "Library/Caches/opencode-touchbar")
STATE = os.path.join(CACHE_DIR, "sysinfo-state.json")
GRAY = "\x1b[37m"
WHITE = "\x1b[97m"
RESET = "\x1b[0m"
SEP = " " + GRAY + "·" + RESET + " "

LIBC = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
LIBC.mach_host_self.restype = ctypes.c_uint32
LIBC.host_statistics.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
LIBC.host_statistics.restype = ctypes.c_int

# 每列从上到下
COL_BITS = (0x01, 0x02, 0x04, 0x40, 0x08, 0x10, 0x20, 0x80)


class HostCpuLoad(ctypes.Structure):
    _fields_ = [("cpu_ticks", ctypes.c_uint32 * 4)]


def read_state():
    try:
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def write_state(state):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = STATE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.replace(tmp, STATE)
    except Exception:
        pass


def cpu_ticks():
    try:
        info = HostCpuLoad()
        count = ctypes.c_uint32(4)
        if LIBC.host_statistics(LIBC.mach_host_self(), 3, ctypes.byref(info), ctypes.byref(count)) == 0:
            return [int(v) for v in info.cpu_ticks]
    except Exception:
        pass
    return None


def cpu_percent(prev_ticks):
    now = cpu_ticks()
    if not now:
        return None, None
    if prev_ticks and len(prev_ticks) == 4:
        d = [max(0, now[i] - prev_ticks[i]) for i in range(4)]
    else:
        d = now
    total = sum(d)
    if total <= 0:
        return 0.0, now
    return 100.0 * (d[0] + d[1] + d[3]) / total, now


def mem_info():
    try:
        out = subprocess.check_output(["/usr/bin/vm_stat"], text=True, timeout=1.5)
        pages = {}
        for line in out.splitlines():
            m = re.match(r"Pages (active|wired down|occupied by compressor):\s+(\d+)\.", line)
            if m:
                pages[m.group(1)] = int(m.group(2))
        page_size = 16384
        m = re.search(r"page size of (\d+) bytes", out)
        if m:
            page_size = int(m.group(1))
        size = ctypes.c_uint64(0)
        sz = ctypes.c_size_t(ctypes.sizeof(size))
        if LIBC.sysctlbyname(b"hw.memsize", ctypes.byref(size), ctypes.byref(sz), None, 0) != 0:
            size = ctypes.c_uint64(int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"], text=True).strip()))
        total = size.value
        active = pages.get("active", 0) * page_size
        wired = pages.get("wired down", 0) * page_size
        compressed = pages.get("occupied by compressor", 0) * page_size
        used = active + wired + compressed
        swap = "--"
        try:
            sw = subprocess.check_output(["/usr/sbin/sysctl", "-n", "vm.swapusage"], text=True, timeout=1.0)
            mm = re.search(r"used = ([0-9.]+)([MG])", sw)
            if mm:
                swap = "%s%s" % (mm.group(1), mm.group(2))
        except Exception:
            pass
        return {
            "used": used,
            "total": total,
            "pct": max(0.0, min(100.0, 100.0 * used / total)) if total else 0.0,
            "active": active,
            "wired": wired,
            "compressed": compressed,
            "swap": swap,
        }
    except Exception:
        return None


def bar(pct):
    """0-100% -> 2 个 Braille 字符的横向点阵条（从下到上、从左到右填充，16 格）。"""
    if pct is None:
        return GRAY + "--" + RESET
    dots = int(round(max(0.0, min(100.0, pct)) / 100.0 * 16))
    dots = max(0, min(16, dots))
    chars = []
    for cell in range(2):
        bits = 0
        for col_in_cell in range(2):
            col = cell * 2 + col_in_cell
            for row_from_bottom in range(4):
                idx = col * 4 + row_from_bottom
                if idx < dots:
                    dot_index = (3 - row_from_bottom) + col_in_cell * 4
                    bits |= COL_BITS[dot_index]
        chars.append(chr(0x2800 + bits))
    return WHITE + "".join(chars) + RESET


def gb(n):
    return "%.1fG" % (n / (1024.0 ** 3))



def _visible(key):
    try:
        with open(os.path.expanduser("~/Library/Caches/opencode-touchbar/ui_flags.json"), encoding="utf-8") as f:
            return bool(json.load(f).get(key, True))
    except Exception:
        return True

def mini():
    if not _visible("cpu"):
        return
    state = read_state()
    cpu, ticks = cpu_percent(state.get("cpu_ticks"))
    mem = mem_info()
    if ticks:
        state["cpu_ticks"] = ticks
    if cpu is not None:
        state["cpu"] = cpu
    if mem is not None:
        state["mem"] = mem
    state["ts"] = time.time()
    write_state(state)
    cpu_bar = bar(cpu if cpu is not None else None)
    mem_bar = bar(mem["pct"] if mem else None)
    print(GRAY + "CPU" + RESET + " " + cpu_bar + SEP + GRAY + "MEM" + RESET + " " + mem_bar)


def fmt_load():
    try:
        a, b, c = os.getloadavg()
        return "%.2f/%.2f/%.2f" % (a, b, c)
    except Exception:
        return "--"


def detailbar():
    state = read_state()
    cpu, ticks = cpu_percent(state.get("cpu_ticks"))
    mem = mem_info()
    if ticks:
        state["cpu_ticks"] = ticks
    if cpu is not None:
        state["cpu"] = cpu
    if mem is not None:
        state["mem"] = mem
    state["ts"] = time.time()
    write_state(state)
    if cpu is None:
        cpu = state.get("cpu")
    cores = os.cpu_count() or 0
    load_s = fmt_load()
    d = []
    if cpu is None:
        d.append(GRAY + "CPU" + RESET + " " + WHITE + "--" + RESET)
    else:
        d.append(GRAY + "CPU" + RESET + " " + WHITE + "%.0f%%" % cpu + RESET)
    d.append(GRAY + "%d cores" % cores + RESET)
    d.append(GRAY + "load" + RESET + " " + WHITE + load_s + RESET)
    if mem:
        d.append(GRAY + "MEM" + RESET + " " + WHITE + "%.0f%%" % mem["pct"] + RESET)
        d.append(WHITE + "%s/%s" % (gb(mem["used"]), gb(mem["total"])) + RESET)
        d.append(GRAY + "active" + RESET + " " + WHITE + gb(mem["active"]) + RESET)
        d.append(GRAY + "wired" + RESET + " " + WHITE + gb(mem["wired"]) + RESET)
        d.append(GRAY + "comp" + RESET + " " + WHITE + gb(mem["compressed"]) + RESET)
        d.append(GRAY + "swap" + RESET + " " + WHITE + mem["swap"] + RESET)
    else:
        d.append(GRAY + "MEM" + RESET + " " + WHITE + "--" + RESET)
    print(SEP.join(d))


def _write_items(items):
    p = os.path.expanduser("~/Library/Application Support/MTMR/items.json")
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _restart_mtmr():
    subprocess.Popen(
        ["/bin/sh", "-c", "sleep 0.25; pkill -x MTMR; sleep 0.35; /usr/bin/open -a /Applications/MTMR.app"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def open_detail():
    os.makedirs(CACHE_DIR, exist_ok=True)
    mode_file = os.path.join(CACHE_DIR, "ui_mode")
    items_file = os.path.expanduser("~/Library/Application Support/MTMR/items.json")
    compact_copy = os.path.join(CACHE_DIR, "compact_items.json")
    try:
        cur_mode = open(mode_file).read().strip() if os.path.exists(mode_file) else ""
    except Exception:
        cur_mode = ""
    if cur_mode != "detail":
        try:
            with open(items_file, encoding="utf-8") as f:
                compact = f.read()
            with open(compact_copy, "w", encoding="utf-8") as f:
                f.write(compact)
        except Exception:
            pass
        with open(mode_file, "w") as f:
            f.write("detail")
    detail_items = [
        {
            "type": "shellScriptTitledButton",
            "refreshInterval": 3600,
            "width": 78,
            "align": "left",
            "bordered": False,
            "source": {"inline": "printf '\xe2\x86\x90 BACK'"},
            "actions": [{
                "trigger": "singleTap",
                "action": "shellScript",
                "executablePath": "/usr/bin/python3",
                "shellArguments": [os.path.abspath(__file__), "close"],
            }],
        },
        {
            "type": "shellScriptTitledButton",
            "refreshInterval": 2,
            "width": 940,
            "align": "left",
            "bordered": False,
            "source": {"inline": "/usr/bin/python3 %s detailbar" % os.path.abspath(__file__)},
        },
    ]
    _write_items(detail_items)
    _restart_mtmr()


def close_detail():
    cache_dir = CACHE_DIR
    items_file = os.path.expanduser("~/Library/Application Support/MTMR/items.json")
    compact_copy = os.path.join(cache_dir, "compact_items.json")
    mode_file = os.path.join(cache_dir, "ui_mode")
    if os.path.exists(compact_copy):
        with open(compact_copy, encoding="utf-8") as f:
            content = f.read()
        tmp = items_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp, items_file)
    try:
        with open(mode_file, "w") as f:
            f.write("compact")
    except Exception:
        pass
    _restart_mtmr()


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else "mini"
    if arg == "open":
        open_detail()
    elif arg == "close":
        close_detail()
    elif arg == "detailbar":
        detailbar()
    else:
        mini()


if __name__ == "__main__":
    main()
