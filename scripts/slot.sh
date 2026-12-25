#!/bin/sh
# 紧凑会话槽：状态点 + 3 个字，标题超过 3 字时逐字滚动
export LC_ALL=en_US.UTF-8
D="$HOME/Library/Caches/opencode-touchbar/slots"
n="$1"
mode=$(cat "$D/$n.mode" 2>/dev/null)
case "$mode" in
  ""|empty) exit 0 ;;
esac
title=$(cat "$D/$n.title" 2>/dev/null)
len=${#title}
if [ "$len" -gt 3 ]; then
  off=$(( $(date +%s) % len ))
  win="${title:$off:3}"
else
  win="$title"
fi
case "$mode" in
  working)
    phase=$(( $(date +%s) % 4 ))
    case "$phase" in
      0) printf '\033[97m■\033[0m ' ;;
      1) printf '\033[37m■\033[0m ' ;;
      2) printf '\033[90m■\033[0m ' ;;
      *) printf '\033[37m■\033[0m ' ;;
    esac
    printf '%s' "$win"
    ;;
  unread)
    printf '\033[97m■\033[0m %s' "$win"
    ;;
  confirm)
    printf '\033[94m▣\033[0m \033[94m%s\033[0m' "$win"
    ;;
esac
