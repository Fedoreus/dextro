# Usability review

I walked through the first-time setup and day-to-day flow of Dextro — `README.md`, `bin/dextro`, `bin/dextro-watch`, `dextro.toml`, `packaging/tar/install.sh`, and `docs/usb-bringup.md` — to catalogue every place a new user gets stuck. Items are ranked from most urgent (highest combined likelihood and pain) to least urgent.

## Summary ranking

| Rank | Friction point | Likelihood | Pain | Action |
|---|---|---|---|---|
| 1 | Phone USB-debugging RSA prompt (`unauthorized`) | Certain | High | Detect in `--status` and `resolve_device`, plus document |
| 2 | USB debugging required at all (Developer options) | Certain | Medium-High | Detect Samsung USB without ADB, plus document |
| 3 | Samsung Auto Blocker / "USB connection" greyed out | High | Very High | Document (not detectable from host) |
| 4 | Thunderbolt BIOS security & kernel args on ThinkPad-class hosts | Medium | Extreme | Detect via sysfs/cmdline hint, plus document |
| 5 | Flatpak `--device=all` sandbox grant | High (from git) / Low (tarball) | High | Detect in `--status` and USB launch, plus document |
| 6 | Wi-Fi fallback pairing and rotating Wireless debugging ports | Medium-High | Medium-High | Document step-by-step, add light detection |
| 7 | Plug-in dialog wording and `[ ] always do the last choice` | High | Low-Medium | Fix wording/UX, surface `dialog.skip` in `--status`, document |
| 8 | `systemd --user` session env & config path after tarball install | Low-Medium | Medium | Detect in `--status` / `install.sh`, plus document |

---

## 1. Phone's one-time USB-debugging RSA prompt (`unauthorized`)

**What the user sees:** The phone is plugged in and USB debugging is on, so `adb devices -l` actually sees the phone in the `unauthorized` state. However, both `bin/dextro` (`format_status` and `resolve_device`) and `bin/dextro-watch` filter strictly on `state == "device"`. As a result, `dextro --status` prints `dextro: none usb - ...`, `dextro` exits 2 with `no USB device found (adb devices)`, and the plug-in dialog never appears. If the phone screen is locked or sitting face-down, the user never sees the **Allow USB debugging?** RSA dialog waiting on the phone.

**What to do:** Unlock the phone, tick **Always allow from this computer**, and tap **Allow**.

**Detect or document:** **Detect (and document).** This is the easiest high-value win in the codebase because `adb devices -l` already returns `state == "unauthorized"`. `bin/dextro --status` should report `unauthorized` instead of `none`, and `resolve_device` should print an explicit hint telling the user to unlock the phone and accept the RSA prompt.

## 2. The fact that USB debugging is needed at all

**What the user sees:** Someone coming from Windows DeX-for-PC or a USB-C monitor expects DeX to start as soon as the cable goes in. Instead, nothing happens: the phone charges or mounts MTP, `dextro --status` reports `none`, and no plug-in dialog appears because `dextro-watch` listens to `adb track-devices` rather than USB udev events. Enabling **Developer options** (seven taps on Build number) and **USB debugging** feels invasive, and corporate-managed phones may block it outright.

**What to do:** Follow the one-time Developer options and USB debugging setup in `docs/GUIDE.md`. If Developer options cannot be enabled on the phone, ADB-based Dextro cannot run; that gap is why I am evaluating a separate Wireless DeX / Miracast path (ADR-011).

**Detect or document:** **Detect partially, and document upfront.** `docs/GUIDE.md` and `README.md` need to state the USB-debugging requirement clearly before the user installs anything. In `bin/dextro --status`, when `adb devices` has no USB device, checking `/sys/bus/usb/devices/*/idVendor` for `04e8` (Samsung) lets Dextro print a hint like `Samsung USB device present but not in adb — enable USB debugging or accept the phone prompt`.

## 3. Auto Blocker / "USB connection" greyed out on Samsung phones

**What the user sees:** On One UI, **Auto Blocker** (or a wedged USB gadget state) blocks USB data connections entirely. The phone draws power over USB-C, nothing appears in `lsusb` or `adb devices`, `dextro --status` prints `none`, and on the phone the **USB connection** settings row is greyed out or never appears. From the Linux side this is indistinguishable from a charge-only cable or a dead port.

**What to do:** On the phone, disable **Settings → Security and privacy → Auto Blocker**, unplug, reboot the phone, and reconnect with a data-capable USB-C cable. (A cable rated for 100 W can still be USB 2.0 480 Mbps — that is fine for Dextro's 80 Mbit/s stream — whereas a pure charge cable carries no data lines at all.)

**Detect or document:** **Document only.** Because the phone never enumerates on the USB bus while blocked, the host has no signal to detect. It belongs prominently in `docs/GUIDE.md`'s one-time phone setup, the troubleshooting table, and `install.sh`'s post-install notes.

## 4. Thunderbolt BIOS security and kernel args on ThinkPad-class hosts

**What the user sees:** On laptops with Thunderbolt 3 USB-C ports (such as my ThinkPad X1 Carbon 6th), a restrictive BIOS setting (`DisplayPort only` / `dponly`) or PCIe resource/power-management bugs stop USB enumeration completely. The phone charges, `lsusb` is empty, `dextro --status` prints `none`, and there is no obvious error anywhere unless the user digs into `dmesg` or `/sys/bus/thunderbolt/devices/domain0/security`.

**What to do:** In BIOS, set **Thunderbolt Security Level** to **No Security**. On Fedora Silverblue / Bluefin with Alpine Ridge controllers, append `pci=realloc pcie_port_pm=off` via `rpm-ostree kargs` and reboot (full notes in `docs/usb-bringup.md`).

**Detect or document:** **Detect a hint, and document the full fix.** BIOS settings and kernel arguments cannot be applied automatically, so `docs/GUIDE.md` and `docs/usb-bringup.md` must explain them. Still, when `dextro --status` finds no USB device, it can cheaply check `/sys/bus/thunderbolt/devices/domain*/security` (warning if `dponly`, `user`, or `secure`) and `/proc/cmdline` (noting missing `pci=realloc` / `pcie_port_pm=off` when a Thunderbolt domain is present) and point straight to `docs/usb-bringup.md`.

## 5. The Flatpak `--device=all` grant

**What the user sees:** Everything looks right on the host — `adb devices -l` lists the USB serial and `dextro --status` prints a healthy USB status line — yet running `dextro` fails inside Flatpak `scrcpy` with `Could not find ADB device <serial>`. Wi-Fi still works, which makes the failure even more confusing. Tarball users get the override automatically from `packaging/tar/install.sh`, but anyone running `bin/dextro` from a git checkout, reinstalling Flatpak overrides, or installing `com.genymobile.scrcpy` after running `install.sh` hits this wall.

**What to do:** Run `flatpak override --user --device=all com.genymobile.scrcpy` once.

**Detect or document:** **Detect (and document).** `bin/dextro` can read `flatpak override --user --show com.genymobile.scrcpy` (or check `~/.local/share/flatpak/overrides/com.genymobile.scrcpy`) before launching USB mode and in `--status`. If `devices=all` is absent, print the exact `flatpak override` command instead of letting `scrcpy` fail with a misleading "device not found" error.

## 6. Wi-Fi fallback pairing and rotating Wireless debugging ports

**What the user sees:** Setting `transport = "wifi"` or running `dextro --transport wifi` for the first time exits 2 with `dextro: no Wi-Fi device found (set wifi.host in dextro.local.toml or enable Wireless debugging on the phone)`. That message skips the mandatory first-time `adb pair` step and does not explain Android's two different ports (a temporary pairing port with a 6-digit code, versus the live connection port). In addition, `dextro.toml` sets `adb_port = 5556` (the `adb tcpip` port), which does not match Android's random Wireless debugging port, and if Wireless debugging is toggled off and back on while mDNS is blocked on the LAN, the saved port in `dextro.local.toml` silently goes stale.

**What to do:** Put both devices on the same Wi-Fi, open **Developer options → Wireless debugging → Pair device with pairing code**, run `adb pair <ip>:<pair-port>`, and then run `dextro --transport wifi` (letting mDNS find the live port) or `adb connect <ip>:<connect-port>`. Alternatively, run `adb tcpip 5556` once over USB to use the static port in `dextro.toml`.

**Detect or document:** **Document clearly, with light detection.** Pairing requires reading a 6-digit code off the phone screen, so it has to live in `docs/GUIDE.md`. On the code side, `resolve_device` can differentiate "saved `wifi.host:port` refused connection (port may have rotated — check Wireless debugging or re-enable mDNS)" from "no Wi-Fi host saved and no `_adb-tls-connect._tcp` mDNS service seen (run `adb pair` once)".

## 7. Plug-in dialog wording and `[ ] always do the last choice`

**What the user sees:** When the phone connects, `bin/dextro-watch` opens a `zenity --list --radiolist` dialog saying `Galaxy S25 Ultra connected (USB)` with four radio rows:
- `DeX desktop on this screen` (pre-selected)
- `Mirror phone screen`
- `Charge & transfer only`
- `[ ] always do the last choice`

Three small UX traps live here:
1. **Fake checkbox inside a radiolist:** Row 4 is styled with `[ ]`, which looks like a modifier checkbox you tick alongside `Mirror phone screen`. In reality it is a mutually exclusive radio option that immediately runs whatever `dialog.last` was previously saved (defaulting to `dex` on first run) and writes `[dialog] skip = true` into `dextro.local.toml`.
2. **No way back from `skip = true` in the UI:** Once `skip = true` is saved, the dialog never appears again until the user finds `dextro.local.toml` and edits `skip = false` manually.
3. **Hardcoded device name:** The text always says `Galaxy S25 Ultra connected`, even if another Galaxy phone is plugged in.

**What to do:** Pick one of the first three actions once before ever selecting row 4, and edit `[dialog] skip = false` in `dextro.local.toml` if you want the prompt back.

**Detect or document:** **Document now, improve in a small UX follow-up.** `docs/GUIDE.md` should spell out how row 4 works and how to undo `skip = true`. In code, I should read the connected phone's name from `adb`, replace the misleading `[ ]` prefix with plain wording that names the saved action (e.g. `Always run last choice (dex) and skip this dialog`), show `dialog=skip(dex)` in `dextro --status` when skipping is active, and consider a `dextro --reset-dialog` helper.

## 8. `systemd --user` environment and config path after tarball install

**What the user sees:** Two quiet setup papercuts affect tarball installs:
- `packaging/tar/install.sh` enables `dextro-watch.service` without running `systemctl --user import-environment WAYLAND_DISPLAY PATH`. If the user runs `install.sh` from a non-Wayland shell or uses a compositor socket other than `wayland-0`, `dextro-watch` falls back to `wayland-0` and `zenity` or `scrcpy` fails silently in the user journal.
- When installed to `~/.local/bin`, Dextro reads config from `~/.config/dextro/` without creating an initial `dextro.toml` there; when installed with a custom `--prefix` (e.g. `/opt/dextro`), `CONFIG_DIR` resolves to the prefix directory instead of `~/.config/dextro/`, which may not be user-writable when saving `dextro.local.toml`.

**What to do:** Ensure `~/.local/bin` is on `PATH`, run `systemctl --user import-environment WAYLAND_DISPLAY PATH` if the dialog does not appear on plug-in, check `journalctl --user -u dextro-watch.service`, and put overrides in `~/.config/dextro/dextro.toml` (for default `~/.local` installs).

**Detect or document:** **Detect and document.** Printing the active config directory (or flagging an unwritable config path) in `dextro --status` or `--print-cmd`, and importing `WAYLAND_DISPLAY` / `PATH` inside `install.sh` when running in a graphical session, would remove both traps.

---

## Shortlist of hints worth adding to `bin/dextro --status`

If I keep `--status` to its single machine-readable line on stdout and emit optional diagnostic hints on stderr (or under a `--doctor` flag), the highest-leverage checks are:
1. Distinguish `unauthorized` (and `offline`) ADB states from `none`.
2. Check `/sys/bus/usb/devices/*/idVendor` for `04e8` when no ADB USB device is present.
3. Check `flatpak override --user --show com.genymobile.scrcpy` for `devices=all` on USB transport.
4. Check `/sys/bus/thunderbolt/devices/domain*/security` and `/proc/cmdline` when USB is empty on a Thunderbolt host.
5. Distinguish a stale saved `[wifi].host` from an unpaired Wi-Fi setup.
