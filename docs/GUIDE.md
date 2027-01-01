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

- **Plug-in dialog:** With `dextro-watch.service` running, plugging in the phone always opens a small dialog with **DeX desktop on this screen**, **Mirror phone screen**, and **Charge & transfer only**. There is no remember-choice or skip option — the dialog always asks (any older `[dialog]` keys left in `dextro.local.toml` are ignored). Choosing **DeX desktop on this screen** opens a resolution picker (presets such as `1440x900 @ 240` and `1920x1080 @ 240`) and saves any changed `[display]` setting to `dextro.local.toml`.
- **Manual run:** Run `dextro` (or `bin/dextro`) with optional overrides: `--mode {dex,mirror}`, `--transport {usb,wifi}`, `--quality {fast,balanced,sharp}`, `--resolution WxH[@DPI]` (overrides DeX display resolution for this run without saving, e.g. `1920x1080@240` or `1920x1080`), `--print-cmd` (prints the shell-quoted `scrcpy` command line and exits without launching), or `--status`. If DeX fails to start within 15 seconds, Dextro falls back to mirror automatically.
- **Single-instance guard:** Each running session holds a lockfile at `$XDG_RUNTIME_DIR/dextro-<mode>.lock` (fallback `/tmp/dextro-<mode>.lock`). Starting a second session of the same mode prints `dextro: a <mode> session is already running` and exits `4` without disturbing the active `scrcpy` window.

Settings live in `dextro.toml` (overlaid by `dextro.local.toml`) in:

- `~/.config/dextro/` (or `$XDG_CONFIG_HOME/dextro/`) for `~/.local/bin` installs and AppImage runs (when `APPIMAGE` is set, Dextro looks for `dextro.toml` there first and falls back to the bundled copy, while keeping `dextro.local.toml` in the XDG config dir);
- the repo root when running `bin/dextro` directly from a checkout.

| Setting | Values | Default | What it controls |
|---|---|---|---|
| `mode` | `dex`, `mirror` | `dex` | Virtual DeX display (`1440x900/240`) or plain phone screen mirror |
| `transport` | `usb`, `wifi` | `usb` | USB-C cable (lowest latency) or ADB over Wi-Fi |
| `quality` | `fast`, `balanced`, `sharp` | `balanced` | H.265 stream: 16M/30fps, 40M/60fps, or 80M/60fps |
| `audio` | `false`, `true` | `false` | `false` passes `--no-audio` so sound stays on the phone |

The `[display]` table (`width = 1440`, `height = 900`, `dpi = 240`) sets the default DeX virtual display geometry and can be overridden for one run with `--resolution WxH[@DPI]`.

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

## Troubleshooting (no device found)

If `dextro --status` prints `dextro: none ...` (along with a `hint:` line pointing at the likely cause) or `dextro` says no device was found, check these five things in order:

| # | Symptom / check | Fix |
|---|---|---|
| 1 | `adb devices -l` shows `unauthorized` | Unlock the phone and accept the **Allow USB debugging** RSA prompt. |
| 2 | `lsusb \| grep 04e8` is empty; phone only charges | Swap to a data cable, turn off **Auto Blocker** on the phone, and reboot the phone. |
| 3 | `lsusb` empty on a Thunderbolt 3 USB-C port | Set BIOS Thunderbolt Security to **No Security**, apply the `pci=realloc pcie_port_pm=off` kargs, and reboot. |
| 4 | `adb devices` works, but `scrcpy` cannot find the USB serial | Run `flatpak override --user --device=all com.genymobile.scrcpy`. |
| 5 | Wi-Fi mode fails to connect | Confirm Wireless debugging is on, re-check the port, or re-run `adb pair <ip>:<pair-port>`. |

## Uninstall

```bash
./packaging/tar/uninstall.sh          # pass --prefix DIR if you installed elsewhere
```

This stops and removes `dextro-watch.service` and deletes `dextro` and `dextro-watch`, leaving `dextro.local.toml` in place.
