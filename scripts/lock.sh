#!/usr/bin/env bash
# hyprmatrixlock — lock the screen with live Matrix rain behind the password prompt.
#
# How it works:
#   swaylock-plugin locks the session (ext-session-lock-v1) and runs a "wallpaper"
#   program as the lock screen background. With --command-each it starts one copy
#   per monitor. Inside the lock, only the wallpaper protocol (layer-shell) exists,
#   and a terminal can't start without the normal window protocol (xdg-shell).
#   windowtolayer bridges that: it gives the terminal a "window" and turns it into
#   a wallpaper layer. The terminal then runs matrix.sh (unimatrix or cmatrix).
#
#   Terminal:
#     - Alacritty, on a solid background color (default).
#     - Rio, when install.py was given a wallpaper (rio/config.toml exists):
#       Rio draws the image itself, behind the rain. A transparent terminal can't
#       do this: swaylock-plugin doesn't draw its own image= when a background
#       program is set, and nothing below the terminal is visible.
#   (kitty does NOT work here: inside the lock it bypasses windowtolayer and fails
#    with "Failed to find xdg-shell".)
#
#   When you unlock, swaylock-plugin stops the background programs itself —
#   no pgrep, no kill -9, no focusing monitors one by one.

set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Don't stack a second lock on top of a running one (e.g. keybind + hypridle).
if pidof -q swaylock-plugin; then
    exit 0
fi

# %q quotes the paths so a folder name with spaces can't break the command.
# Keep each printf on one logical command: a broken line continuation once
# split the command in two.
if [[ -f "$DIR/rio/config.toml" ]]; then
    # env: makes sure Rio finds its config however swaylock-plugin starts the command.
    background_cmd=$(printf 'env RIO_CONFIG_HOME=%q windowtolayer -- rio -e %q' \
        "$DIR/rio" "$DIR/matrix.sh")
else
    background_cmd=$(printf 'windowtolayer -- alacritty --config-file %q -e %q' \
        "$DIR/alacritty.toml" "$DIR/matrix.sh")
fi

# Everything swaylock-plugin and the rain print goes to this log, so if the lock
# ever dies you can see why:  less ~/.cache/hyprmatrixlock.log
# (Kept in ~/.cache, not /run/user: that folder is wiped on logout/reboot,
#  which is exactly how you recover from a dead lock.)
LOG="${XDG_CACHE_HOME:-$HOME/.cache}/hyprmatrixlock.log"
mkdir -p "$(dirname "$LOG")"

exec swaylock-plugin --debug --config "$DIR/swaylock.conf" \
    --command-each "$background_cmd" >"$LOG" 2>&1
