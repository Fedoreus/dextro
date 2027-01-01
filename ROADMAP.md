# Roadmap

Direction: the **phone runs DeX, the Linux monitor is its display**. Fallback: mirror the phone screen onto the Linux monitor.
Transport: USB-C first (lowest latency), Wi-Fi as fallback.
Audio: off — the phone's speakers sound better.

Each phase has a definition of done (DoD).

## Phase 0 — Repo skeleton

- [x] Create the repository: `README.md`, `CONTRIBUTING.md`, `ROADMAP.md`, `docs/decisions.md`, `LICENSE`, `NOTICE`, `.gitignore`, `dextro.toml`.
- [x] `git init` + first commit in English, developer voice.
- [x] Remote `dextro` on GitHub (private repository, branch `main`).
- DoD: repo committed locally; `git log --oneline` shows the skeleton commit.

## Phase 1 — Toolchain and link proof

- [x] Install scrcpy 5.2 from Flatpak (`flatpak install flatpark com.genymobile.scrcpy`, system install; `flatpark` is the filtered system remote on my image).
- [x] `adb devices -l` shows the S25 Ultra over USB with `authorized` (`R5GX4K1AB2CD`, `usb:1-4`, 480 Mbps). Route to it is written down in `docs/usb-bringup.md` (kargs `pci=realloc pcie_port_pm=off`, BIOS Thunderbolt Security = No Security, Flatpak `--device=all`, phone reboot).
- [x] Wi-Fi link as the working transport for now: paired with `adb pair 192.0.2.10:5554` and connected `192.0.2.10:5555` (`adb devices -l` → `SM_S938B`).
- [x] 20-second H.265 mirror run with `--no-audio --video-codec=h265 --video-bit-rate=40M --max-fps=60`: server pushed, window opened, no errors.
- [ ] 60-second USB run with fps and dropped frames recorded (USB link is up; numbers still owed).
- DoD: log pasted in the card; dropped frames and resolution recorded. (Wi-Fi and USB links verified; numbers pending.)

## Phase 2 — DeX on a virtual display

- [x] Read LinDEX source (`src/dex.rs`): it does nothing more than pass `--new-display=WxH/DPI` to scrcpy; no separate binary or launcher command needed.
- [x] Reproduced by hand on the S25 Ultra (SM-S938B, Android 17, One UI 90000):
  `scrcpy --no-audio --video-codec=h265 --video-bit-rate=80M --max-fps=60 --new-display=1440x900/240 -s 192.0.2.10:5555`
  → `[server] INFO: New display: 1440x900/240 (id=30)` and focused window `com.sec.android.app.launcher/com.honeyspace.dexservice.SecondaryLauncher` (Samsung DeX launcher) on display 30.
- [x] No LinDEX binary needed: the wrapper calls scrcpy with the same flags (ADR-007).
- DoD: a working command line (or a recorded failure with the error text). — met.

## Phase 3 — Wrapper with three settings

- [x] `bin/dextro`: reads `dextro.toml` (defaults when missing) overlaid with `dextro.local.toml`, builds the scrcpy command from `mode`, `transport`, `quality`, `audio`.
- [x] Quality profiles:
  - `fast` → H.265, 16 Mbit/s, 30 fps
  - `balanced` → H.265, 40 Mbit/s, 60 fps
  - `sharp` → H.265, 80 Mbit/s, native resolution, 60 fps
- [x] `mode = "dex"` → virtual display of `display.width`×`display.height` at `display.dpi`; on failure, re-run as `mode = "mirror"` and say so in the log.
- [x] `audio = false` → always `--no-audio` unless set true.
- DoD: `dex` and `mirror` verified live over Wi-Fi (`192.0.2.10:5555`); fallback path verified in simulation; USB transport waits for a working data cable.

## Phase 4 — Plug-in dialog

- [x] `bin/dextro-watch` + `systemd/dextro-watch.service`: watches `adb track-devices` (covers both USB and Wi-Fi, ADR-008) and opens a `zenity --list --radiolist` dialog with three rows:
  - Charge & transfer data
  - DeX desktop
  - Mirror screen
- [x] Debounce 3 s per serial and ignore serials with an open dialog.
- [x] `udev/60-dextro.rules`: optional reference rule for Samsung vendor `04e8` permissions (not required to trigger the dialog).
- DoD: `bin/dextro-watch --once` exercised against live `adb track-devices` and `systemd/dextro-watch.service` passed `systemd-analyze --user verify`; physical 3× USB plug/unplug test waits for the cable.

## Phase 5 — Wi-Fi fallback

- [ ] `transport = "wifi"`: `adb tcpip 5556` then `adb connect <phone-ip>:5556`; store the last phone IP in `dextro.local.toml` (gitignored).
- [ ] Document the one-time step on the phone (Wireless debugging / same Wi-Fi).
- [ ] Measure and record latency over Wi-Fi versus USB so the cost of the fallback is known.
- DoD: mirror and DeX both start over Wi-Fi; numbers recorded.

## Phase 6 — Latency and sharpness tuning

- [ ] Compare `fast` / `balanced` / `sharp` with numbers (fps, dropped frames, bitrate actually used).
- [ ] Confirm VA-API decode is active (`--video-codec=h265`, check `intel_gpu_top` or scrcpy log).
- [ ] Set the default `quality` to the best measured value.
- DoD: a small table of three runs; default chosen and recorded in `docs/decisions.md`.

## Phase 7 — Audit and regression tests

- [ ] Review `bin/dextro`, the wrapper for quoting and `set -e` traps, the udev rule and the unit.
- [ ] Regression cases: cable pulled mid-session, phone screen locked, adb prompt pending, two plugs in a row, no phone attached.
- DoD: each case has a pass/fail line; every failure fixed or filed.

## Phase 8 — Packaging and hand-off

- [ ] `systemd --user` enable instructions, Silverblue install steps (flatpak + udev rule copy), uninstall and rollback.
- [ ] README finalized; push to GitHub `dextro`.
- DoD: a fresh shell can follow the README and get a dialog on plug-in.


## Phase 10 — No-debug transport: Wireless DeX via a Miracast sink

- [ ] Evaluate Miraclecast as a sink for Samsung Wireless DeX on this machine (needs a Wi-Fi card that allows P2P; check `iw list` for P2P-device).
- [ ] If feasible: a `transport = "wireless"` path that needs no USB debugging; record latency vs ADB/USB in `docs/measurements-wireless.md`.
- [ ] If not feasible: document the reason and keep ADB as the only path, with the dialog explaining the one-time USB-debugging step.
- DoD: a measured verdict, one way or the other.

## Phase 11 — Dialog and UX

- [x] Readable radio dialog (`zenity --radiolist`, width/height, title "Dextro", text names the phone and the transport), rows: DeX desktop on this screen / Mirror phone screen / Charge & transfer only, OK "Start", Cancel "Dismiss".
- [x] Remember the last choice via `[ ] always do the last choice` (stored in `dextro.local.toml` under `[dialog] skip = true`, `last = "dex"|"mirror"|"charge"`), logging one line when the dialog is skipped.
- [x] A short `dextro --status` line (device, transport, link speed) for scripts and the README.
- DoD: `--status` verified against the live S25 Ultra (`dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex`); dialog UX and `dialog.skip` verified with stub tests (interactive real-plug zenity check still manual).

## Phase 12 — Packaging

- [x] `tar.gz` + `install.sh` / `uninstall.sh`: copies `bin/`, the user unit into `~/.config/systemd/user`, sets the Flatpak `--device=all` override, prints the three host notes; `packaging/build-tarball.sh` builds `dist/dextro-<version>.tar.gz`.
- [x] AppImage recipe skeleton (`packaging/appimage/`): bundles the wrapper only, expects `scrcpy` + `adb` on the host (not built here; `appimagetool` is missing).
- [x] Flatpak note (`packaging/flatpak/README.md`) explaining why a nested Flatpak scrcpy is not possible and what a native manifest would need (not built here).
- [x] Release checksums (`packaging/build-checksums.sh`): generates sorted `dist/SHA256SUMS` covering the current version's tarball and AppImage, failing loudly if either asset is missing.
- DoD: `packaging/build-tarball.sh` produces `dist/dextro-*.tar.gz` and all shell scripts pass `bash -n`; live `install.sh` on a clean shell and GitHub release `v0.2.0` still pending.

## Release checklist

Before tagging and publishing a release:

- [ ] Run the test suite (`python3 -m unittest discover -s tests`) and `bash -n` on all scripts under `packaging/`.
- [ ] Tag the release commit (`vX.Y.Z`) and build the release assets from the repo root:
  - `./packaging/build-tarball.sh` → `dist/dextro-vX.Y.Z.tar.gz`
  - `./packaging/appimage/build-appimage.sh` → `dist/Dextro-vX.Y.Z-x86_64.AppImage`
  - `./packaging/build-checksums.sh` → `dist/SHA256SUMS`
- [ ] Verify the checksum file locally (`(cd dist && sha256sum -c SHA256SUMS)`).
- [ ] Attach `dextro-vX.Y.Z.tar.gz`, `Dextro-vX.Y.Z-x86_64.AppImage`, and `SHA256SUMS` to the GitHub release page.
