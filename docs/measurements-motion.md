# Motion measurement — DeX virtual display (`--print-fps`, USB and Wi-Fi)

Measured on my Galaxy S25 Ultra (`SM-S938B`, Android 17 / SDK 37, One UI `90000`) connected over both USB 2.0 (`R5GX4K1AB2CD`, `usb:1-4`, `480` Mbit/s in `/sys/bus/usb/devices/1-4/speed`) and wireless ADB (`adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp` on a 2.4 GHz 20 MHz channel, `wlp2s0`, channel 7 / 2442 MHz, `-64 dBm`, `rx 78.0 MBit/s` / `tx 117.0 MBit/s` PHY). Host decode ran on my Intel UHD 620 (`Mesa 26.2.8`, Wayland `wayland-0`, Flatpak `com.genymobile.scrcpy` 5.2).

This replaces the earlier ADB swipe-loop pass, where `adb shell input` round-trip pauses left the virtual display idle for much of each run and hid the real ceiling.

## Method

- **Raw `scrcpy` invocation** (bypassing `bin/dextro`):
  ```bash
  WAYLAND_DISPLAY=wayland-0 script -q -f -c \
    "flatpak run com.genymobile.scrcpy --no-audio --stay-awake --video-codec=h265 \
     --video-bit-rate=<B> --max-fps=<F> --new-display=1440x900/240 --print-fps -s <serial>" \
    <logfile>
  ```
  `script(1)` allocates a pty so `--print-fps` lines flush every second instead of sitting in a stdio block buffer. Each run is stopped with `flatpak kill com.genymobile.scrcpy` after ~23 s of active motion.
- **Keeping the virtual display awake:** the phone's `screen_off_timeout` is 30 s, and its virtual display shares DisplayGroup 0 with the built-in screen. Before each run I sent `adb -s <serial> shell input keyevent KEYCODE_WAKEUP` (without unlocking the lockscreen) and passed `--stay-awake` to `scrcpy` so the display stayed active for the full run. Afterwards I verified the phone's settings were back at baseline (`screen_off_timeout=30000`, `stay_on_while_plugged_in=0`).
- **Motion source on the DeX virtual display:** I served a small local HTML5 `<canvas>` page (`motion.html`) from `127.0.0.1:18765` through `adb -s <serial> reverse tcp:18765 tcp:18765` and opened it directly on the new virtual display as soon as `[server] INFO: New display: 1440x900/240 (id=N)` appeared:
  ```bash
  adb -s <serial> shell am start --display <N> \
    -a android.intent.action.VIEW \
    -d "http://127.0.0.1:18765/motion.html?run=<tag>" \
    --es com.android.browser.application_id dextro-bench \
    -n com.android.chrome/com.google.android.apps.chrome.Main
  ```
  The page loads once (~2 KB, so there is zero ADB reverse traffic during measurement) and runs a `requestAnimationFrame` loop at display refresh rate (60 Hz) drawing a prime-stepped scrolling 512×512 deterministic RGB noise texture across the full viewport, 48 moving stroked rectangles, a sweeping white vertical bar, and a live frame/time counter. That stresses both frame rate and H.265 bitrate simultaneously (a worst-case full-frame high-entropy workload, unlike a mostly static desktop).
- **Steady-state window:** every run produced 23 one-second `INFO: x fps` samples. I skipped the first 3 samples (startup and page launch) and averaged the remaining 20 steady-state seconds.
- **Verifying that the picture actually moved:** I could not capture a host screenshot on this GNOME/Wayland desktop — neither `gnome-screenshot`, `grim`, `spectacle`, nor `scrot` is installed, `org.gnome.Shell.Screenshot` over D-Bus returned `GDBus.Error:org.freedesktop.DBus.Error.AccessDenied`, and `adb shell screencap -d <N>` rejects virtual displays (`Display Id '<N>' is not valid`). Instead I verified movement three ways:
  1. During every run, `adb shell dumpsys window displays` confirmed `com.android.chrome` was focused and `visible=true`, `mode=fullscreen`, `mBounds=Rect(0, 0 - 1440, 900)` on display `N`, and the HTTP server logged `200 OK` for `GET /motion.html?run=<tag>`.
  2. In a separate short `scrcpy --record` sanity capture (using the pre-noise bands+boxes version of the same page on display `56`), extracting frames with `ffmpeg` at `t=1.0 s` (`FRAME 49`, `t=0.81 s`) and `t=2.5 s` (`FRAME 139`, `t=2.31 s`) confirmed visually that the animation filled the 1440×900 DeX display above the DeX taskbar and advanced by 90 frames in 1.50 s (60.0 fps).
  3. Over USB, `--print-fps` held ~30 / ~60 fps for 20 consecutive seconds (whereas an idle DeX desktop drops to 0 fps).

## Runs

All 6 runs decoded in hardware (`INFO: Video decoding: vaapi`, `INFO: Texture (VA-API): 1440x900`), had **0 errors**, and logged the same single cosmetic Wayland warning: `WARN: Could not set window icon: wayland: cannot set icon; required xdg_toplevel_icon_v1 protocol not supported`.

| transport | profile (codec / bitrate / cap) | display id | motion source | chronological `INFO: x fps` lines (all 23 s; first 3 skipped) | steady avg fps (min–max, skipped) | WARN / ERROR | picture moved |
|---|---|---|---|---|---|---|---|
| `usb` | `fast` (h265 / 16M / 30) | `63` | Chrome fullscreen `motion.html` (60 Hz noise+boxes canvas) | `19, 30, 30 \| 30, 30, 30, 31, 30, 30, 30, 29, 30, 30, 30, 31, 29, 30, 30, 30, 31, 30, 30, 28` | **29.95** (28–31, 1 skipped) | 1 WARN (icon) / 0 ERROR | yes (Chrome fullscreen on id 63, continuous 30 fps) |
| `usb` | `balanced` (h265 / 40M / 60) | `64` | Chrome fullscreen `motion.html` (60 Hz noise+boxes canvas) | `33, 58, 58 \| 59, 54, 60, 60, 60, 61, 60, 60, 58, 60, 60, 60, 60, 58, 58, 61, 60, 60, 59, 60` | **59.40** (54–61, 3 skipped) | 1 WARN (icon) / 0 ERROR | yes (Chrome fullscreen on id 64, continuous 60 fps) |
| `usb` | `sharp` (h265 / 80M / 60) | `65` | Chrome fullscreen `motion.html` (60 Hz noise+boxes canvas) | `32, 59, 60 \| 60, 58, 58, 60, 60, 61, 55, 55, 58, 60, 60, 60, 59, 60, 60, 60, 61, 60, 60, 56` | **59.05** (55–61, 5 skipped) | 1 WARN (icon) / 0 ERROR | yes (Chrome fullscreen on id 65, continuous 60 fps) |
| `wifi` | `fast` (h265 / 16M / 30) | `66` | Chrome fullscreen `motion.html` (60 Hz noise+boxes canvas) | `2, 7, 8 \| 8, 9, 7, 9, 9, 12, 12, 6, 8, 10, 13, 9, 14, 13, 11, 6, 13, 7, 8, 6` | **9.50** (6–14, 140 skipped) | 1 WARN (icon) / 0 ERROR | yes (Chrome fullscreen on id 66, choppy 6–14 fps) |
| `wifi` | `balanced` (h265 / 40M / 60) | `67` | Chrome fullscreen `motion.html` (60 Hz noise+boxes canvas) | `11, 2, 7 \| 13, 8, 7, 10, 9, 10, 12, 10, 9, 1, 3, 3, 6, 9, 6, 9, 7, 7, 4, 7` | **7.50** (1–13, 214 skipped) | 1 WARN (icon) / 0 ERROR | yes (Chrome fullscreen on id 67, choppy 1–13 fps) |
| `wifi` | `sharp` (h265 / 80M / 60) | `68` | Chrome fullscreen `motion.html` (60 Hz noise+boxes canvas) | `6, 5, 11 \| 9, 6, 6, 5, 8, 4, 6, 5, 5, 4, 3, 3, 3, 3, 3, 3, 3, 2, 4, 2` | **4.35** (2–9, 4 skipped) | 1 WARN (icon) / 0 ERROR | yes (Chrome fullscreen on id 68, stalled 2–9 fps) |

## Average steady-state fps per profile per transport

| profile | USB (480 Mbit/s USB 2.0) | Wi-Fi (2.4 GHz, 20 MHz) |
|---|---:|---:|
| `fast` (16M / 30) | **29.95 fps** | **9.50 fps** |
| `balanced` (40M / 60) | **59.40 fps** | **7.50 fps** |
| `sharp` (80M / 60) | **59.05 fps** | **4.35 fps** |

## Ceiling observed

- **Did the 30 vs 60 fps cap matter?**
  - **Over USB: yes, directly.** `fast` (`--max-fps=30`) sat cleanly at its cap (**29.95 fps**, 1 skipped frame in 20 s), while `balanced` and `sharp` (`--max-fps=60`) doubled throughput to **59.40 fps** and **59.05 fps**. Neither the USB 2.0 link nor the Intel UHD 620 VA-API decoder bottlenecked 1440×900 H.265 at 60 fps.
  - **Over Wi-Fi: no.** On this 2.4 GHz 20 MHz network (two wireless hops through the AP plus TLS ADB overhead), the link saturated well below 30 fps even at 16 Mbit/s (**9.50 fps** average), so raising the cap from 30 to 60 fps added no framerate.
- **Did 16 vs 40 vs 80 Mbit/s matter?**
  - **Over USB: barely for framerate.** Moving from `balanced` (40 Mbit/s) to `sharp` (80 Mbit/s) stayed at the 60 fps ceiling (**59.40** vs **59.05 fps**, 3 vs 5 skipped frames — within run-to-run noise). At 1440×900 (1.3 MP), 40 Mbit/s H.265 is already ~0.51 bits/pixel, so doubling to 80 Mbit/s buys no framerate headroom on USB.
  - **Over Wi-Fi: yes — inversely.** Every bitrate step cut delivered fps monotonically under full-frame motion: **9.50 fps** (16M) → **7.50 fps** (40M, 214 skipped frames) → **4.35 fps** (80M, where TCP backpressure throttled the phone encoder down to 2–4 fps before frames even reached the host to be skipped). Normal desktop motion (scrolling text or mostly static windows) compresses much smaller than this noise workload and will stay closer to the cap on Wi-Fi, especially on 5 GHz, but any full-screen video or fast drag hits the same bitrate wall.

## Recommendation

Switch the default `quality` in `dextro.toml` from `sharp` to **`balanced`** (`h265`, `40M`, `60 fps`): it matches `sharp`'s full ~60 fps ceiling over USB (`59.40` vs `59.05 fps`) at half the peak bitrate and avoids the worst TCP collapse (`7.50` vs `4.35 fps`) if I switch to Wi-Fi without also overriding `quality` (and use `--quality fast` explicitly on 2.4 GHz Wi-Fi).

## Second pass — real animation

Re-checked with Dextro's current native DeX flags (`--new-display=1440x900/240 --stay-awake --screen-off-timeout=600 --vd-desktop-mode --display-ime-policy=hide --no-audio --print-fps`) wrapped in `script(1)` for 12 s per run. I served a continuous 60 Hz HTML5 `<canvas>` animation (full-viewport HSL color sweep, moving diagonal stripes, sweeping vertical bar, and frame counter) over `127.0.0.1:8765` via `adb reverse tcp:8765 tcp:8765` and opened it in Chrome on each new virtual display (`200 OK` logged per run; `dumpsys window displays` confirmed Chrome focused on display `73`). All runs decoded on Intel UHD 620 VA-API (`INFO: Video decoding: vaapi`). The first `usb / balanced` attempt (display `70`) exited after 2 s (`38, 61` fps, 21 skipped) with `WARN: Device disconnected` (exit code `2`), so I ran `usb / balanced` once more (display `73`) for a full 12-sample pass.

| run | samples (`INFO: x fps`) | median | max | WARN / ERROR lines |
|---|---|---:|---:|---|
| `usb / fast` (`h265` / `16M` / `30`, id `69`) | `21, 27, 29, 30, 30, 30, 30, 30, 29, 30, 30, 30` (13 skipped) | **30.0** | **30** | 1 WARN (`xdg_toplevel_icon_v1`) / 0 ERROR |
| `usb / balanced` (`h265` / `40M` / `60`, id `73`) | `43, 60, 60, 60, 60, 60, 60, 58, 55, 60, 61, 60` (17 skipped, second 1 only) | **60.0** | **61** | 1 WARN (`xdg_toplevel_icon_v1`) / 0 ERROR |
| `usb / sharp` (`h265` / `80M` / `60`, id `71`) | `45, 60, 61, 60, 59, 24, 59, 61, 60, 59, 61, 60` (11 skipped, second 1 only) | **60.0** | **61** | 1 WARN (`xdg_toplevel_icon_v1`) / 0 ERROR |
| `wifi / sharp` (`h265` / `80M` / `60`, id `72`) | `17, 8, 4, 8, 10, 7, 12, 8, 8, 10, 6, 8` (183 skipped) | **8.0** | **17** | 1 WARN (`xdg_toplevel_icon_v1`) / 0 ERROR |

**Verdict:** Over USB every quality reaches its `--max-fps` cap (`30.0` / `60.0` / `60.0` fps median with `--vd-desktop-mode` enabled), while `wifi / sharp` stalls at `8.0` fps median (183 frames skipped), so `balanced` (`40M` / `60 fps`) is still the right default.
