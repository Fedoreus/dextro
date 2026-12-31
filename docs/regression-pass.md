# Hardware regression pass

Regression pass against my attached Galaxy S25 Ultra (`SM-S938B`, Android 17 / One UI `90000`, USB serial `R5GX4K1AB2CD` on `usb:1-4`, Wi-Fi mDNS `adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp` / `192.168.1.50:33599`) on Bluefin 45 (Wayland, `com.genymobile.scrcpy` 5.2 via Flatpak).

Baseline phone settings before starting:

```text
adb -s R5GX4K1AB2CD shell settings get system screen_off_timeout        -> 30000
adb -s R5GX4K1AB2CD shell settings get global stay_on_while_plugged_in  -> 0
```

Baseline lock state before starting: the phone was already locked and dozing (`deviceLocked=1`, `showing=true`, `deviceHasKeyguard=true`, `mWakefulness=Dozing`). I kept the RSA authorization intact, restored/verified phone settings (`30000` / `0`) and `flatpak ps` after every hardware scenario, disconnected the Wi-Fi serial I opened, and did not wake a PIN prompt.

## Summary

| # | Scenario | Result | Evidence line |
|---|---|---|---|
| 1 | No phone attached (status happy path + simulated no-device) | PASS (simulated; physical unplug needs-human) | Happy path: `dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240` (`rc=0`); simulated no-ADB: `dextro: none usb - quality=sharp mode=dex res=1440x900@240 hint=Samsung USB device present but not in adb: unlock the phone, enable USB debugging, or accept the prompt` (`rc=0`); launch with no ADB: `no USB device found (adb devices)` (`rc=2`) |
| 2 | Clean DeX launch and exit | PASS | `[server] INFO: New display: 1440x900/240 (id=55)` (`rc=124` on 12 s timeout); post-run `flatpak ps` clean, `screen_off_timeout=30000`, `stay_on_while_plugged_in=0` |
| 3 | Second launch right after | PASS | `[server] INFO: New display: 1440x900/240 (id=57)` (`rc=124` on 12 s timeout); post-run `flatpak ps` clean, `screen_off_timeout=30000`, `stay_on_while_plugged_in=0` |
| 4 | Launch while a scrcpy is already running | FAIL | First opened `[server] INFO: New display: 1440x900/240 (id=58)`; second also launched `[server] INFO: New display: 1440x900/240 (id=59)`; when the second exited, its `flatpak kill com.genymobile.scrcpy` killed the first instance and made the first wrapper log `dextro: DeX did not start, falling back to mirror` |
| 5 | Mirror fallback forced | PASS | Live `--quality fast`: `[server] INFO: New display: 1440x900/240 (id=60)` (`30000`/`0` restored); stubbed `flatpak` DeX failure: `dextro: DeX did not start, falling back to mirror` → `[stub] MIRROR_RUN: run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=16M --max-fps=30 --no-audio -s R5GX4K1AB2CD` (`rc=0`) |
| 6 | Phone locked | PASS (recorded; unlock needs-human) | `[server] INFO: New display: 1440x900/240 (id=61)` created while `deviceLocked=1`, `mWakefulness=Dozing`, but Display 61 stayed `mSleeping=true`, `mCurrentFocus=null`, `state OFF`; post-run `30000`/`0` restored and phone stayed dozing with no PIN prompt woken |
| 7 | Wi-Fi transport | PASS | Status: `dextro: SM_S938B wifi adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp quality=sharp mode=dex res=1440x900@240` (`rc=0`); 10 s mirror: `INFO: --> (tcpip) 192.168.1.50:33599 device SM_S938B`, `INFO: Video decoding: vaapi`, `INFO: Texture (VA-API): 1080x2340`; `disconnected 192.168.1.50:33599`, `30000`/`0` restored |
| 8 | USB debugging prompt pending | needs-human (stub tests PASS) | RSA key not revoked; `python3 -m unittest discover -s tests -v` passed `Ran 73 tests in 56.935s` (`OK`), including `test_resolve_device_unauthorized_usb_explains_prompt`, `test_unauthorized_usb_status_emits_hint`, and three `WatchTests` unauthorized dialog tests |

## Scenario details

### 1. No phone attached

I did not unplug the USB cable. I checked `--status` against the attached phone and simulated an unreachable ADB server with `ADB_SERVER_SOCKET=tcp:127.0.0.1:5999` (verified no daemon started on port 5999):

- `bin/dextro --status` → `dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240` (`rc=0`).
- `ADB_SERVER_SOCKET=tcp:127.0.0.1:5999 bin/dextro --status --transport usb` → `dextro: none usb - quality=sharp mode=dex res=1440x900@240 hint=Samsung USB device present but not in adb: unlock the phone, enable USB debugging, or accept the prompt` (`rc=0`). Because the phone stayed plugged in, `/sys/bus/usb/devices` still reported vendor `04e8` and triggered the Samsung-present hint.
- `ADB_SERVER_SOCKET=tcp:127.0.0.1:5999 DEXTRO_SYS_USB_DEVICES=/tmp/empty-usb-dir-nonexistent bin/dextro --status --transport usb` → `dextro: none usb - quality=sharp mode=dex res=1440x900@240 hint=no device: plug the cable, unlock the phone, accept the USB-debugging prompt` (`rc=0`).
- `ADB_SERVER_SOCKET=tcp:127.0.0.1:5999 bin/dextro --transport usb` → `no USB device found (adb devices)` (`rc=2`).

Physical unplug of the cable remains a manual check to exercise the real sysfs disappearance.

### 2. Clean DeX launch and exit

- Command: `timeout -k 5 12 bin/dextro --transport usb --mode dex`
- Output: `/app/extra/scrcpy/scrcpy-server: 1 file pushed`, `[server] INFO: Device: [samsung] samsung SM-S938B (Android 17)`, `[server] INFO: New display: 1440x900/240 (id=55)`.
- Exit: `rc=124` (clean SIGTERM teardown via `SignalStopper` + `stop_scrcpy_child`).
- Post-check: no `com.genymobile.scrcpy` in `flatpak ps`; `screen_off_timeout=30000`, `stay_on_while_plugged_in=0`.

### 3. Second launch right after

- Command: `timeout -k 5 12 bin/dextro --transport usb --mode dex` immediately after scenario 2.
- Output: `[server] INFO: New display: 1440x900/240 (id=57)` (`rc=124`).
- Post-check: no leftover `com.genymobile.scrcpy` in `flatpak ps`; `screen_off_timeout=30000`, `stay_on_while_plugged_in=0`.

### 4. Launch while a scrcpy is already running (FAIL — confirmed bug)

- Setup: started `timeout -k 5 25 bin/dextro --transport usb --mode dex` in the background; at `t=5s` it had created `[server] INFO: New display: 1440x900/240 (id=58)`.
- Action: launched a second `timeout -k 5 10 bin/dextro --transport usb --mode dex`.
- Observed bug:
  1. `bin/dextro` has no single-instance check or lock, so the second invocation started a duplicate `scrcpy` session and opened `[server] INFO: New display: 1440x900/240 (id=59)`.
  2. When the second invocation timed out (`RC=124`), `stop_scrcpy_child()` ran `flatpak kill com.genymobile.scrcpy`, which terminated every running `com.genymobile.scrcpy` Flatpak instance — including the first session.
  3. Because the first session's `scrcpy` child died with a non-zero exit code inside `DEX_FAIL_WINDOW_SECS` (15 s) while its own wrapper had not received SIGTERM/SIGINT, the first `bin/dextro` falsely triggered mirror fallback (`dextro: DeX did not start, falling back to mirror`) and spawned a third `scrcpy` instance.
- Cleanup: after stopping the first process and running `flatpak kill com.genymobile.scrcpy`, `flatpak ps` was clean and `screen_off_timeout=30000`, `stay_on_while_plugged_in=0`.
- Suggested fix: hold a non-blocking `fcntl.flock` lock (for example under `$XDG_RUNTIME_DIR/dextro-<serial>.lock`) in `bin/dextro` before launching `scrcpy`, exiting cleanly with an informative message when a session is already active. I did not modify `bin/dextro` during this pass.

### 5. Mirror fallback forced

- Live check: `timeout -k 5 10 bin/dextro --transport usb --mode dex --quality fast` → `[server] INFO: New display: 1440x900/240 (id=60)` (`rc=124`), `flatpak ps` clean, `30000`/`0` restored.
- Forced fallback: placed a temporary `flatpak` stub first on `PATH` (handling `info`, `info --show-permissions` with `devices=all;`, failing any `run` that carries `--new-display=`, and printing the fallback `run` command) while still using the real `adb` and attached phone `R5GX4K1AB2CD`:
  ```text
  [stub] ERROR: Simulated virtual display creation failed
  dextro: DeX did not start, falling back to mirror
  [stub] MIRROR_RUN: run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=16M --max-fps=30 --no-audio -s R5GX4K1AB2CD
  ```
  Exit code `0`; `--new-display=` and DeX-only flags were dropped while `--quality fast` (`h265`, `16M`, `30`) stayed intact.

### 6. Phone locked

- Pre-check confirmed the phone was already locked (`deviceLocked=1`, `showing=true`, `deviceHasKeyguard=true`, `mWakefulness=Dozing`), so I did not send `input keyevent 26` (which toggles power and on a dozing screen would wake the lockscreen/PIN prompt).
- Command: `timeout -k 5 10 bin/dextro --transport usb --mode dex`, inspecting `dumpsys` at `t=4s`.
- Observed behaviour:
  - `scrcpy` pushed cleanly, set `mStayOn=true` and `mScreenOffTimeoutSetting=600000`, and created `[server] INFO: New display: 1440x900/240 (id=61)`.
  - Android kept the device asleep (`mWakefulness=Dozing`, `deviceLocked=1`): Display 0 showed `mSleeping=true mAllSleepTokens=[{"Display-off", ...}, {"keyguard", ...}]` and Display 61 showed `mSleeping=true mAllSleepTokens=[{"Display-off", ...}]`, `mCurrentFocus=null`, `state OFF`.
  - Because `scrcpy` does not exit with an error in this state, `bin/dextro` neither fell back to mirror nor printed a "phone is locked" warning — it stays open waiting until the phone is unlocked or the session is closed.
- Post-check: `rc=124`, no `com.genymobile.scrcpy` running, `screen_off_timeout=30000`, `stay_on_while_plugged_in=0`, phone still `mWakefulness=Dozing` / `showing=true` with no PIN prompt woken.
- Unlocking requires manual PIN/biometric entry and was intentionally left to the user.

### 7. Wi-Fi transport

- `bin/dextro --status --transport wifi` → `dextro: SM_S938B wifi adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp quality=sharp mode=dex res=1440x900@240` (`rc=0`).
- `timeout -k 5 10 bin/dextro --mode mirror --transport wifi`:
  - Fell back from stale port `35519` in `dextro.local.toml` to mDNS discovery (`192.168.1.50:33599`), connected via ADB, and updated `[wifi].adb_port = 33599` in `dextro.local.toml`.
  - Opened mirror stream with hardware VA-API decode: `INFO: --> (tcpip) 192.168.1.50:33599 device SM_S938B`, `INFO: Video decoding: vaapi`, `INFO: Texture (VA-API): 1080x2340` (`rc=124`).
- Cleanup: `adb disconnect 192.168.1.50:33599` → `disconnected 192.168.1.50:33599`; `flatpak ps` clean; `screen_off_timeout=30000`, `stay_on_while_plugged_in=0`.

### 8. USB debugging prompt pending

- I did not revoke the ADB RSA key on the phone, so live hardware verification remains `needs-human`.
- Verified stub coverage with `python3 -m unittest discover -s tests -v`:
  - `Ran 73 tests in 56.935s` → `OK`.
  - Passing unauthorized-prompt tests: `StatusTests.test_resolve_device_unauthorized_usb_explains_prompt`, `StatusTests.test_unauthorized_usb_status_emits_hint`, `WatchTests.test_unauthorized_ignores_dialog_skip_and_shows_allow_hint`, `WatchTests.test_unauthorized_to_device_while_dialog_open_does_not_open_second_modal`, `WatchTests.test_unauthorized_usb_shows_allow_hint_in_single_dialog`.

## Gaps and risks

- **Concurrent launch bug (Scenario 4):** Launching a second `bin/dextro` while one is running starts a duplicate virtual display, and stopping the second runs `flatpak kill com.genymobile.scrcpy`, killing the first session and triggering a spurious mirror fallback if within 15 s. Needs a lockfile guard in `bin/dextro`.
- **Locked phone silent off-display (Scenario 6):** When launched while the phone is locked and dozing, `scrcpy` creates the virtual display in `state OFF` without failing, so `bin/dextro` gives no hint that the user must unlock the phone. A pre-launch or status check against `dumpsys trust` / `deviceLocked` (or a stderr note) would avoid a confusing blank window.
- **Phone stayed locked across the pass:** Scenarios 2, 3, and 5 (live `--quality fast`) verified virtual display creation (`New display: 1440x900/240`), `scrcpy-server` lifecycle, and setting restoration while `deviceLocked=1`; verifying live unlocked DeX pixels (`SecondaryLauncher` awake on the virtual display) still needs a human unlock.
- **Human-only checks remaining:** Physical USB unplug (Scenario 1 real sysfs drop), manual unlock after locked launch (Scenario 6), and real pending USB-debugging RSA prompt (Scenario 8).

## Follow-up pass — cable pull simulated, locked-phone warning confirmed

- **Cable pulled mid-session (simulated, real kernel path).** Started `bin/dextro --transport usb --mode dex` (display `id=74` up), then unbound the phone from the USB driver (`echo 1-4 > /sys/bus/usb/drivers/usb/unbind`, root) after 6 s, waited, rebound it.
  - scrcpy printed `WARN: Device disconnected` then `session is restarted.` and, once the device was bound again and adb re-attached (`usb:1-4 transport_id=9`), came back decoding (`INFO: Video decoding: vaapi`, `Texture (VA-API): 1080x2340`).
  - No orphan: `flatpak ps | grep scrcpy` empty after cleanup.
  - Phone settings after the test: `screen_off_timeout=30000`, `stay_on_while_plugged_in=0` — restored.
- **Locked phone warning (R5) confirmed live.** The same run happened while the phone was locked, and stderr carried `dextro: the phone is locked; Android does not start display apps while locked — unlock it to see DeX` before `New display: 1440x900/240 (id=74)`.
- **Unlock check is blocked by the PIN:** `dumpsys power` shows `mWakefulness=Dozing`, `mDreamingLockscreen=true`; `adb shell wm dismiss-keyguard` and `input keyevent 224` do not pass a PIN screen, so the unlocked-pixels check still needs the phone's PIN typed by hand.
- **Unlocked DeX confirmed (manual unlock by the owner).** With the phone unlocked (`mWakefulness=Awake`, `mDreamingLockscreen=false`), `bin/dextro --transport usb --mode dex` produced virtual display `mDisplayId=76` ("scrcpy") with the DeX launcher focused and visible: `mCurrentFocus=Window{… com.sec.android.app.launcher/com.honeyspace.dexservice.SecondaryLauncher}`, `visible=true` — DeX desktop renders on the Linux monitor as expected.
