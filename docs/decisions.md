# Decisions

ADRs for Dextro. Newest at the bottom. Each entry: what I chose, why, and what would make me change my mind.

## ADR-001 — The phone is the DeX source, the Linux monitor is the display

I want the phone's DeX desktop on my Linux monitor, not the Linux desktop on the phone. Samsung has never shipped a DeX client for Linux and the DeX-for-PC protocol is private, so "native DeX" is not an option. What I get is the DeX desktop rendered on a virtual display on the phone and streamed over ADB by `scrcpy` — the same approach LinDEX and DexOnLinux use.

If the intent were reversed (Linux desktop shown on the phone's screen), the transport would change to a virtual monitor + RDP/Sunshine over USB tethering; the rest of the plan would stay.

## ADR-002 — USB-C first, ADB as the transport

ADB over the cable is the lowest-latency path available to me and needs no network. Everything else (flatpak, dialog) rides on top of it.

## ADR-003 — Reuse LinDEX (MIT) instead of writing a DeX launcher

LinDEX is small, MIT-licensed and already tested on an S25+, which is the exact family I own. I take its approach and, where useful, its code with the MIT header intact and a line in `NOTICE`. I do not rewrite a DeX launcher from scratch. If LinDEX turns out to break on One UI 8, I fall back to plain `scrcpy` mirror and keep `mode = "mirror"` as the default until fixed.

## ADR-004 — Wi-Fi is a fallback transport, not the default

`transport = "wifi"` uses `adb tcpip` + `adb connect` to the phone's IP on the same network. It costs latency, so it is opt-in per session. The last phone IP is kept in `dextro.local.toml` (gitignored). Wi-Fi Direct (Miraclecast, as in DexOnLinux) is not used: it needs a Wi-Fi Direct sink on the host and adds a second failure mode for a fallback path.

## ADR-005 — Three settings, derived flags

The user-facing config is exactly:

```toml
mode = "dex"          # "dex" | "mirror"
transport = "usb"     # "usb" | "wifi"
quality = "sharp"     # "fast" | "balanced" | "sharp"
audio = false
```

The wrapper owns every `scrcpy` flag:

| quality | codec | bitrate | fps | notes |
|---|---|---|---|---|
| fast | h265 | 16 M | 30 | tethered lap sessions, low heat |
| balanced | h265 | 40 M | 60 | everyday |
| sharp | h265 | 80 M | 60 | native resolution, desk use |

`audio = false` → `--no-audio` (the S25 speakers are better than my desk speakers). Default display for `mode = "dex"`: 1440×900 at 240 dpi, as a starting point until phase 6 measures better. No raw scrcpy flags in the config, by rule.

## ADR-006 — English, one developer voice

Every file in the repo, code and docs alike, is written in English in the first person singular of the project developer ("I", "my").

## ADR-007 — DeX is one scrcpy flag, not a second program

Reading LinDEX's `src/dex.rs` showed its whole DeX trick: `--new-display=<w>x<h>/<dpi>` on scrcpy. Samsung's DeX launcher starts on that virtual display by itself. Verified on my SM-S938B (Android 17, One UI 90000): with `--new-display=1440x900/240` display 30 comes up with `com.sec.android.app.launcher/com.honeyspace.dexservice.SecondaryLauncher` focused.

So Dextro needs no LinDEX binary, no Rust toolchain and no extra launcher invocation — only the three settings mapped to scrcpy flags. I keep the LinDEX credit for the approach in `NOTICE`.

One flag trap found: in scrcpy 5.2 the bitrate option is `--video-bit-rate` (not `--video-bitrate`).

## ADR-008 — Watch ADB (`adb track-devices`) instead of triggering the dialog from udev

I originally planned to trigger the plug-in dialog from a udev rule on Samsung USB vendor `04e8`. Watching `adb track-devices` in a user service (`bin/dextro-watch` + `systemd/dextro-watch.service`) is simpler and covers both USB and Wi-Fi connections without needing root udev hooks into my Wayland session.

I keep `udev/60-dextro.rules` only as an optional reference rule for granting user-session USB access (`TAG+="uaccess"`). If I ever want the dialog to appear before ADB authorization is granted, I can revisit udev notification later.

## ADR-009 — Config typos are errors; the watcher keys on the phone, not the ADB serial

Audit of `bin/dextro` and `bin/dextro-watch`, with stub `adb`/`flatpak`/`zenity` tests in `tests/`. Behaviour that changed:

- An unknown key in `dextro.toml` or `dextro.local.toml` (for example `qualiy = "fast"`) now exits 2 with the key and file name. Before, it was silently ignored and I got the default. Non-UTF-8 files also exit 2 instead of a traceback.
- A Wi-Fi device that only shows up under its mDNS name (`adb-…._adb-tls-connect._tcp`) is now found and used. That name is never written to `[wifi].host`, because I cannot reconnect to it with `adb connect`.
- `dextro-watch` identifies the phone by `ro.serialno`. A failed lookup is no longer cached, a second ADB serial of a phone that is already present no longer opens another dialog, and a finished `dextro` child is reaped instead of left as a zombie.

The DeX → mirror fallback needed no change: dex falls back when `New display:` never appears or scrcpy exits non-zero within 15 s, and a clean exit after the window closes is not a failure.

## ADR-010 — USB needs a Flatpak device grant on this host

Flatpak `scrcpy` could not see the USB serial (`Could not find ADB device R5GX4K1AB2CD`) while its own `adb` listed only the Wi-Fi serials: the sandbox had no USB device nodes. `flatpak override --user --device=all com.genymobile.scrcpy` fixes it and is stored per-user, so it survives reboots on Silverblue without layering a package. I keep `adb` on the host for the wrapper and let scrcpy use it through the shared network.

The phone link itself is USB 2.0 (480 Mbps) with both cables I own; fine for an 80 Mbit/s H.265 stream, and a USB-3 cable would show 5000 in `/sys/bus/usb/devices/<port>/speed`.

## ADR-011 — ADB needs USB debugging; a no-debug path is Wireless DeX

The current path goes through `adb`, so the phone has to have Developer options → USB debugging on, and the RSA prompt accepted once. Native DeX over a cable does not ask for that because it is DisplayPort-alt-mode / DeX-for-PC, neither of which Linux can be the sink for.

So the "no developer options" case needs a different transport. My first note claimed DexOnLinux showed the way; it does not — DexOnLinux still requires ADB and USB debugging, and uses Miraclecast only to make the phone create a DeX display that `scrcpy` then captures. The real no-debug path would be a Miracast/WFD **sink** on the laptop, so the phone casts to it.

`docs/feasibility-cast-sink.md` puts that at verdict (b): plain mirror to a Linux sink is plausible (the Intel 8265 does P2P-GO) but costs several hours, losing Wi-Fi during the cast, H.264-only decode and a weaker input path than scrcpy; wireless DeX to a Linux sink is unproven by any project I could find. ADB/USB therefore stays the default and the no-debug path stays an experiment, not a promise.

## ADR-012 — Dialog defaults to DeX, remembers `[dialog]` in `dextro.local.toml`, and tarball is the primary package

I updated `bin/dextro-watch` so the plug-in dialog defaults to `DeX desktop on this screen` (instead of charge-only), names the transport (`USB` or `Wi-Fi`) in the prompt text, uses explicit `Start` / `Dismiss` buttons, and adds an `[ ] always do the last choice` row that writes `[dialog] skip = true` and `last = "dex"|"mirror"|"charge"` into `dextro.local.toml`. When `skip = true`, the watcher skips `zenity`, logs one line, and runs the saved choice directly. `bin/dextro` accepts the `[dialog]` section in config validation and adds `--status` for a one-line link report including USB speed from `/sys/bus/usb/devices/<bus>-<port>/speed`.

For distribution, a `tar.gz` archive built from `git archive` with `packaging/tar/install.sh` and `uninstall.sh` is the primary install path: it installs into `~/.local/bin` (or `--prefix`), enables `dextro-watch.service`, and applies the per-user Flatpak USB override. I keep an AppImage recipe only as a skeleton (no `appimagetool` on this machine) and do not ship a Flatpak bundle because nesting `com.genymobile.scrcpy` inside another Flatpak sandbox is not possible without a host escape.

## ADR-013 — Phone behaviour comes from scrcpy-server flags, not from adb settings writes

To keep a DeX session usable on my Galaxy S25 Ultra, I pass `--stay-awake`, `--screen-off-timeout=600`, `--display-ime-policy=hide`, and (when `ro.build.version.sdk >= 37`) `--vd-desktop-mode` to `scrcpy` in DeX mode, and only `--stay-awake` in mirror mode. I do not pass `-S` (`--turn-screen-off`) by default, so the phone screen stays usable for normal apps, and I do not add a config knob for it.

I chose `scrcpy-server` flags over host-side `adb shell settings put` writes because `scrcpy-server` runs on the phone and restores `stay_on_while_plugged_in` and `screen_off_timeout` when the control socket closes — even if I yank the USB cable or kill the host process. Host-side `adb settings put` leaks the modified timeout onto the phone whenever the link drops before cleanup can run. I also do not try to launch Samsung's phone-as-touchpad mode (`TouchpadActivity` is not exported by SystemUI for non-root ADB).

I would revisit this only if an older `scrcpy` release I need to support drops one of these flags, or if I later decide an explicit "turn phone screen off" option is worth expanding the settings surface.
