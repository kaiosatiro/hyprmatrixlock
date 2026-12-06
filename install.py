#!/usr/bin/env python3
"""
hyprmatrixlock installer.

Copies the lock scripts to ~/.config/hyprmatrixlock and writes matrix.sh and
the terminal config with the colors, font and wallpaper you pick. It does NOT
edit your Hyprland config: it prints the lines to add instead.

Two setups:
  - no wallpaper:   Alacritty draws the rain on a solid color
  - with wallpaper: Rio draws the rain over your wallpaper image

Requires: swaylock-plugin, windowtolayer, unimatrix or cmatrix, and
alacritty (no wallpaper) or rio (with wallpaper).

Change settings any time, without the questions (anything you leave out is kept):
    python3 install.py --rain dracula-green --background true-black
    python3 install.py --rain "#00ff41" --background dracula-black
    python3 install.py --rain dracula-green --background true-black --wallpaper ~/Pictures/wall.jpg
    python3 install.py --rain dracula-green --background true-black --wallpaper none
    python3 install.py --rain dracula-green --background true-black --font-size 24 --font Hack
    python3 install.py --list
"""

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_SCRIPTS = Path(__file__).resolve().parent / "scripts"
TARGET = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "hyprmatrixlock"
FILES = ("lock.sh", "swaylock.conf")  # matrix.sh and the terminal configs are generated
PAM_FILE = Path("/etc/pam.d/swaylock-plugin")

# With a wallpaper, Rio is used instead of Alacritty (Alacritty can't show images).
# lock.sh picks Rio whenever rio/config.toml exists, so removing that file
# switches back to Alacritty.
ALACRITTY_CONFIG = TARGET / "alacritty.toml"
RIO_CONFIG = TARGET / "rio" / "config.toml"
DEFAULT_WALLPAPER_OPACITY = 0.4  # how much of the wallpaper shows over the background color
VULKAN_ICD_DIRS = (Path("/usr/share/vulkan/icd.d"), Path("/etc/vulkan/icd.d"))

# ---------------------------------------------------------------- colors
#
# How any color works: the matrix program always draws with the terminal's
# "green" slot, and the terminal config paints that slot with the color you
# choose. So the rain can be any color, from any theme, or any hex code.
#
# One table for both choices: name -> (normal, bright).
#   - rain uses both shades (bright = the highlighted letters)
#   - background uses the normal shade
# Themes: standard = kitty's built-in defaults, dracula = Dracula
# (~/.config/kitty/dracula.conf), alacritty = Alacritty's built-in defaults.
# standard-* and alacritty-* values were written from memory, not verified.
THEMES = ("standard", "dracula", "alacritty", "other")
COLORS = {
    "standard-black":    ("#000000", "#767676"),
    "standard-red":      ("#cc0403", "#f2201f"),
    "standard-green":    ("#19cb00", "#23fd00"),
    "standard-yellow":   ("#cecb00", "#fffd00"),
    "standard-blue":     ("#0d73cc", "#1a8fff"),
    "standard-magenta":  ("#cb1ed1", "#fd28ff"),
    "standard-cyan":     ("#0dcdcd", "#14ffff"),
    "standard-white":    ("#dddddd", "#ffffff"),

    "dracula-black":     ("#21222c", "#6272a4"),
    "dracula-red":       ("#ff5555", "#ff6e6e"),
    "dracula-green":     ("#50fa7b", "#69ff94"),
    "dracula-yellow":    ("#f1fa8c", "#ffffa5"),
    "dracula-purple":    ("#bd93f9", "#d6acff"),
    "dracula-pink":      ("#ff79c6", "#ff92df"),
    "dracula-cyan":      ("#8be9fd", "#a4ffff"),
    "dracula-white":     ("#f8f8f2", "#ffffff"),

    "alacritty-black":   ("#181818", "#6b6b6b"),
    "alacritty-red":     ("#ac4242", "#c55555"),
    "alacritty-green":   ("#90a959", "#aac474"),
    "alacritty-yellow":  ("#f4bf75", "#feca88"),
    "alacritty-blue":    ("#6a9fb5", "#82b8c8"),
    "alacritty-magenta": ("#aa759f", "#c28cb8"),
    "alacritty-cyan":    ("#75b5aa", "#93d3c3"),
    "alacritty-white":   ("#d8d8d8", "#f8f8f8"),

    "true-black":        ("#000000", "#000000"),
}
DEFAULT_RAIN = "dracula-green"
DEFAULT_BACKGROUND = "true-black"

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

# ---------------------------------------------------------------- fonts
#
# One size for whichever terminal is in use. Any installed monospace font works;
# these are suggestions. The rain's katakana (-l k) come from a fallback font
# unless the chosen font has them (Noto Sans Mono CJK JP and Unifont do).
DEFAULT_FONT = "JetBrainsMono Nerd Font"
DEFAULT_FONT_SIZE = 15.0
FONTS = {  # family -> Arch package
    "JetBrainsMono Nerd Font": "ttf-jetbrains-mono-nerd",
    "Terminus":                "terminus-font",
    "DejaVu Sans Mono":        "ttf-dejavu",
    "Hack":                    "ttf-hack",
    "Fira Code":               "ttf-fira-code",
    "Iosevka":                 "ttc-iosevka",
    "Noto Sans Mono CJK JP":   "noto-fonts-cjk",
    "Unifont":                 "ttf-unifont",
}


# ---------------------------------------------------------------- checks

def check_dependencies(terminal: str) -> str:
    """Return 'unimatrix' or 'cmatrix'; exit if a required program is missing."""
    missing = [p for p in ("swaylock-plugin", "windowtolayer", terminal) if shutil.which(p) is None]
    if missing:
        sys.exit(f"Missing: {', '.join(missing)}. Install them and run again.")
    for matrix in ("unimatrix", "cmatrix"):  # unimatrix preferred
        if shutil.which(matrix):
            return matrix
    sys.exit("Missing a matrix program: install unimatrix or cmatrix.")


def check_pam() -> None:
    # Without a PAM file named after the binary, the lock works but can never unlock.
    if not PAM_FILE.exists():
        print(
            "\n!! /etc/pam.d/swaylock-plugin not found.\n"
            "   Without it you will be able to lock but NOT unlock.\n"
            "   Fix:  echo 'auth include login' | sudo tee /etc/pam.d/swaylock-plugin\n"
            "   Do this before testing the lock."
        )


def check_vulkan() -> None:
    # Rio renders with Vulkan. With only vulkan-icd-loader installed (no driver),
    # it crashes at start with "enumerate_physical_devices: ERROR_INITIALIZATION_FAILED".
    if not any(d.is_dir() and any(d.glob("*.json")) for d in VULKAN_ICD_DIRS):
        print(
            "\n!! No Vulkan driver found. Rio needs one, or the lock shows no rain.\n"
            "   Arch: vulkan-intel (Intel), vulkan-radeon (AMD) or nvidia-utils (NVIDIA).\n"
            "   Check with:  vulkaninfo --summary   (package vulkan-tools)"
        )


def fingerprint_enabled() -> bool:
    """True if the swaylock-plugin PAM file uses pam_fprintd (fingerprint reader).

    Only reads the file; the installer never edits /etc/pam.d.
    """
    try:
        lines = PAM_FILE.read_text().splitlines()
    except OSError:
        return False
    return any(
        "pam_fprintd" in line and not line.lstrip().startswith("#") for line in lines
    )


def adapt_swaylock_conf(path: Path, fingerprint: bool) -> None:
    # swaylock only starts authentication when Enter is pressed. With a fingerprint
    # reader you press Enter on an empty field, so ignore-empty-password must go.
    if not fingerprint:
        return
    kept = [l for l in path.read_text().splitlines() if l.strip() != "ignore-empty-password"]
    path.write_text("\n".join(kept) + "\n")


# ---------------------------------------------------------------- previous run

def read_toml(path: Path) -> dict:
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def current_settings() -> dict:
    """Wallpaper, opacity, font and size written by the previous run.

    Rio's config wins when it exists (it's the one in use); otherwise Alacritty's.
    """
    rio, alacritty = read_toml(RIO_CONFIG), read_toml(ALACRITTY_CONFIG)
    # Color names are in the "# Rain: X | Background: Y" comment of the configs.
    rain, background = DEFAULT_RAIN, DEFAULT_BACKGROUND
    try:
        label = re.search(r"^# Rain: (\S+) \| Background: (\S+)",
                          ALACRITTY_CONFIG.read_text(), re.MULTILINE)
    except OSError:
        label = None
    if label and all(v in COLORS or HEX.match(v) for v in label.groups()):
        rain, background = label.groups()
    image = rio.get("window", {}).get("background-image", {})
    if rio:
        fonts = rio.get("fonts", {})
        size, family = fonts.get("size"), fonts.get("family")
    else:
        size = alacritty.get("font", {}).get("size")
        family = alacritty.get("font", {}).get("normal", {}).get("family")
    return {
        "wallpaper": image.get("path") or None,
        "opacity": image.get("opacity", DEFAULT_WALLPAPER_OPACITY),
        "font_size": float(size) if isinstance(size, (int, float)) else DEFAULT_FONT_SIZE,
        "font": family if isinstance(family, str) and family else DEFAULT_FONT,
        "rain": rain,
        "background": background,
    }


# ---------------------------------------------------------------- wallpaper

def resolve_wallpaper(value) -> Path | None:
    """'none' or empty -> no wallpaper; otherwise an existing image file."""
    if value is None or value.strip().lower() in ("", "none"):
        return None
    path = Path(value.strip()).expanduser().resolve()
    if not path.is_file():
        sys.exit(f"Wallpaper not found: {path}")
    return path


def ask_wallpaper(current) -> str:
    print("\nWallpaper behind the rain? (uses Rio instead of Alacritty)")
    print(f"  Enter = keep current ({current or 'none'}), a path to an image, or 'none'")
    answer = input(">>> ").strip()
    return answer if answer else (current or "none")


# ---------------------------------------------------------------- font

def valid_font_size(size: float) -> float:
    if not 4.0 <= size <= 200.0:
        sys.exit("--font-size must be between 4 and 200")
    return size


def ask_font_size(current: float) -> float:
    print(f"\nLetter size? Enter = keep current ({current}), 'default' = {DEFAULT_FONT_SIZE}, or a number like 24")
    answer = input(">>> ").strip().lower()
    if not answer:
        return current
    if answer == "default":
        return DEFAULT_FONT_SIZE
    try:
        return valid_font_size(float(answer))
    except ValueError:
        print(f"Not a number, keeping {current}.")
        return current


def installed_fonts() -> set | None:
    """Lower-cased family names fontconfig knows, or None if fc-list is missing."""
    if shutil.which("fc-list") is None:
        return None
    out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
    names = set()
    for line in out.splitlines():
        for name in line.split(","):  # one font can list several family names
            names.add(name.replace("\\", "").strip().lower())
    return names


def resolve_font(name: str, installed) -> str:
    """Check the font is installed; exit with the package to install if not."""
    name = name.strip()
    if installed is None:
        print("\n!! fc-list not found: can't check the font is installed.")
        return name
    if name.lower() not in installed:
        package = FONTS.get(name)
        hint = f" Install it with: sudo pacman -S {package}" if package else ""
        sys.exit(f"Font '{name}' is not installed (fc-list doesn't know it).{hint}")
    return name


def ask_font(current: str, installed) -> str:
    names = list(FONTS)
    print("\nFont? [x] = installed")
    for i, name in enumerate(names, 1):
        mark = " " if installed is None else ("x" if name.lower() in installed else " ")
        print(f"  ({i}) [{mark}] {name:<25} {FONTS[name]}")
    print(f"  Enter = keep current ({current}), a number, or any installed font name")
    answer = input(">>> ").strip()
    if not answer:
        return current
    if answer.isdigit() and 1 <= int(answer) <= len(names):
        return names[int(answer) - 1]
    return answer


# ---------------------------------------------------------------- colors

def resolve_color(value: str, what: str) -> tuple:
    """A name from COLORS, or any #rrggbb hex (used for both shades)."""
    if value in COLORS:
        return COLORS[value]
    if HEX.match(value):
        return (value.lower(), value.lower())
    sys.exit(f"Unknown {what} color '{value}'. Use a name from --list or a hex like #00ff41.")


def print_colors(default=None) -> list:
    """Print COLORS grouped by theme, two per line; return names in numbered order."""
    names = []
    for theme in THEMES:
        group = [n for n in COLORS if n.startswith(theme + "-") or (theme == "other" and n == "true-black")]
        if not group:
            continue
        print(f"  {theme}:")
        cells = []
        for name in group:
            names.append(name)
            normal, bright = COLORS[name]
            mark = "*" if name == default else " "
            cells.append(f"({len(names):>2}){mark}{name:<18} {normal}/{bright}")
        for i in range(0, len(cells), 2):
            print("    " + "   ".join(cells[i:i + 2]))
    return names


def choose_color(prompt: str, current: str) -> str:
    print(f"\n{prompt}  (* = current)")
    names = print_colors(current)
    print(f"  Enter = keep current ({current}), a number, a name, or any hex color like #00ff41")
    answer = input(">>> ").strip()
    if answer.isdigit() and 1 <= int(answer) <= len(names):
        return names[int(answer) - 1]
    if answer in COLORS or HEX.match(answer):
        return answer
    return current


# ---------------------------------------------------------------- generated files

def alacritty_config(rain: tuple, background: str, rain_label: str, bg_label: str,
                     font: str, font_size: float) -> str:
    normal, bright = rain
    return "\n".join([
        "# Generated by install.py. Run install.py again to change it.",
        f"# Rain: {rain_label} | Background: {bg_label}",
        "",
        "[font]",
        f"size = {font_size}",
        "",
        "[font.normal]",
        f"family = {json.dumps(font)}",
        "",
        "# The rain runs without -g, so this background shows through.",
        "[colors.primary]",
        f'background = "{background}"',
        "",
        "# The rain always draws with the 'green' slot; this is where its color is set.",
        "[colors.normal]",
        f'green = "{normal}"',
        "",
        "[colors.bright]",
        f'green = "{bright}"',
        "",
    ])


def rio_config(rain: tuple, background: str, rain_label: str, bg_label: str,
               wallpaper: Path, opacity: float, font: str, font_size: float) -> str:
    normal, bright = rain
    return "\n".join([
        "# Generated by install.py. Run install.py again to change it.",
        f"# Rain: {rain_label} | Background: {bg_label} | Wallpaper: {wallpaper}",
        "",
        "# The image is drawn over the background color: opacity 1.0 shows it at",
        "# full brightness, lower values dim it so the rain stands out.",
        "[window]",
        # json.dumps gives a valid TOML string, with quotes and backslashes escaped.
        f"background-image = {{ path = {json.dumps(str(wallpaper))}, opacity = {opacity} }}",
        "",
        "[fonts]",
        f"size = {font_size}",
        f"family = {json.dumps(font)}",
        "",
        "# No tab bar: it would show the program name as a title on the lock screen.",
        "[navigation]",
        'mode = "Plain"',
        "",
        "# The rain always draws with the 'green' slot; this is where its color is set.",
        "[colors]",
        f'background = "{background}"',
        f'green = "{normal}"',
        f'light-green = "{bright}"',
        "",
    ])


def matrix_script(matrix: str) -> str:
    # Always "green": the actual color comes from the terminal config.
    # No -g: the background (color or wallpaper) is the terminal's own.
    if matrix == "unimatrix":
        command = "unimatrix -a -c green -s 90 -l knnssaAg"
    else:
        command = "cmatrix -ab -C green"
    return (
        "#!/usr/bin/env bash\n"
        "# Generated by install.py. The rain color is set in alacritty.toml\n"
        "# (or rio/config.toml with a wallpaper), not here.\n"
        "# If this program exits, swaylock-plugin restarts it.\n"
        f"exec {command}\n"
    )


def make_executable(path: Path) -> None:
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


# ---------------------------------------------------------------- main

def main() -> None:
    parser = argparse.ArgumentParser(description="Install or change hyprmatrixlock.")
    parser.add_argument("--rain", help="rain color: a name from --list, or a hex like #00ff41")
    parser.add_argument("--background", help="background color: a name from --list, or a hex like #000000")
    parser.add_argument("--wallpaper", help="image to show behind the rain (uses Rio), or 'none'")
    parser.add_argument("--wallpaper-opacity", type=float,
                        help=f"0.0-1.0, how bright the wallpaper is (default {DEFAULT_WALLPAPER_OPACITY})")
    parser.add_argument("--font", help=f"font family (default {DEFAULT_FONT})")
    parser.add_argument("--font-size", type=float, help=f"letter size (default {DEFAULT_FONT_SIZE})")
    parser.add_argument("--list", action="store_true", help="list colors and fonts, then exit")
    args = parser.parse_args()
    # Catch typos in the options before any other output.
    if args.wallpaper_opacity is not None and not 0.0 <= args.wallpaper_opacity <= 1.0:
        sys.exit("--wallpaper-opacity must be between 0.0 and 1.0")
    if args.font_size is not None:
        valid_font_size(args.font_size)
    if args.rain is not None:
        resolve_color(args.rain, "rain")
    if args.background is not None:
        resolve_color(args.background, "background")

    if args.list:
        print("Colors (for --rain and --background):")
        print_colors()
        print("  or any hex color, like #00ff41")
        installed = installed_fonts()
        print("\nFonts (for --font) [x] = installed:")
        for name, package in FONTS.items():
            mark = " " if installed is None else ("x" if name.lower() in installed else " ")
            print(f"  [{mark}] {name:<25} {package}")
        print("  or any other installed monospace font")
        return

    quick = args.rain is not None and args.background is not None
    if not quick:
        print(__doc__)
        if input("Proceed? (Y/n) ").strip().lower() == "n":
            return

    # Anything not given on the command line is kept from the previous run
    # (quick mode) or asked, with the previous value as the Enter answer.
    old = current_settings()

    if args.wallpaper is not None:
        wallpaper = resolve_wallpaper(args.wallpaper)
    elif quick:
        wallpaper = resolve_wallpaper(old["wallpaper"])
    else:
        wallpaper = resolve_wallpaper(ask_wallpaper(old["wallpaper"]))
    opacity = args.wallpaper_opacity if args.wallpaper_opacity is not None else old["opacity"]
    terminal = "rio" if wallpaper else "alacritty"

    matrix = check_dependencies(terminal)
    check_pam()
    if terminal == "rio":
        check_vulkan()

    installed = installed_fonts()
    if args.font is not None:
        font = args.font
    elif quick:
        font = old["font"]
    else:
        font = ask_font(old["font"], installed)
    font = resolve_font(font, installed)

    if args.font_size is not None:
        font_size = valid_font_size(args.font_size)
    elif quick:
        font_size = old["font_size"]
    else:
        font_size = ask_font_size(old["font_size"])

    rain_label = args.rain or choose_color("Rain color?", old["rain"])
    bg_label = args.background or choose_color("Background color?", old["background"])
    rain = resolve_color(rain_label, "rain")
    background = resolve_color(bg_label, "background")[0]  # normal shade only
    if rain[0].lower() == background.lower():
        sys.exit(f"Rain and background are the same color ({background}): the rain would be invisible.")

    TARGET.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copy2(REPO_SCRIPTS / name, TARGET / name)
    fingerprint = fingerprint_enabled()
    adapt_swaylock_conf(TARGET / "swaylock.conf", fingerprint)
    ALACRITTY_CONFIG.write_text(alacritty_config(rain, background, rain_label, bg_label, font, font_size))
    if wallpaper:
        RIO_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        RIO_CONFIG.write_text(rio_config(rain, background, rain_label, bg_label,
                                         wallpaper, opacity, font, font_size))
    else:
        RIO_CONFIG.unlink(missing_ok=True)  # lock.sh falls back to Alacritty
    (TARGET / "matrix.sh").write_text(matrix_script(matrix))
    for name in ("lock.sh", "matrix.sh"):
        make_executable(TARGET / name)

    print(f"\nDone: {rain_label} rain on {bg_label} background, {font} {font_size}.")
    if wallpaper:
        print(f"Wallpaper: {wallpaper} (opacity {opacity}), drawn by Rio.")
    if fingerprint:
        print(
            "Fingerprint detected in /etc/pam.d/swaylock-plugin.\n"
            "To unlock with it: press Enter on the empty field, then touch the reader."
        )
    if quick:
        return

    lock = TARGET / "lock.sh"
    print(
        f"Installed to {TARGET}\n"
        "\nAdd to ~/.config/hypr/hyprland.lua (Hyprland 0.55+ Lua config):\n"
        f'  hl.bind("SUPER + L", hl.dsp.exec_cmd("{lock}"))\n'
        "\nStrongly recommended, same file, so a crashed lock can be recovered:\n"
        "  hl.config({ misc = { allow_session_lock_restore = true } })\n"
        "\nChange settings later without the questions (anything left out is kept):\n"
        "  python3 install.py --rain dracula-green --background true-black"
    )


if __name__ == "__main__":
    main()
