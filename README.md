<div align="center">

<img src="docs/assets/logo.svg" width="96" alt="OpenCode Touch Bar logo">

# OpenCode Touch Bar

**A pixel-perfect, zero-noise Touch Bar cockpit for [OpenCode](https://opencode.ai).**

Live session strip · plan quota capsules · token burn chart · CPU/MEM micro gauges · reset clock — all rendered in a monochrome pixel aesthetic on your MacBook Pro Touch Bar.

[![macOS](https://img.shields.io/badge/macOS-12%2B-000?style=flat-square&logo=apple)](#requirements)
[![Touch Bar](https://img.shields.io/badge/hardware-Touch%20Bar-000?style=flat-square)](#requirements)
[![Python](https://img.shields.io/badge/python-3.9%2B-000?style=flat-square&logo=python)](#requirements)
[![License](https://img.shields.io/badge/license-MIT-a8abf7?style=flat-square)](LICENSE)

</div>

![OpenCode Touch Bar — live sessions](docs/assets/touchbar-sessions.png)

## Why

When you run several OpenCode sessions in parallel, the Touch Bar is the one screen that is always in your peripheral vision — but the stock bar wastes it on shortcuts you never touch.

**OpenCode Touch Bar turns it into a tiny, calm cockpit:**

- **Sessions that need you stay visible.** Running, completed-unread, and waiting-for-approval sessions are prioritized, compact, and one tap away.
- **Quota at a glance.** Braille dot-matrix capsules show remaining 5-hour, weekly, and monthly OpenCode Go quota with soft threshold warnings.
- **Token burn in 24 pixels.** A 24-hour dot-matrix chart of local token consumption, with a tap-to-open breakdown.
- **System vitals only when you are idle.** CPU/MEM dot bars appear when no session needs attention, and expand into a detailed panel on the Touch Bar.
- **It gets out of the way.** No flashy colors. No popups. No Touch Bar restarts when sessions finish.

## Screenshots

| Idle dashboard | Session strip | CPU / MEM detail |
| --- | --- | --- |
| ![idle](docs/assets/touchbar-idle.png) | ![sessions](docs/assets/touchbar-sessions.png) | ![detail](docs/assets/touchbar-detail.png) |

> Captured directly from a physical MacBook Pro Touch Bar (`screencapture -b`). Session titles in the screenshots are illustrative demo data.

## What is on the bar

### 1. Session strip

Each session is a **compact 3-character marquee tab** (status glyph + three scrolling characters of the title). It never eats the bar with a long title, yet tapping still opens the exact session through OpenCode's `opencode://session/<id>` deep link.

Priority from **left to right** — the things that need you most sit furthest left:

| Glyph | Meaning | Behaviour |
| --- | --- | --- |
| `▣` pastel blue | **Needs confirmation** — pending permission request or form | Steady highlight |
| `■` solid white | **Completed, unread** | Steady, stays on the bar until viewed |
| `■` breathing white/gray | **Running** | Slow 4-second breathing blink |

### 2. Progressive density

Status widgets are sacrificed only as the session count grows, and come back automatically when sessions finish. **ESC is never touched.**

| Sessions needing attention | What stays on the bar |
| --- | --- |
| `0` | Full idle dashboard: CPU/MEM + USAGE + RST + REM |
| `1–3` | Default active area + all four status widgets |
| `4–5` | Sessions expand into the CPU/MEM slot → USAGE + RST + REM stay |
| `6–7` | Sessions expand into the USAGE slot → RST + REM stay |
| `8–9` | Sessions expand into the RST slot → REM stays |
| `10+` | ESC + a **9-tab scrolling window** + REM. Two-finger swipe left/right to scroll |

Layout is **static at the MTMR level**. Empty slots collapse by returning an empty script output, so session count changes never restart MTMR and never flash the bar.

### 3. Quota capsules

`REM 5H ⣿⣿ W ⣷⠀ M ⣧⠀`

- Each gauge is 16 Braille dots (2 cells, 4×4 grid) filled left-to-right, bottom-to-top: one dot ≈ 6.25%.
- 5-hour (`5H`), weekly (`W`) and monthly (`M`) windows come from OpenCode Go's `/zen/go/v1/usage` endpoint.
- Remaining **below 20%** → soft amber; **below 10%** → soft coral.
- Tap a capsule to force-refresh the quota cache.

### 4. Reset clock

`RST 5H 22:46·W Mon·M 3`

- `5H` keeps time-of-day; `W` only keeps the weekday; `M` only keeps the day of month — all in local time from the API's `resetsAt`.

### 5. Token burn chart

`USAGE ⣄⢀⣰⣷⠀⠀⠀⠀⠀⠀⠀⢀`

- 24 hours = 24 thin dot-matrix columns (12 Braille cells).
- One column = one hour; height normalised to the busiest hour in the window.
- **Source: local `~/.local/share/opencode/opencode.db` only** — it is *not* plan-wide quota and does not include other machines using the same key.
- Tap the chart for a dialog with 24h total, peak hour, current hour, and an explanation.

### 6. CPU / MEM + Touch Bar detail

- When no more than 3 sessions need attention, two single horizontal dot-matrix bars show current CPU and memory utilisation (16 dots ≈ 6.25% steps).
- Tap the bars: the **whole Touch Bar** switches to a detail panel with `← BACK`:

  `← BACK   CPU 19% · 8 cores · load 5.16/4.31/4.06 · MEM 70% · 5.6G/8.0G · active 2.2G · wired 2.8G · comp 0.6G · swap 5.7G`

- Tap `← BACK` to return to the compact layer.

### 7. Pixel theme

- Display font: a licensed pixel font (this build uses **Zpix** at 14 pt; **not bundled** — see [Font licensing](#font-licensing)).
- Everything is monochrome: off-white values, light-gray labels, a single pastel periwinkle for confirmation-required sessions and amber/coral only for low quota.
- `ESC` is a native MTMR `staticButton` — it renders instantly and never disappears behind placeholders.
- Optional: Touch Bar brightness is held at 90% / ~323 nits by [tbkeep](https://github.com/c0ldsheep/macbook-touch-bar-flicker-fix) on Intel/T2 Macs.

## Requirements

- A MacBook Pro **with a physical Touch Bar**
- macOS 12+ (tested: macOS 15.6, MacBookPro15,2 Intel/T2)
- [OpenCode Desktop](https://opencode.ai) running locally
- [MTMR](https://github.com/Toxblh/MTMR) **0.29.1** — patched + rebuilt (see below)
- Python 3 (system `/usr/bin/python3`)
- A licensed CJK pixel display font

## Install

### 1. Build MTMR with the pixel font

MTMR 0.29.1 hardcodes the system font. `patches/mtmr-zpix-font.patch` contains the minimal changes needed:

1. `CustomButtonTouchBarItem.swift`: use `NSFont(name: "Zpix", size: 14)` (change the font name to your licensed pixel font).
2. Three small fixes so MTMR 0.29.1 compiles under Xcode 14.3 / Swift 5.8 (`CustomizerView`, `WidgetProtocol`, `CodexBarItems`, `<libproc.h>` bridging import).

```bash
git clone --depth 1 --branch v0.29.1 https://github.com/Toxblh/MTMR.git
cd MTMR
git apply /path/to/opencode-touchbar/patches/mtmr-zpix-font.patch
xcodebuild -project MTMR.xcodeproj -scheme MTMR -configuration Release \
  -derivedDataPath dd CODE_SIGNING_ALLOWED=NO build
codesign --force --deep --sign - dd/Build/Products/Release/MTMR.app
cp -R dd/Build/Products/Release/MTMR.app /Applications/MTMR.app
open -a /Applications/MTMR.app
```

Install your licensed pixel font into `~/Library/Fonts/`, then grant **Accessibility** to MTMR in *System Settings → Privacy & Security → Accessibility* and restart MTMR. Because re-signing changes the app identity, toggle MTMR off/on in Accessibility after rebuilding.

> Also disable MTMR's legacy multi-touch gestures so two-finger swipes are free for the 10+ session scroll window:
>
> `defaults write Toxblh.MTMR com.toxblh.mtmr.settings.multitouchGestures -bool false`

### 2. Install the Touch Bar scripts

```bash
git clone https://github.com/kpkpy/opencode-touchbar.git
cd opencode-touchbar
./install.sh
```

The installer copies `scripts/` to `~/.config/opencode-touchbar/`, writes two per-user LaunchAgents (`local.opencode-touchbar-daemon`, `local.opencode-touchbar`), and starts the daemon. Restart MTMR once afterwards.

### 3. (Optional) Hold Touch Bar brightness at 90%

On Intel/T2 MacBook Pros the Touch Bar backlight is a USB HID device. [tbkeep](https://github.com/c0ldsheep/macbook-touch-bar-flicker-fix) can pin it at a chosen level and keep it there:

```bash
tbkeep 90
```

> OLED burn-in is real: 90% is a reasonable ceiling, not a target to exceed.

## Data sources

| Widget | Source | Scope |
| --- | --- | --- |
| Sessions, confirm/unread state | OpenCode local service (`~/.local/state/opencode/service.json`), `/api/session`, `/api/session/active`, `/api/permission/request`, `/api/form` | Local OpenCode server |
| `REM 5H / W / M` and `RST` | `https://opencode.ai/zen/go/v1/usage` with the local OpenCode Go key | Plan-wide quota for that key |
| `USAGE` | `~/.local/share/opencode/opencode.db` (`session_message`, hourly buckets) | This Mac's local OpenCode only |
| `CPU`, `MEM` | Mach `host_statistics`, `vm_stat`, `sysctl` | This Mac |
| Names, prompts, responses | **never read** | — |

API keys are read from `~/.config/opencode/opencode.json` (fallback `~/.local/share/opencode/auth.json`) and are only sent to OpenCode's usage endpoint. Nothing is uploaded anywhere else.

## Repository layout

```
opencode-touchbar/
├── docs/
│   ├── index.html                 # GitHub Pages landing page
│   └── assets/                    # Touch Bar captures + logo
├── patches/
│   └── mtmr-zpix-font.patch       # MTMR 0.29.1 pixel-font + Xcode 14 build patch
├── scripts/
│   ├── daemon.py                  # session state → slots, flags, scroll window
│   ├── slot.sh                    # 3-char marquee + breathing/steady/confirm glyph
│   ├── session_click.py           # deep link opencode://session/<id> + mark viewed
│   ├── scroll_sessions.py         # 2-finger scroll offset (10+ sessions)
│   ├── quota.py                   # Braille quota capsules + warning colors
│   ├── expiry.py                  # compact RST line
│   ├── usage.py                   # 24h local token burn dot chart + popup detail
│   └── sysinfo.py                 # CPU/MEM dot bars + Touch Bar detail panel
├── install.sh
├── LICENSE
└── README.md
```

## Design notes

- **No hot reload.** MTMR 0.29.1 doesn't watch `items.json`; this project keeps a static 9-slot layout and lets empty script widgets collapse, so nothing flashes when a session completes.
- **Two-finger scroll, not one-finger drag.** MTMR's script widgets only expose tap/long-press gestures; the 10+ scrolling window is driven by two-finger swipe offsets, which is why MTMR's legacy two-finger volume/brightness gestures are disabled.
- **USAGE ≠ quota.** The dot chart measures local token throughput from OpenCode's SQLite database; the capsules measure plan quota from the API. Remote servers or other tools using the same API key affect `REM` but not `USAGE`.
- **Font licensing.** Fonts are *not* included in this repository. Zpix is free for personal use but requires a paid commercial license; if you need a permissive CJK pixel font, try [Fusion Pixel Font](https://github.com/TakWolf/fusion-pixel-font) (OFL-1.1) and update the font name in the MTMR patch.

## Credits

- [Toxblh/MTMR](https://github.com/Toxblh/MTMR) — MIT — the Touch Bar runtime this project is built on.
- [c0ldsheep/macbook-touch-bar-flicker-fix](https://github.com/c0ldsheep/macbook-touch-bar-flicker-fix) — MIT — Intel/T2 Touch Bar brightness control (`tbkeep`).
- Zpix pixel font by SolidZORO (not bundled; check its license before commercial use).
- Apple's `TouchBarServer` private system-modal Touch Bar APIs, as used by MTMR.

## License

MIT © OpenCode Touch Bar contributors. Third-party components keep their own licenses.
