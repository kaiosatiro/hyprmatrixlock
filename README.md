<h1 align="center"> matrix lockscreen theme for linux </h1>

<h3 align="center"> Live Matrix rain on your lock screen, for Hyprland (and other wlroots-style compositors). </h3>
<h3 align="center"> MIT license </h3>

The password ring sits over falling Matrix rain, in any color, on a solid
background or over your wallpaper. Everything runs from a terminal, so the same
setup can show any other terminal program on the lock screen.

## How it works

Modern Wayland lockers use the `ext-session-lock-v1` protocol: while the screen
is locked, the compositor shows **only** the locker. Nothing behind it (windows,
wallpaper) is visible, so the old version of this project (a transparent
swaylock over kitty windows) can't work anymore. Instead, the locker itself
runs the rain:

```
lock.sh → swaylock-plugin → windowtolayer → Alacritty or Rio → unimatrix
```

- **[swaylock-plugin](https://github.com/mstoeckl/swaylock-plugin)** locks the
  session and runs a "wallpaper" program as its background, one copy per
  monitor. When you unlock, it stops them itself.
- **[windowtolayer](https://gitlab.freedesktop.org/mstoeckl/windowtolayer)**
  turns a normal window into that wallpaper. Inside the lock only the wallpaper
  protocol exists, and terminals need the normal window protocol (xdg-shell).
- **The terminal:**
  - **[Alacritty](https://github.com/alacritty/alacritty)** on a solid background color (default)
  - **[Rio](https://github.com/raphamorim/rio)** when you set a wallpaper, because it can draw an image
- **[unimatrix](https://github.com/will8211/unimatrix)** (or
  **[cmatrix](https://github.com/abishekvashok/cmatrix)**) draws the rain.

The color trick: the rain always uses the terminal's "green" slot, and the
installer paints that slot with the color you choose. So the rain can be any
color, with no theme switching.

## Install (Hyprland 0.55+ / Lua config)

1. Install `swaylock-plugin`, `windowtolayer` (AUR), `alacritty`, and
   `unimatrix` or `cmatrix`. For a wallpaper, also `rio` and a Vulkan driver
   (see *Wallpaper*).
2. **PAM — do not skip.** swaylock-plugin needs a PAM file under its own name,
   or you can lock but never unlock:
   ```
   echo 'auth include login' | sudo tee /etc/pam.d/swaylock-plugin
   ```
3. **Safety net** in `~/.config/hypr/hyprland.lua`, then reload Hyprland:
   ```lua
   hl.config({ misc = { allow_session_lock_restore = true } })
   ```
4. Run `python3 install.py` and answer the questions (wallpaper, font, size,
   rain color, background color). Files go to `~/.config/hyprmatrixlock/`.
   The installer never edits your Hyprland config or anything in `/etc`.
5. Test (see *Test step by step*), and only then add the keybind:
   ```lua
   hl.bind("SUPER + L", hl.dsp.exec_cmd(os.getenv("HOME") .. "/.config/hyprmatrixlock/lock.sh"))
   ```

## Settings

Run `python3 install.py` again at any time: every question offers the current
value on Enter. To skip the questions, give `--rain` and `--background`;
anything else you leave out is kept from the last run.

| Option | Sets | Default |
|---|---|---|
| `--rain` | Rain color: a name from the list below, or any hex | `dracula-green` |
| `--background` | Background color, same list | `true-black` |
| `--wallpaper PATH` / `none` | Image behind the rain (uses Rio), or back to Alacritty | none |
| `--wallpaper-opacity` | How strong the image is, 0.0 to 1.0 | 0.4 |
| `--font` | Font family | JetBrainsMono Nerd Font |
| `--font-size` | Letter size | 15 |
| `--list` | Shows all colors and fonts, then exits | |

```
python3 install.py --rain dracula-green --background true-black
python3 install.py --rain "#00ff41" --background dracula-black --font-size 24
python3 install.py --rain dracula-cyan --background true-black --font "Iosevka"
python3 install.py --list
```

Changes show the next time you lock. zsh users: quote hex colors (`"#00ff41"`).
With `extendedglob` on, an unquoted `#` fails with `no matches found`.

### Colors

Rain and background pick from the same 25 names, or any hex code:

| Theme | Names |
|---|---|
| standard (kitty's defaults) | `standard-black`, `-red`, `-green`, `-yellow`, `-blue`, `-magenta`, `-cyan`, `-white` |
| Dracula | `dracula-black`, `-red`, `-green`, `-yellow`, `-purple`, `-pink`, `-cyan`, `-white` |
| Alacritty's defaults | `alacritty-black`, `-red`, `-green`, `-yellow`, `-blue`, `-magenta`, `-cyan`, `-white` |
| other | `true-black` (`#000000`) |

- **Rain** uses two shades of its color: a normal one and a bright one for the
  highlighted letters.
- **Background** uses the normal shade.
- The installer refuses a rain and background of the same color.
- To add your own names, edit `COLORS` at the top of `install.py`.

### Font

One size and one family, used by whichever terminal draws the rain. The same
size can look slightly different in Alacritty and Rio, so you may want to adjust
it after adding or removing a wallpaper.

| Font | Arch package |
|---|---|
| JetBrainsMono Nerd Font (default) | `ttf-jetbrains-mono-nerd` |
| Terminus (closest to the TTY look) | `terminus-font` |
| DejaVu Sans Mono | `ttf-dejavu` |
| Hack | `ttf-hack` |
| Fira Code | `ttf-fira-code` |
| Iosevka (narrow, more columns of rain) | `ttc-iosevka` |
| Noto Sans Mono CJK JP (has katakana) | `noto-fonts-cjk` |
| Unifont (pixel style, has katakana) | `ttf-unifont` |

- Any other installed font works too. The installer checks it with `fc-list`
  and, if it's missing, stops and names the package.
- TTY console fonts (like `latarcyrheb-sun32`) can't be used by terminals.
- The rain includes Japanese katakana. Fonts without katakana leave those
  characters to a fallback font; only Noto CJK and Unifont draw every character
  in one style.
- To add suggestions, edit `FONTS` at the top of `install.py`.

## Wallpaper (optional)

```
python3 install.py --rain dracula-green --background true-black --wallpaper ~/Pictures/wall.jpg
python3 install.py --rain dracula-green --background true-black --wallpaper-opacity 0.3
python3 install.py --rain dracula-green --background true-black --wallpaper none
```

A transparent terminal can't show your wallpaper: inside the lock there is
nothing behind it. So the terminal has to draw the image itself. Alacritty
can't; Rio can, so the installer switches to Rio when you set a wallpaper.
`--wallpaper none` switches back to Alacritty.

**Rio draws the image on top of the rain, not under it** (tested with Rio
0.5.32). The opacity is shared between the two:

| `--wallpaper-opacity` | What you see |
|---|---|
| 1.0 | The image only: it hides the rain completely |
| 0.4 (default) | The image clearly, and the rain at about 60% strength |
| 0.0 | No image: only the background color and the rain |

Values from about 0.3 to 0.5 work well. Because of this:

- Bright rain colors (greens, cyans) work best over a wallpaper.
- Dark rain colors and light background colors have little visible effect
  while a wallpaper is set. For black rain on a light background, use no
  wallpaper.

**Rio needs a Vulkan driver**, or it crashes at start with
`enumerate_physical_devices: ERROR_INITIALIZATION_FAILED`. `vulkan-icd-loader`
alone is not a driver. On Arch install `vulkan-intel` (Intel), `vulkan-radeon`
(AMD) or `nvidia-utils` (NVIDIA), and check with `vulkaninfo --summary` (from
`vulkan-tools`). The installer warns if it finds no driver.

The image is stretched to fill each monitor.

## Test step by step

1. Plain lock, no rain, to confirm unlocking works:
   `swaylock-plugin -c 000000`
2. Rain as a desktop wallpaper, no lock, to confirm windowtolayer and the
   terminal work (Ctrl+C to stop):
   - Alacritty: `windowtolayer -- alacritty --config-file ~/.config/hyprmatrixlock/alacritty.toml -e ~/.config/hyprmatrixlock/matrix.sh`
   - Rio: `RIO_CONFIG_HOME=~/.config/hyprmatrixlock/rio windowtolayer -- rio -e ~/.config/hyprmatrixlock/matrix.sh`

   The rain draws *under* your windows, and your wallpaper program (swaybg,
   awww, hyprpaper) may cover it. Look at an empty workspace, or check for a new
   background layer in `hyprctl layers`.
3. The real lock: `~/.config/hyprmatrixlock/lock.sh`

Every lock writes a log to `~/.cache/hyprmatrixlock.log`.

## If the lock dies ("lockscreen app died")

Switch to a TTY (`Ctrl+Alt+F3`), log in, and run:
```
hyprctl --instance 0 eval 'hl.config({ misc = { allow_session_lock_restore = true } })'
hyprctl --instance 0 dispatch 'hl.dsp.exec_cmd("swaylock-plugin -c 000000")'
```
Go back to your session (`Ctrl+Alt+F1`/`F2`) and unlock with your password.

## Files

| In `~/.config/hyprmatrixlock/` | Role |
|---|---|
| `lock.sh` | Starts the lock (the keybind runs this) |
| `matrix.sh` | Runs unimatrix or cmatrix |
| `swaylock.conf` | The password ring and its colors |
| `alacritty.toml` | Terminal config without a wallpaper |
| `rio/config.toml` | Terminal config with a wallpaper; while it exists, `lock.sh` uses Rio |

`install.py` rewrites all of them on every run. `matrix.sh` and the two terminal
configs are generated from your settings. `lock.sh` and `swaylock.conf` are
copied from `scripts/` in this repo, so edit them there, not in `~/.config`.

## Limitations

- swaylock-plugin is a fork of plain swaylock, not swaylock-effects: **no
  clock**, no fade-in. The ring and its colors are set in `scripts/swaylock.conf`; its
  colors take an alpha value as the last two hex digits (`00000077` = black at
  about 47%).
- `image=` in `swaylock.conf` has no effect while the rain runs; use
  `--wallpaper`.
- Rio draws its background image over the text (see *Wallpaper*).
- Terminals that don't work inside the lock: kitty (`Failed to find xdg-shell`)
  and WezTerm (falls back to X11). Ghostty supports images too, but in testing
  it never appeared under windowtolayer.

<h2>Video (previous version)</h2>

https://github.com/kaiosatiro/hyprmatrixlock/assets/87156189/ec4daa7a-5d3a-404b-a89b-e3b5f9dd7d28