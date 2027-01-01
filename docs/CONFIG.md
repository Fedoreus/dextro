# Dextro configuration reference

Dextro reads two TOML files (`dextro.toml` and `dextro.local.toml`) and merges CLI flags on top. Unknown keys in either file exit with status `2` instead of being silently ignored.

## Where config lives

`bin/dextro` (`resolve_config_paths`) and `bin/dextro-watch` resolve the config directory in this order:

| Launch mode | Config directory | Base file (`dextro.toml`) | Local file (`dextro.local.toml`) |
|---|---|---|---|
| AppImage (`APPIMAGE` set) | `$XDG_CONFIG_HOME/dextro` (default `~/.config/dextro`) | `<config_dir>/dextro.toml` if present, else bundled `<AppDir>/dextro.toml` | `<config_dir>/dextro.local.toml` |
| Repo checkout (`dextro.toml` or `dextro.local.toml` next to `bin/`) | Repo root | `<repo_root>/dextro.toml` | `<repo_root>/dextro.local.toml` |
| Installed under `~/.local` (`install.sh` default) | `$XDG_CONFIG_HOME/dextro` (default `~/.config/dextro`) | `<config_dir>/dextro.toml` (copied by `install.sh` if absent) | `<config_dir>/dextro.local.toml` |

`dextro.local.toml` is machine-written and gitignored. `bin/dextro` writes `[wifi].host` and `[wifi].adb_port` after a Wi-Fi `ip:port` connect, and `bin/dextro-watch` writes `[display]` geometry plus the transport's `max_fps` (`[display].max_fps` for USB, `[wifi].max_fps` for Wi-Fi) when changed in the dialog. Both write atomically with `0600` permissions and refuse to overwrite an unparseable file.

## Precedence

1. Built-in defaults (`DEFAULT_CONFIG` in `bin/dextro`)
2. `dextro.toml`
3. `dextro.local.toml`
4. CLI flags

## Keys

### Top-level

| Key | Type / values | Default | Effect |
|---|---|---|---|
| `mode` | `"dex"` \| `"mirror"` | `"dex"` | Launch DeX on a virtual display (`--new-display`, `--stay-awake`, `--screen-off-timeout=600`, `--display-ime-policy=hide`, plus `--vd-desktop-mode` on SDK 37+) with automatic mirror fallback if DeX fails within 15 s; or plain screen mirror. |
| `transport` | `"usb"` \| `"wifi"` | `"usb"` | Select USB-C or Wi-Fi ADB. Without `--transport`, `--status` checks this transport first and falls back to the other if only it is attached. |
| `quality` | `"fast"` \| `"balanced"` \| `"sharp"` | `"balanced"` in `dextro.toml` (`"sharp"` if file absent) | USB H.265 stream profile: `fast` = `16M`/30 fps, `balanced` = `40M`/60 fps, `sharp` = `80M`/60 fps. Over Wi-Fi every quality caps at tier 0 (`16M`/30 fps) and respects `[wifi]` ceilings. |
| `audio` | `bool` | `false` | When `false`, passes `--no-audio` so sound stays on the phone. |

### `[display]`

Geometry (`width`, `height`, `dpi`) and `max_fps` apply to `mode = "dex"` only; `fullscreen` applies to both `dex` and `mirror`.

| Key | Type | Default | Effect |
|---|---|---|---|
| `width` | positive int | `1440` | Virtual display width in pixels (`--new-display=WxH/DPI`). |
| `height` | positive int | `900` | Virtual display height in pixels. |
| `dpi` | positive int | `240` | Virtual display density. |
| `max_fps` | positive int | `60` | Caps `--max-fps` for USB DeX without raising a lower quality profile (e.g. `fast` stays at 30). Ignored in mirror mode and on Wi-Fi. Saved by the USB dialog. |
| `fullscreen` | `bool` | `false` | When `true`, passes `-f` (`--fullscreen`) to `scrcpy` for both `dex` and `mirror` (and keeps it on DeX-to-mirror fallback). |

### `[wifi]`

Used by `transport = "wifi"` only; ignored on USB.

| Key | Type | Default | Effect |
|---|---|---|---|
| `host` | non-empty string | *(unset)* | Phone IP or `host:port` tried first via `adb connect` before mDNS (`_adb-tls-connect._tcp`). Auto-saved into `dextro.local.toml` on a successful `ip:port` connect (mDNS service names are not saved). |
| `adb_port` | int `1..65535` | `5556` | Default TCP port appended when `host` omits `:port`; updated in `dextro.local.toml` when a `host:port` serial connects. |
| `adaptive` | `bool` | `true` | Enable Wi-Fi adaptive tier supervision (`--print-fps`, stepping down on drops and back up on recovery across `16M/30`, `8M/30`, `4M/24`, `2.5M/15`). |
| `max_fps` | positive int | `30` | Wi-Fi ceiling frame rate, clamped to the tier ladder. Values below the lowest tier (`2.5M`/`15`) clamp to `2.5M`/`15` with a stderr warning. Saved by the Wi-Fi dialog. |
| `bitrate` | bitrate string (`"16M"`, `"2.5M"`, `"800K"`, or bps) | `"16M"` | Wi-Fi ceiling bitrate, clamped to the tier ladder alongside `max_fps`. |

### `[dialog]` (legacy)

| Key | Type / values | Default | Effect |
|---|---|---|---|
| `skip` | `bool` | *(unset)* | Accepted for compatibility and displayed as `dialog=skip(<last>)` in `--status` when `true`, but ignored by `bin/dextro-watch` (the dialog always prompts). |
| `last` | `"dex"` \| `"mirror"` \| `"charge"` | *(unset)* | Accepted for compatibility (label inside `dialog=skip(<last>)` in `--status`, defaulting to `dex`), ignored by `bin/dextro-watch`. |

## CLI overrides

| Flag | Effect |
|---|---|
| `--mode {dex,mirror}` | Override `mode` for this run. |
| `--transport {usb,wifi}` | Override `transport` for this run (also disables cross-transport fallback in `--status`). |
| `--quality {fast,balanced,sharp}` | Override `quality` for this run. |
| `--resolution WxH[@DPI]` | Override `[display]` `width`, `height`, and optional `dpi` (keeps configured `dpi` if omitted) for this run without writing `dextro.local.toml`. |
| `--fullscreen` | Set `[display].fullscreen = true` for this run (passes `-f` to `scrcpy` in both `dex` and `mirror`) without writing `dextro.local.toml`. Mutually exclusive with `--windowed`. |
| `--windowed` | Set `[display].fullscreen = false` for this run, overriding a saved `[display].fullscreen = true` without writing `dextro.local.toml`. Mutually exclusive with `--fullscreen`. |
| `--no-adaptive` | Wi-Fi only: set `[wifi].adaptive = false` for this run, holding the ceiling tier statically and omitting `--print-fps`. |
| `--status` | Print a one-line status (plus an optional `hint:` line when unusable) and exit `0` without launching `scrcpy`. |
| `--print-cmd` | Print the shell-quoted `scrcpy` command line and exit `0` without launching or writing `dextro.local.toml`. |

### The `--status` `adapt=` field

When `--status` reports on Wi-Fi (a connected Wi-Fi phone or `--transport wifi`), it appends:

- `adapt=wifi:<bitrate>/<fps>(ceil)` when `[wifi].adaptive` is `true` — shows the effective ceiling tier after clamping `[wifi].bitrate` and `[wifi].max_fps` to the ladder.
- `adapt=wifi:<bitrate>/<fps>(static)` when `[wifi].adaptive` is `false` or `--no-adaptive` is passed.

USB status lines omit `adapt=`. When `[display].fullscreen` is enabled (via config or `--fullscreen`), `--status` appends a `fullscreen` token.

## Verify

```bash
dextro --status
dextro --status --transport wifi
dextro --print-cmd --fullscreen
dextro --print-cmd --transport wifi
dextro --print-cmd --transport wifi --no-adaptive
```
