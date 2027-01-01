# Dextro user guide

I wrote Dextro so I can plug my Galaxy phone into my Linux laptop over USB-C and get Samsung DeX (or a plain screen mirror) on my monitor without remembering a dozen `scrcpy` flags. It wraps `scrcpy`, keeps configuration to three main choices, and opens a small plug-in dialog when the phone connects.

## Requirements

- Linux desktop on Wayland (tested on Fedora Silverblue / Bluefin with GNOME).
- `adb` (Android platform-tools).
- `scrcpy` 5.x from Flatpak (`com.genymobile.scrcpy`), e.g. `flatpak install com.genymobile.scrcpy`.
- `zenity` for the plug-in dialog, plus Python 3.11+ (already present on Fedora).

## Install from the tarball

```bash
tar -xzf dextro-<version>.tar.gz
cd dextro-<version>
./packaging/tar/install.sh            # installs into ~/.local/bin (use --prefix DIR to change)
```

`install.sh` copies `dextro` and `dextro-watch`, imports `WAYLAND_DISPLAY` and `PATH` into `systemd --user`, enables `dextro-watch.service`, and grants Flatpak `scrcpy` USB access (`flatpak override --user --device=all com.genymobile.scrcpy`). Make sure `~/.local/bin` is on your `PATH`.

## One-time phone setup

1. Open **Settings → About phone → Software information** and tap **Build number** seven times to unlock **Developer options**.
2. Open **Settings → Developer options** and enable **USB debugging**.
3. If the phone only charges and the **USB connection** menu is greyed out, turn off **Settings → Security and privacy → Auto Blocker** and reboot the phone once.
4. Plug the phone in over a data-capable USB-C cable, unlock it, tick **Always allow from this computer**, and tap **Allow**.

## BIOS note for Thunderbolt laptops

On ThinkPad-class laptops with Thunderbolt 3 ports, USB-C may charge without enumerating the phone. Set BIOS **Thunderbolt Security Level** to **No Security**. On Silverblue/Bluefin with Alpine Ridge controllers, also add kernel arguments and reboot (details in [docs/usb-bringup.md](usb-bringup.md)):

```bash
rpm-ostree kargs --append-if-missing=pci=realloc --append-if-missing=pcie_port_pm=off
```

## Using Dextro

Check the link first with `dextro --status` (or `bin/dextro --status` from a repo checkout):

```text
dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=balanced mode=dex res=1440x900@240
```

- **Plug-in dialog:** With `dextro-watch.service` running, plugging in the phone opens a `340×300` dialog with **DeX desktop on this screen**, **Mirror phone screen**, and **Charge & transfer only**. There is no remember-choice or skip option — the dialog always asks (any older `[dialog]` keys left in `dextro.local.toml` are ignored). Choosing **DeX desktop on this screen** opens a `460×320` resolution picker (showing each preset's aspect ratio and where black bars fall on my screen; set `DEXTRO_SCREEN_ASPECT` to override panel detection) followed by a frame-rate picker, and saves any changed settings to `dextro.local.toml` (written atomically with `0600` permissions): resolution goes into `[display]` (`width`, `height`, `dpi`), while `max_fps` is saved per transport (`[display].max_fps` for USB, `[wifi].max_fps` for Wi-Fi) so a Wi-Fi `30 fps` pick never changes USB's saved frame rate. Over USB, all five resolution presets (`1440x900 @ 240`, `1920x1080 @ 240`, `1600x900 @ 240`, `1280x800 @ 240`, `2400x1080 @ 280`) and both `30 fps` and `60 fps` are offered; over Wi-Fi, only the Wi-Fi-safe presets (`1440x900 @ 240`, `1280x800 @ 240`, `1600x900 @ 240`, defaulting to `1280x800 @ 240` when none is saved) and `[wifi].max_fps` (default `30 fps`, capped at `30`) are offered. Zenity dialogs can be resized by dragging, but because every open spawns a fresh Zenity process with these fixed sizes, a resized dialog returns to its default size next time (no window geometry state is saved).
- **Manual run:** Run `dextro` (or `bin/dextro`) with optional overrides: `--mode {dex,mirror}`, `--transport {usb,wifi}`, `--quality {fast,balanced,sharp}`, `--resolution WxH[@DPI]` (overrides DeX display resolution for this run without saving, e.g. `1920x1080@240` or `1920x1080`), `--fullscreen` (start `scrcpy` fullscreen with `-f` for this run without saving), `--windowed` (start windowed for this run, overriding a saved `[display].fullscreen = true`), `--no-adaptive` (Wi-Fi only: keep the ceiling tier statically instead of stepping bitrate/fps), `--print-cmd` (prints the shell-quoted `scrcpy` command line and exits without launching), or `--status`. If DeX fails to start within 15 seconds, Dextro falls back to mirror automatically (keeping `-f` if fullscreen is enabled). To exit fullscreen, press `F11` (or `Super+F`, `scrcpy`'s own shortcut — I do not inject keys).
- **Single-instance guard and active session file:** Each running session holds a lockfile at `$XDG_RUNTIME_DIR/dextro-<mode>.lock` (fallback `/tmp/dextro-<mode>.lock`) and writes `$XDG_RUNTIME_DIR/dextro-session.json` (fallback `/tmp/dextro-session.json`) with the phone's Android serial, transport, mode, display ID, PID, and start time, removing it on clean exit (a stale file whose PID is gone is ignored). Starting a second session of the same mode prints `dextro: a <mode> session is already running` and exits `4` without disturbing the active `scrcpy` window. If a session is already active for the same phone on the other transport (for example, DeX is running over Wi-Fi and I plug in the USB cable to charge or tether), `dextro-watch` logs `<serial>: session active over <transport> — no prompt` and does not open the dialog; once the session ends, the next arrival prompts again.

Settings live in `dextro.toml` (overlaid by `dextro.local.toml`) — see [docs/CONFIG.md](CONFIG.md) for the full key reference, precedence, and CLI overrides. Locations:

- `~/.config/dextro/` (or `$XDG_CONFIG_HOME/dextro/`) for `~/.local/bin` installs and AppImage runs (when `APPIMAGE` is set, Dextro looks for `dextro.toml` there first and falls back to the bundled copy, while keeping `dextro.local.toml` in the XDG config dir);
- the repo root when running `bin/dextro` directly from a checkout.

| Setting | Values | Default | What it controls |
|---|---|---|---|
| `mode` | `dex`, `mirror` | `dex` | Virtual DeX display (`1440x900/240`) or plain phone screen mirror |
| `transport` | `usb`, `wifi` | `usb` | USB-C cable (lowest latency) or ADB over Wi-Fi |
| `quality` | `fast`, `balanced`, `sharp` | `balanced` | H.265 stream over USB: 16M/30fps, 40M/60fps, or 80M/60fps (Wi-Fi caps at the `[wifi]` ceiling) |
| `audio` | `false`, `true` | `false` | `false` passes `--no-audio` so sound stays on the phone |

The `[display]` table (`width = 1440`, `height = 900`, `dpi = 240`, `max_fps = 60`, `fullscreen = false`) sets the default DeX virtual display geometry, USB DeX frame-rate cap (`30` or `60`; Wi-Fi ignores `[display].max_fps` and uses `[wifi].max_fps`, clamped to the tier ladder), and whether `scrcpy` starts fullscreen (`-f`, applied to both DeX and mirror). The geometry can be overridden for one run with `--resolution WxH[@DPI]`, and fullscreen can be overridden for one run with `--fullscreen` or `--windowed` (exit fullscreen with `F11`, or `Super+F`, `scrcpy`'s own shortcut — I do not inject keys).

The `[wifi]` table applies only when `transport = "wifi"` (USB ignores it):

| Key | Default | What it controls |
|---|---|---|
| `adb_port` | `5556` | Default ADB TCP port when `host` omits one |
| `adaptive` | `true` | Automatically step down/up the Wi-Fi bitrate/fps ladder (`--no-adaptive` disables for one run) |
| `max_fps` | `30` | Ceiling frame rate over Wi-Fi (clamped to the tier ladder; saved by the Wi-Fi dialog) |
| `bitrate` | `"16M"` | Ceiling bitrate over Wi-Fi (values below `2.5M`/`15` clamp to the lowest tier with a warning) |

### Optional GNOME Shell fullscreen pill

Alongside `scrcpy`'s built-in `F11` / `Super+F` shortcut, I ship a small GNOME Shell 51 extension under `extensions/dextro-fullscreen@local/`. When a `scrcpy` window is focused and windowed, it shows a small top-center `Fullscreen` pill (auto-hides after a few seconds and re-appears when the pointer moves to the top-center); when `scrcpy` is fullscreen, moving the pointer into a `300×60` px top-center hit area reveals an `Exit fullscreen` pill above the window without stealing keyboard focus and hides it ~1.5 seconds after the pointer leaves.

```bash
./extensions/install-extension.sh
```

On GNOME 45+ (Wayland), a newly installed extension is only discovered by GNOME Shell after one re-login; after logging back in, run `gnome-extensions enable dextro-fullscreen@local` if the installer printed that reminder. `F11` and `Super+F` keep working untouched.

## What Dextro does on the phone

- In DeX mode, keeps the phone awake over USB (`--stay-awake`) and raises the screen-off timeout to 10 minutes (`--screen-off-timeout=600`) so the virtual display does not sleep after 30 seconds; over battery Wi-Fi, Dextro notes on stderr that `--stay-awake` is USB-only and relies on `--screen-off-timeout=600`. `scrcpy-server` restores the phone's own timeout settings on exit, even if I pull the USB cable. None of these flags are passed in mirror mode.
- In DeX mode, hides the Android on-screen keyboard (`--display-ime-policy=hide`) so it does not cover windows while I type on my Linux keyboard, and enables Android 17 desktop windowing (`--vd-desktop-mode`) on SDK 37+ phones.
- Checks whether the phone is asleep or locked before launching DeX (in the same `adb shell` probe that reads the SDK level). If it is locked, Dextro prints a reminder to stderr (`dextro: the phone is locked; Android does not start display apps while locked — unlock it to see DeX`) and still starts the window so DeX appears as soon as I unlock the phone.
- Samsung's phone-as-touchpad mode cannot be started over non-root ADB (SystemUI does not export `TouchpadActivity`), so I leave the phone screen usable for normal phone apps and drive DeX with my Linux mouse and keyboard.

## Wi-Fi fallback

Keep the phone and laptop on the same Wi-Fi, enable **Developer options → Wireless debugging**, tap **Pair device with pairing code**, and pair once:

```bash
adb pair <phone-ip>:<pair-port>
dextro --transport wifi
```

Dextro discovers the paired phone over mDNS (`_adb-tls-connect._tcp`) and saves its address in `dextro.local.toml`. If mDNS is blocked, run `adb connect <phone-ip>:<connect-port>` (or `adb tcpip 5556` while plugged in over USB) and set `[wifi] host = "<phone-ip>"` in `dextro.local.toml`.

### Wi-Fi adaptive bitrate ladder

Over USB, `quality` uses the full profile (`fast` 16M/30, `balanced` 40M/60, `sharp` 80M/60). Over Wi-Fi, Dextro caps every `quality` at `[wifi]`'s ceiling (`16M/30` by default) so `balanced` or `sharp` never saturates the link, and steps automatically through a four-tier H.265 ladder without adding a frame buffer:

| Tier | Bitrate | Max FPS |
|---|---|---|
| 0 (ceiling) | `16M` | `30` |
| 1 | `8M` | `30` |
| 2 | `4M` | `24` |
| 3 | `2.5M` | `15` |

When `[wifi].adaptive = true`, Dextro passes `--print-fps` to `scrcpy`, treats an all-zero 5-second window as an idle desktop (no change), degrades one tier if at least 3 non-zero samples average below 24 fps (or below `max-fps - 2` on sub-30 fps tiers) or if the window had motion (`>= max-fps - 2`) alongside at least two `0 fps` readings, and steps back up after 20 continuous seconds at `max-fps - 2`, changing at most once every 15 seconds and never above the ceiling. Values in `[wifi]` below the lowest tier (`2.5M` / `15`) clamp to tier 3 with a one-line stderr warning. Each tier change cleanly stops and relaunches `scrcpy` while keeping the session lock held, logging e.g. `dextro: adapt: tier 0 -> 1 (avg 14.2 fps)`. `dextro --status --transport wifi` appends `adapt=wifi:16M/30(ceil)` (or `adapt=wifi:16M/30(static)` with `--no-adaptive` / `adaptive = false`). Live Wi-Fi adaptive throughput measurements are planned next (see ADR-018 in [docs/decisions.md](decisions.md)).

## Troubleshooting (no device found)

If `dextro --status` prints `dextro: none ...` (along with a `hint:` line pointing at the likely cause) or `dextro` says no device was found, check these five things in order:

| # | Symptom / check | Fix |
|---|---|---|
| 1 | `adb devices -l` shows `unauthorized` | Unlock the phone and accept the **Allow USB debugging** RSA prompt. |
| 2 | `lsusb \| grep 04e8` is empty; phone only charges | Swap to a data cable, turn off **Auto Blocker** on the phone, and reboot the phone. |
| 3 | `lsusb` empty on a Thunderbolt 3 USB-C port | Set BIOS Thunderbolt Security to **No Security**, apply the `pci=realloc pcie_port_pm=off` kargs, and reboot. |
| 4 | `adb devices` works, but `scrcpy` cannot find the USB serial | Run `flatpak override --user --device=all com.genymobile.scrcpy`. |
| 5 | Wi-Fi mode fails to connect | Confirm Wireless debugging is on, re-check the port, or re-run `adb pair <ip>:<pair-port>`. |

## Hacking and customising

To change quality profiles, Wi-Fi adaptive tiers, dialog presets, or runtime file paths in code, see the symbol map in [docs/CUSTOMISE.md](CUSTOMISE.md).

## Uninstall

```bash
./packaging/tar/uninstall.sh          # pass --prefix DIR if you installed elsewhere
./extensions/uninstall-extension.sh   # optional: disable and remove the GNOME Shell fullscreen pill
```

This stops and removes `dextro-watch.service` and deletes `dextro` and `dextro-watch`, leaving `dextro.local.toml` in place.
