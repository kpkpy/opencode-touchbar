#!/bin/sh
# OpenCode Touch Bar installer (per-user, no sudo).
set -eu
ROOT=$(cd "$(dirname "$0")" && pwd)
DEST="$HOME/.config/opencode-touchbar"
CACHE="$HOME/Library/Caches/opencode-touchbar"
AGENTS="$HOME/Library/LaunchAgents"

echo "Installing OpenCode Touch Bar..."
mkdir -p "$DEST" "$CACHE/slots" "$AGENTS"
cp "$ROOT"/scripts/* "$DEST"/
chmod +x "$DEST"/*.py "$DEST"/slot.sh

cat > "$AGENTS/local.opencode-touchbar-daemon.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>local.opencode-touchbar-daemon</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>$DEST/daemon.py</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ProcessType</key><string>Background</string>
  <key>LowPriorityIO</key><true/>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/opencode-touchbar-daemon.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/opencode-touchbar-daemon.log</string>
</dict>
</plist>
PLIST

cat > "$AGENTS/local.opencode-touchbar.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>local.opencode-touchbar</string>
  <key>ProgramArguments</key>
  <array><string>/usr/bin/open</string><string>-a</string><string>/Applications/MTMR.app</string></array>
  <key>RunAtLoad</key><true/>
  <key>LimitLoadToSessionType</key><string>Aqua</string>
</dict>
</plist>
PLIST

launchctl bootout "gui/$(id -u)/local.opencode-touchbar-daemon" 2>/dev/null || true
sleep 1
launchctl bootstrap "gui/$(id -u)" "$AGENTS/local.opencode-touchbar-daemon.plist"

echo "Installed scripts to $DEST"
echo "Now: open MTMR (patched build) once, grant Accessibility, then restart MTMR."
echo "Optional: install tbkeep and set Touch Bar brightness, e.g.: tbkeep 90"
