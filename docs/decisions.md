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

I updated `bin/dextro-watch` so the plug-in dialog defaults to `DeX desktop on this screen` (instead of charge-only), names the transport (`USB` or `Wi-Fi`) in the prompt text, uses explicit `Start` / `Dismiss` buttons, and offers a fourth radio row that writes `[dialog] skip = true` and `last = "dex"|"mirror"|"charge"` into `dextro.local.toml`. When `skip = true`, the watcher skips `zenity`, logs one line, and runs the saved choice directly. `bin/dextro` accepts the `[dialog]` section in config validation and adds `--status` for a one-line link report including USB speed from `/sys/bus/usb/devices/<bus>-<port>/speed`.

I later replaced the original `[ ] always do the last choice` label with `Always run last choice (<last>) and skip this dialog` (naming `dex`, `mirror`, or `charge` from the currently saved `dialog.last`). The `[ ]` prefix looked like a modifier checkbox inside a mutually exclusive radiolist. I considered removing the fourth row and adding a follow-up `zenity --question` ("Remember this choice for next time?"), but DeX mode already opens a second modal for display resolution, so a confirmation prompt would turn every non-skipped DeX plug-in into three sequential modals. Naming the saved action directly in the single radiolist keeps the flow light and makes the radio semantics obvious.

For distribution, a `tar.gz` archive built from `git archive` with `packaging/tar/install.sh` and `uninstall.sh` is the primary install path: it installs into `~/.local/bin` (or `--prefix`), imports `WAYLAND_DISPLAY` and `PATH` into `systemd --user`, enables `dextro-watch.service`, and applies the per-user Flatpak USB override. I keep an AppImage recipe only as a skeleton (no `appimagetool` on this machine) and do not ship a Flatpak bundle because nesting `com.genymobile.scrcpy` inside another Flatpak sandbox is not possible without a host escape.

## ADR-013 — Phone behaviour comes from scrcpy-server flags, not from adb settings writes

To keep a DeX session usable on my Galaxy S25 Ultra, I pass `--stay-awake`, `--screen-off-timeout=600`, `--display-ime-policy=hide`, and (when `ro.build.version.sdk >= 37`) `--vd-desktop-mode` to `scrcpy` in DeX mode only. None of these flags are passed in mirror mode, and I never pass `--no-vd-system-decorations` because it prevents `SecondaryLauncher` and `DexTaskbarWindow` from attaching to the virtual display. I do not pass `-S` (`--turn-screen-off`) by default, so the phone screen stays usable for normal apps, and I do not add a config knob for it or for `--display-ime-policy`.

I chose `scrcpy-server` flags over host-side `adb shell settings put` writes because `scrcpy-server` runs on the phone and restores `stay_on_while_plugged_in` and `screen_off_timeout` when the control socket closes — even if I yank the USB cable or kill the host process. Host-side `adb settings put` leaks the modified timeout onto the phone whenever the link drops before cleanup can run. I hardcode `--display-ime-policy=hide` (rather than `local` or `fallback`) because I type on my Linux keyboard and do not want the Android soft keyboard covering the DeX desktop or popping up on Display 0. Because `--stay-awake` only covers plugged-in USB (not battery Wi-Fi), `--screen-off-timeout=600` covers both transports and `dextro` logs a stderr note whenever DeX runs over Wi-Fi.

I would revisit this only if an older `scrcpy` release I need to support drops one of these flags, or if I later decide an explicit "turn phone screen off" or IME-policy option is worth expanding the settings surface.

## ADR-014 — No phone-as-touchpad mode over ADB on One UI 9

I do not attempt to launch Samsung's phone-as-touchpad UI from Dextro. On One UI 9, `com.android.systemui/com.android.systemui.dextouchpad.activity.TouchpadActivity` is `exported=false` (`uid=10051`) and `DexTouchpadController` reports `isConnectedDexMode=false` for `scrcpy` virtual displays, so non-root ADB cannot start it (`SecurityException: Permission Denial`) and SystemUI never posts the touchpad notification.

On Linux, the `scrcpy`-forwarded mouse and keyboard are the input path for DeX, while the phone's own screen (Display 0) stays independent and usable as a normal phone. I would revisit this only if a future One UI release exposes an exported intent for the touchpad or I actually need to drive DeX without a host mouse and keyboard.

## ADR-015 — Single-instance lock, locked-phone warning, and AppImage config lookup

Three small operational fixes fell out of the hardware regression pass (`docs/regression-pass.md`) and the AppImage packaging review:

- **Single-instance lock (`exit 4`):** Launching a second `bin/dextro` while one is running used to create a duplicate virtual display, and stopping the second ran `flatpak kill com.genymobile.scrcpy`, tearing down the first session and triggering a spurious mirror fallback. `bin/dextro` now takes a non-blocking `fcntl.flock(LOCK_EX | LOCK_NB)` on `$XDG_RUNTIME_DIR/dextro-<mode>.lock` (fallback `/tmp/dextro-<mode>.lock`) before touching `flatpak` or `scrcpy`. If the lock is held, it prints `dextro: a <mode> session is already running` to stderr and exits `4`; the kernel and context manager release the lock on exit. `--status` and `--print-cmd` stay lock-free. I keep a per-mode lockfile rather than a single global lock for now, though running `dex` and `mirror` simultaneously still shares `flatpak kill com.genymobile.scrcpy` on teardown — I would collapse this to a single lockfile if cross-mode concurrent runs ever happen in practice.
- **Locked-phone warning:** When the phone is asleep or on the lockscreen, Android still lets `scrcpy` create the virtual display in `state OFF` without failing, leaving a blank window until unlock. In DeX mode, I reuse the single `adb shell` call that already reads `ro.build.version.sdk` to also check `dumpsys power | grep mWakefulness` (`Dozing`/`Asleep`) and `dumpsys window | grep mDreamingLockscreen` (`mDreamingLockscreen=true`). If locked, `dextro` prints one stderr warning (`dextro: the phone is locked; Android does not start display apps while locked — unlock it to see DeX`) and still launches so unlocking brings DeX straight up.
- **AppImage config lookup:** Inside an AppImage, `__file__` lives under the read-only/ephemeral AppDir where the bundled `dextro.toml` sits. When `APPIMAGE` is set in the environment, I resolve `CONFIG_DIR` to `$XDG_CONFIG_HOME/dextro` (default `~/.config/dextro`), read `dextro.toml` from there with the bundled copy as fallback, and read/write `dextro.local.toml` under `CONFIG_DIR`. Outside an AppImage, repo checkouts continue to read from the repo root.

I would revisit these if I later collapse the lock to one file across both modes, add a lock-state hint to `--status`, or introduce a `--config` CLI flag.

## ADR-017 — The plug-in dialog is never skipped

I removed the "Always run last choice and skip this dialog" row and the `[dialog].skip` bypass from `bin/dextro-watch` (superseding that part of ADR-012) and shrank the mode and resolution dialogs (`320×200` and `360×300`). Every device arrival now opens the dialog directly, never writes `[dialog]` on a normal choice, and ignores any leftover `[dialog].skip = true` in `dextro.local.toml` while keeping config parsing tolerant. I would revisit this only if I later remember the last choice solely for pre-selection without skipping the prompt.
