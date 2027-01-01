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

## ADR-016 — The watcher always names the transport of the phone that triggered the dialog

`bin/dextro-watch` used to pass `--transport wifi` only for Wi-Fi serials and left USB launches to the config default. With `transport = "wifi"` saved in `dextro.local.toml`, a freshly plugged USB phone was therefore launched over Wi-Fi. `dispatch_action` now always passes `--transport usb` or `--transport wifi`, derived from the serial that opened the dialog, so a saved transport never overrides the phone I actually plugged in. The same pass hardened `dextro.local.toml` handling: an unparsable file is no longer rewritten (the save is skipped with a warning), and writes go through a temp file plus `os.replace`.

I would revisit this if I add a "prefer Wi-Fi even when plugged in" option.

## ADR-017 — The plug-in dialog is never skipped

I removed the "Always run last choice and skip this dialog" row and the `[dialog].skip` bypass from `bin/dextro-watch` (superseding that part of ADR-012) and shrank the mode and resolution dialogs (`320×200` and `360×300`). Every device arrival now opens the dialog directly, never writes `[dialog]` on a normal choice, and ignores any leftover `[dialog].skip = true` in `dextro.local.toml` while keeping config parsing tolerant. I would revisit this only if I later remember the last choice solely for pre-selection without skipping the prompt.

## ADR-018 — Wi-Fi adaptive tier ladder without a frame buffer

My motion measurements ([measurements-motion.md](measurements-motion.md)) showed that sending USB bitrates (`40M/60` or `80M/60`) over Wi-Fi collapses throughput under TCP backpressure (7.50 fps at 40 Mbit/s, 4.35 fps at 80 Mbit/s on 2.4 GHz), while USB 2.0 holds steady 60 fps across `balanced` and `sharp`. Instead of forcing myself to switch `quality` by hand every time I use Wi-Fi, I cap `transport = "wifi"` to a four-step H.265 tier ladder and adapt automatically inside `bin/dextro`:

| tier | bitrate | max-fps |
|---|---|---|
| 0 | `16M` | `30` |
| 1 | `8M` | `30` |
| 2 | `4M` | `24` |
| 3 | `2.5M` | `15` |

- **Ceiling and USB isolation:** New `[wifi]` keys (`adaptive = true`, `max_fps = 30`, `bitrate = "16M"`) set the Wi-Fi ceiling; `fast`, `balanced`, and `sharp` all map to tier 0 (`16M/30`) on Wi-Fi so `balanced` or `sharp` never sends 40 Mbit/s or 80 Mbit/s over the air. Lowering `[wifi].bitrate` or `[wifi].max_fps` lowers the ceiling tier; `--no-adaptive` (or `[wifi].adaptive = false`) keeps the ceiling tier statically. `transport = "usb"` is unchanged (`16M/30`, `40M/60`, `80M/60`) and ignores `[wifi].adaptive`. `dextro --status` prints `adapt=wifi:<bitrate>/<fps>(ceil|static)` for Wi-Fi links.
- **No frame buffer:** I deliberately do not expose or pass `scrcpy`'s `--video-buffer`: buffering frames adds interactive latency, whereas stepping the bitrate/fps ladder relieves congestion at the encoder.
- **Supervision loop and pure decision function:** When adaptive is active, `bin/dextro` adds `--print-fps` and runs `scrcpy` attached to a PTY (falling back to a pipe if PTY allocation fails) so `scrcpy` 5.2 line-buffers its per-second `INFO: <n> fps` lines instead of holding them in a stdio block buffer. The pure function `next_tier(tier, ceiling, samples, since_last_change)` owns every transition:
  - degrade one tier when the last 5 samples average below 24 fps (clamped to `tier_max_fps - 2` on sub-30 fps tiers so tier 2 at 24 fps does not falsely degrade while healthy) or contain at least 2 zeros;
  - recover one tier when samples stay at or above `tier_max_fps - 2` for 20 continuous seconds;
  - at most one tier change every 15 seconds, never above the ceiling tier and never below tier 3.
- **Clean relaunch:** Stepping tiers calls the existing `stop_scrcpy_child` cleanup path (so `scrcpy-server` restores phone timeout settings on exit) and relaunches `scrcpy` with the same mode, resolution, codec, audio, and DeX flags at the new bitrate/fps, logging `dextro: adapt: tier <a> -> <b> (avg <x.y> fps)` to stderr while keeping the session lock held.
- **Measurement plan (not executed here):** When I next test live on the Galaxy S25 Ultra over Wi-Fi, I will run the animated canvas workload from [measurements-motion.md](measurements-motion.md) with `dextro --transport wifi --mode dex` to confirm (1) live `INFO: <n> fps` delivery through the PTY, (2) tier step-down under congestion and step-up when congestion clears, and (3) whether an idle DeX desktop emitting `0 fps` causes unwanted tier drops in daily desk use.

I would revisit the zero-sample degrade rule if an idle desktop (which stops emitting frames at 0 fps in `scrcpy`) causes noticeable relaunch flicker when I start typing again, or switch to in-band encoder reconfiguration if a future `scrcpy` release supports live bitrate changes without restarting the window.

**Amendment:** An idle DeX screen emits `0 fps`, so `next_tier` now treats an all-zero 5-sample window as idle (no change); it degrades only when at least 3 non-zero samples average below the threshold (24 fps, or `tier_max_fps - 2` on sub-30 fps tiers) or when the window had motion (`>= tier_max_fps - 2`) alongside at least 2 zeros (motion then stall). `[wifi]` values below the lowest tier (`2.5M` / `15`) clamp to tier 3 with a one-line stderr warning.

## ADR-019 — Dialog sizing, two-step FPS picker, Wi-Fi-safe resolutions, and active-session suppression

Four small UX issues turned up when using the plug-in dialog across USB and Wi-Fi:

- **Dialog sizing without saved geometry:** At `320×200`, the mode picker clipped its third row (`Charge & transfer only`), and at `360×300`, the resolution picker clipped the `Note` column (`phone aspect` next to `2400x1080 @ 280`). I raised `show_dialog` to `340×300` and `show_resolution_dialog` to `420×320`. Zenity lets me resize any open window, and because each prompt launches a fresh Zenity process with these fixed defaults, it returns to the default size next time — I deliberately do not persist window geometry.
- **Second radiolist for FPS + per-transport `max_fps`:** I chose a second short radiolist (`show_fps_dialog`, `340×260`, offering `30 fps` and `60 fps` on USB and `[wifi].max_fps` capped at `30 fps` on Wi-Fi) after the resolution picker rather than adding another column to `show_resolution_dialog`. In a Zenity radiolist, only one row can be selected at a time, so letting me pick resolution and frame rate independently in a single dialog would require multiplying every resolution by every frame rate (10 rows on USB) and reintroducing clipping. The dialog saves the FPS choice into the table of the transport that opened it (`[display].max_fps`, default `60`, for USB; `[wifi].max_fps`, default `30`, for Wi-Fi), so picking `30 fps` over Wi-Fi never preselects `30` for USB next time. `bin/dextro` resolves USB DeX FPS from `[display].max_fps` (without raising a lower quality profile such as `fast` at `30`) and Wi-Fi FPS from `[wifi].max_fps` (clamped to the tier ladder).
- **Wi-Fi-safe resolution list:** High-pixel DeX geometries (`1920x1080 @ 240`, `2400x1080 @ 280`) saturate Wi-Fi even under the adaptive bitrate ladder. When the triggering serial is a Wi-Fi serial, `show_resolution_dialog` offers only `1440x900 @ 240`, `1280x800 @ 240`, and `1600x900 @ 240` (defaulting to `1280x800 @ 240` if nothing Wi-Fi-safe is saved in `dextro.local.toml`). USB keeps all five presets.
- **Active session file (`dextro-session.json`) and cross-transport suppression:** Plugging in a USB cable to charge or tether while DeX is already streaming over Wi-Fi used to pop the mode dialog for the same phone. `bin/dextro` now writes `$XDG_RUNTIME_DIR/dextro-session.json` (fallback `/tmp/dextro-session.json`, atomic `0600` with `O_NOFOLLOW`) once a session actually starts, recording `phone` (`ro.serialno`), `transport`, `mode`, `display` (updated with the virtual display ID when `scrcpy` logs `New display: ... (id=N)`, or `0` in mirror mode), `pid`, and UTC ISO `started` time, and removes it on clean exit. On an arrival event, `bin/dextro-watch` checks this file (ignoring missing, malformed, or stale dead-PID files): if an active session exists for the same phone on the **other** transport, it suppresses the prompt and logs `<serial>: session active over <transport> — no prompt`. Same-transport launches still go through the normal single-instance lock (`exit 4`), a different phone still prompts, and once the session ends the next arrival prompts again.

I would revisit the two-step DeX picker if I later move off Zenity to a small GTK/Adwaita dialog that can hold resolution and FPS controls side by side in one window, or extend `dextro-session.json` to a per-phone map if I ever stream two phones concurrently.

## ADR-020 — Aspect-ratio column and black-bar hints in the resolution picker

When I pick a DeX resolution in `show_resolution_dialog`, raw pixel dimensions (`1440x900`, `1600x900`, `2400x1080`) do not make it obvious at a glance which presets fill my 16:9 laptop screen and which leave black bars on the sides or top and bottom. I added an `Aspect` column between `Resolution` and `Note` (keeping `--print-column=2` so `parse_resolution_choice` is unchanged) and widened the dialog to `460×320` for both the USB and Wi-Fi lists.

`aspect_ratio(width, height)` reduces dimensions by `math.gcd` and displays `8:5` as the conventional `16:10`. `screen_aspect()` detects my panel aspect from `DEXTRO_SCREEN_ASPECT` (`WxH` or `W:H`), then the first mode of a connected `/sys/class/drm/card*-{eDP,DSI}*/modes`, falling back to `16:9`. Comparing each preset against `screen_aspect()` merges a black-bar hint into the existing `Note` column (`bars sides` when narrower than the screen, `bars top/bottom` when wider, empty when matching). I would revisit this only if I add multi-monitor selection where the target screen is not the built-in eDP/DSI panel.

## ADR-021 — Fullscreen toggle and hover-reveal Exit pill via a GNOME Shell extension

My feasibility study ([fullscreen-viewer-feasibility.md](fullscreen-viewer-feasibility.md)) ruled out piping `scrcpy` into a custom GTK viewer (view-only without reimplementing `scrcpy-server`'s control socket) and ruled out forcing XWayland + an external popup (loses native Wayland presentation and requires missing X11 tools). Because Wayland does not let normal clients query global pointer coordinates or float overlays above fullscreen windows, I implemented an optional GNOME Shell 51 extension (`extensions/dextro-fullscreen@local/`, installed with `extensions/install-extension.sh` and removed with `extensions/uninstall-extension.sh`).

The extension watches `global.display` `notify::focus-window` for focused `scrcpy` windows (matching `wm_class`, `wm_class_instance`, or title containing `scrcpy`, covering Flatpak's `com.genymobile.scrcpy`), adds a non-focus-stealing `St.Button` pill directly to `Main.layoutManager.uiGroup`, and raises it to the top when shown. When windowed, it shows a top-center `Fullscreen` pill that auto-hides after 3.5 s, re-appears on top-center hover, and calls `win.make_fullscreen()`. When fullscreen, a 100 ms `GLib.timeout_add` loop polls `global.get_pointer()` against a `300×60` px top-center hit area, reveals `Exit fullscreen` while hovered, hides it 1.5 s after the pointer leaves, and calls `win.unmake_fullscreen()` on click. `scrcpy`'s own `F11` and `Super+F` shortcuts stay completely untouched, and `disable()` removes all actors, signals, and timers cleanly.

The trade-off is GNOME-only support (`shell-version: ["51"]` must be bumped on major GNOME upgrades, and GNOME 45+ requires one re-login to discover a newly installed extension). I would revisit this if I switch away from GNOME or if upstream `scrcpy` adds a native fullscreen hover bar.
