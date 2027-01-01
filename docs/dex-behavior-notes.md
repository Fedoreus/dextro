# Native DeX behaviour on the Galaxy S25 Ultra and what Dextro should mirror

Read-only research on my Galaxy S25 Ultra (`SM-S938B`, serial `R5GX4K1AB2CD`,
Android 17 / SDK 37, One UI `90000`) over USB ADB (`usb:1-4`), plus short live
probes with `scrcpy 5.2` creating a temporary virtual display (`1440x900/240`).
No phone settings were modified during this investigation.

## 1. Screen timeout and keep-on

### Baseline readings on the phone

```text
adb -s R5GX4K1AB2CD shell settings get system screen_off_timeout            -> 30000   (30 s)
adb -s R5GX4K1AB2CD shell settings get global stay_on_while_plugged_in      -> 0       (off)
adb -s R5GX4K1AB2CD shell settings get global external_display_screen_timeout -> 600000 (10 min)
adb -s R5GX4K1AB2CD shell settings get system dim_screen                    -> 1
```

From `adb -s R5GX4K1AB2CD shell dumpsys power`:

```text
mWakefulness=Awake
mPlugType=2                                                 # USB
mStayOn=false
mStayOnWhilePluggedInSetting=0
mScreenOffTimeoutSetting=30000
mMinimumScreenOffTimeoutConfig=3000
mUserActivityTimeoutOverrideFromWindowManager=-1
mUserActivityTimeoutForDexOverrideFromWindowManager=-1
mDozeAfterScreenOff=true
```

### Why keep-on matters for a virtual DeX display

While `scrcpy --new-display=1440x900/240` was running, `dumpsys display` showed
that the virtual display (`id=11`) and the built-in screen (`id=0`) still share
the single display/power group (`Display Groups: size=1`, `mDisplayGroupId=0`),
even when `DisplayDeviceInfo` carries `FLAG_OWN_DISPLAY_GROUP`.

When the phone's 30 s `screen_off_timeout` fired during my probe, both displays
went to sleep together in `dumpsys window displays`:

- Display 0: `mSleeping=true mAllSleepTokens=[{"Display-off", ...}, {"keyguard", ...}]`
- Display 11: `mSleeping=true mAllSleepTokens=[{"Display-off", ...}]`, `state OFF`

Samsung's `global external_display_screen_timeout=600000` did **not** apply to
the `scrcpy` virtual display (`mUserActivityTimeoutForDexOverrideFromWindowManager`
stayed `-1`, and `mScreenOffTimeoutSetting` stayed `30000`).

### Samsung DeX / keep-screen-on settings found

Read-only search of `settings list system`, `secure`, and `global`:

- `system`: `dex_on_external_display=0`, `dex_flow_pointer=0`, `dex_cmd_arrow=1`,
  `dex_lockscreen_wallpaper_transparency=1`, `dex_system_wallpaper_transparency=1`,
  `backup_screen_off_timeout=0`, `screen_off_timeout=30000`.
- `secure`: no standalone `dex*` keys (only `"dexHighResolutionExternalDisplay": false`
  inside the Good Lock MultiStar JSON blob). Samsung Display Assistant
  (`com.samsung.android.displayassistant`) provides a "Keep screen on" QS tile,
  not a DeX-specific setting key.
- `global`: `external_display_screen_timeout=600000`, `external_display_type=0`,
  `external_display_resolution=FHD`, `external_display_arrangement=0`,
  `external_display_orientation=0`, `external_display_audio_output=0`,
  `stay_on_while_plugged_in=0`, `wireless_dex_scan_device=0`,
  `wireless_dex_uuid_tv=null`.

None of these provide a "keep screen on while DeX runs" toggle that applies to
a `scrcpy` virtual display.

### Options to keep DeX awake and restore cleanly

1. **Let `scrcpy 5.2` manage it on-device (preferred):**
   - `-w` / `--stay-awake`: keeps the device awake while plugged in (sets
     `stay_on_while_plugged_in` while running and restores the original value in
     `scrcpy-server` cleanup on exit). Covers USB; does **not** keep the device
     awake over Wi-Fi if unplugged on battery.
   - `--screen-off-timeout=<seconds>`: temporarily sets `system screen_off_timeout`
     (for example `600` to match Samsung's `external_display_screen_timeout`) and
     restores the initial value on exit inside `scrcpy-server`. Works on both USB
     and Wi-Fi on battery.
   - `-S` / `--turn-screen-off`: turns off the phone's physical OLED panel via
     `SurfaceControl` display power mode without putting `PowerManager` to sleep,
     so the phone stays dark on the desk while DeX stays awake. Must be paired
     with `-w` or `--screen-off-timeout` so PowerManager does not still time out
     after 30 s.
   - Because `scrcpy-server` runs on the phone and cleans up when its control
     socket closes, values are restored even if the USB cable is pulled mid-session
     or the Linux host crashes.
2. **Manual ADB commands (fallback if ever done outside `scrcpy`):**
   - `adb shell svc power stayon usb` (equivalent to `adb shell settings put global stay_on_while_plugged_in 2`; bitmask is `1`=AC, `2`=USB, `4`=Wireless, `7`=all). Restore with `adb shell settings put global stay_on_while_plugged_in <saved>` (or `svc power stayon false` when saved value was `0`).
   - `adb shell settings put system screen_off_timeout 600000` and restore to saved `30000`.
   - Downside: if the USB cable is yanked mid-session, the host loses ADB before
     it can run the restore command, leaving the phone's settings modified.

## 2. Phone screen while DeX runs on a virtual display, and phone-as-touchpad

### What Display 0 and the virtual display show

During live `scrcpy --new-display=1440x900/240` probes:

- **Display 0 (the phone itself)** stays completely independent and continues
  showing normal phone apps (`ginlemon.flowerfree/ginlemon.flower.HomeScreen` or
  whatever app is open), with its own `StatusBar` (`96 px` portrait / `84 px`
  landscape) and 3-button `NavigationBar0` (`135 px`).
- **Virtual display (`1440x900/240`)** automatically starts
  `com.sec.android.app.launcher/com.honeyspace.dexservice.SecondaryLauncher`
  along with `DexTaskbarWindow` (`56 px` tall at the bottom, `[0,844][1440,900]`,
  `ty=NAVIGATION_BAR_PANEL`, owned by `com.sec.android.app.launcher`).
- **No touchpad prompt or notification** appears on Display 0 (`dumpsys notification`
  only showed the existing battery protection and systemui notifications).

### Important Android 17 / One UI 9 finding: `--vd-desktop-mode`

Comparing `scrcpy 5.2` with and without its Android 17+ `--vd-desktop-mode` flag:

| Probe | Display flags | `wm shell dump` desktop state | Task container windowing mode |
|---|---|---|---|
| `--new-display=1440x900/240` (`id=12`) | `mFlags=65483` | `hasExternalDisplay=true`, `Display#12 isDesktopFirst=false`, not in `desktopExternalDisplayIds` | `fullscreen` |
| `--new-display=1440x900/240 --vd-desktop-mode` (`id=11`, `id=13`) | `mFlags=196035` | `hasExternalDisplay=true`, `Display#13 isDesktopFirst=true`, `desktopExternalDisplayIds=[11, 13]` | `freeform` (creates desks `Desk #4740`, `Desk #4742`) |

Without `--vd-desktop-mode`, `SecondaryLauncher` and `DexTaskbarWindow` still
appear, but WMShell does not mark the virtual display as desktop-first. With
`--vd-desktop-mode`, Android 17 / One UI 9 treats the virtual display as a real
desktop-first external display with freeform desks.

### Phone as touchpad / keyboard for DeX

Legacy DeX packages from older One UI versions do **not** exist on this phone:

```text
pm path com.samsung.android.dex              -> (not installed)
pm path com.sec.android.app.desktoplauncher  -> (not installed)
pm path com.sec.android.desktopmode.uiservice -> (not installed)
pm path com.sec.android.app.dexonpc          -> (not installed)
```

On One UI 9, DeX is split between HoneySpace (`com.sec.android.app.launcher`)
and SystemUI (`com.android.systemui`). The phone-as-touchpad components live in
SystemUI:

- Controller: `com.android.systemui.dextouchpad.DexTouchpadController`
- Activity: `com.android.systemui/com.android.systemui.dextouchpad.activity.TouchpadActivity`
- Related settings:
  - `system`: `touchpad_enabled=0`, `touchpad_pointer_speed=-1`, `touchpad_visualizer=0`
  - `global`: `autorun_touchpad=0`, `dex_touchpad_enabled=0`,
    `dex_touchpad_desktop_display_id=-1`, `dex_touchpad_rotation=3`,
    `dex_touchpad_spen_detached=0`, `touchpad_scrolling_direction=1`, `keyboard_dex=0`
- Settings screen (for external touchpad config): `com.android.settings/.Settings$SecTouchpadSettingsActivity` (action `com.samsung.settings.TOUCHPAD_SETTINGS`).

**Can ADB trigger the phone-as-touchpad? No.**

1. While no virtual display is active, `com.android.systemui.dextouchpad.activity.TouchpadActivity`
   is in `com.android.systemui`'s `disabledComponents`.
2. When `scrcpy --new-display=1440x900/240` creates the virtual display, SystemUI
   automatically flips `TouchpadActivity` into `enabledComponents` (and disables
   it again when `scrcpy` exits).
3. However, `DexTouchpadController` still reports `isConnectedDexMode=false` and
   `dexDisplayIds=[]` (both with and without `--vd-desktop-mode`), so SystemUI
   never posts the "Use your phone as a touchpad" notification and `autorun_touchpad`
   does not trigger.
4. `cmd package query-activities -n com.android.systemui/com.android.systemui.dextouchpad.activity.TouchpadActivity`
   shows `enabled=true exported=false` (`uid=10051`). Calling it via ADB shell
   (`uid=2000`) is rejected by ActivityManager:

```text
adb -s R5GX4K1AB2CD shell am start -n com.android.systemui/com.android.systemui.dextouchpad.activity.TouchpadActivity
-> java.lang.SecurityException: Permission Denial: starting Intent { flg=0x10000000 xflg=0x4 cmp=com.android.systemui/.dextouchpad.activity.TouchpadActivity } from null (pid=29757, uid=2000) not exported from uid 10051
```

In practice, Dextro runs on a Linux desktop with a real mouse and keyboard
already forwarded into the virtual display by `scrcpy`, so the phone touchpad is
not needed — and for the on-screen keyboard, `scrcpy --display-ime-policy=local|fallback|hide`
(plus `secure show_ime_with_hard_keyboard=1`) controls whether the soft keyboard
shows on the DeX display, falls back to Display 0, or stays hidden while typing
on the Linux keyboard.

## 3. DeX display settings that matter

### Status bar, navigation bar, and taskbar

- **Virtual display:** `com.sec.android.app.launcher` owns `DexTaskbarWindow`
  (`ty=NAVIGATION_BAR_PANEL`, height `56 px` at `240 dpi` → `[0,844][1440,900]`),
  which provides the `navigationBars`, `systemGestures`, `mandatorySystemGestures`,
  and `tappableElement` insets. There is no separate top `StatusBar` window on the
  virtual display; status icons and quick settings live in the DeX taskbar.
- **System decorations flag:** do **not** pass `--no-vd-system-decorations` to
  `scrcpy`, or `SecondaryLauncher` / `DexTaskbarWindow` will not attach.
- **Relevant settings keys:**
  - `global desktop_windowing_force_hide_taskbar=0`
  - `global freeform_caption_type=1`, `global freeform_corner_gesture_level=2`
  - `global shade_display_awareness=status_bar_latest_touch`
  - `secure navigation_mode=0` (3-button on Display 0; does not need changing for DeX)
  - Settings activities: `TaskBarSettingsActivity`, `TaskbarStyleSettingsActivity`,
    `TaskbarPositionSettingsActivity`.

### Resolution list and display topology

- **Built-in screen (`displayId=0`):** `dumpsys display` exposes `1440x3120`,
  `1080x2340` (active, `modeId 8`), and `720x1560` at 10–120 Hz.
- **External DeX resolution hints:** `settings list global` only shows the
  current string `external_display_resolution=FHD` (plus MultiStar's
  `"dexHighResolutionExternalDisplay": false`). No static table of Samsung's
  external monitor resolutions (`HD+`, `FHD`, `WQHD`, `UWQHD`, `UHD`) is exposed
  through `dumpsys display` or `settings` while no physical DP/HDMI sink is
  attached.
- **Why this does not limit Dextro:** `external_display_resolution` is ignored
  for `scrcpy` virtual displays. `scrcpy --new-display=<W>x<H>/<DPI>` defines the
  virtual display's exact mode directly (`1440x900@60`, `wm size -d 13` =
  `Physical size: 1440x900`) and registers it in `DisplayTopology` alongside
  Display 0 (`secure include_default_display_in_topology=1`,
  `secure mirror_built_in_display=0`). Dextro can match the Linux monitor's
  resolution directly via `--new-display` without touching Samsung's resolution
  setting or MultiStar.

### Font scale, external zoom, and `wm density` interaction

- **Phone font scale:** `system font_scale=1.0`, `system device_font_scale=1.0`.
- **External desktop scale keys:**
  - `global font_scale_on_external_desktop_display=1.0`
  - `global screen_zoom_on_external_desktop_display=160`
  - On the `scrcpy --new-display=1440x900/240` display, `overrideConfig` reported
    `240dpi` (`sw600dp w960dp h600dp`) — the `/DPI` argument to `--new-display`
    governs the virtual display's density directly, not `screen_zoom_on_external_desktop_display=160`.
- **`wm density` interaction:**
  - Display 0 has `secure display_density_forced=450` (stored in
    `DisplayWindowSettingsProvider`, `mForcedDensity=450`; `wm density -d 0` →
    `Physical density: 450`).
  - The virtual display has its own independent density (`wm density -d 12` /
    `-d 13` → `Physical density: 240`).
  - Calling `wm density <N>` without `-d <DISPLAY_ID>` modifies Display 0 and
    persists to `display_density_forced`, shrinking or bloating the phone UI.
    Dextro should never run `wm density`; set UI scale exclusively through
    `--new-display=<W>x<H>/<DPI>` (lower DPI = more desktop space, e.g. `160`–`240`).

## 4. What Dextro should set and restore on connect / disconnect

Prefer `scrcpy 5.2` flags over raw `adb shell settings put` wherever `scrcpy`
handles cleanup inside `scrcpy-server` on the phone: on-device cleanup still
runs if the USB cable is pulled or the host exits abruptly.

| Purpose | Mechanism / key | Value while DeX runs | Value on disconnect | Risk |
|---|---|---|---|---|
| Real Android 17 / One UI 9 desktop windowing (freeform desks) | `scrcpy` flag `--vd-desktop-mode` | enabled on `mode = "dex"` | N/A (virtual display torn down on exit) | Low on Android 17 (verified `isDesktopFirst=true`, `mWindowingMode=freeform`); fails on Android <17, so gate on SDK >= 37 or fall back without it. |
| Keep DeX from sleeping after 30 s (USB) | `scrcpy` flag `-w` / `--stay-awake` (sets `global stay_on_while_plugged_in`) | active while plugged in | `scrcpy-server` restores prior value (`0`) | Low: restored on-device on socket close. Does not prevent sleep on Wi-Fi when unplugged on battery. |
| Keep DeX from sleeping on Wi-Fi / battery too | `scrcpy` flag `--screen-off-timeout=600` (sets `system screen_off_timeout`) | `600` s (matches Samsung's `external_display_screen_timeout=600000`) | `scrcpy-server` restores prior value (`30000`) | Low–Medium: restored by `scrcpy-server` on exit; if `scrcpy-server` itself crashes (rare), phone stays at 10 min timeout until reset. |
| Keep phone screen dark on desk (native DeX feel) | `scrcpy` flag `-S` / `--turn-screen-off` | Display 0 panel off (`SurfaceControl`) while DeX stays awake | Display 0 wakes normally on power button or next unlock (optionally `--power-off-on-close` to leave it off) | Low: needs `-w` or `--screen-off-timeout`, otherwise Display 0's 30 s timeout still sleeps DisplayGroup 0 and freezes/sleeps the virtual display. Also hides Display 0 if the user wants to use the phone simultaneously, so keep this deliberate/documented. |
| Hide redundant soft keyboard on DeX display | `scrcpy` flag `--display-ime-policy=hide` (or `fallback`) | `hide` (since Linux keyboard is attached) | N/A (per-virtual-display policy, torn down on exit) | Low: if the user ever wants the Android IME on screen (e.g. emoji/voice), `hide` suppresses it; `fallback` puts it on Display 0 instead. |
| Manual fallback: stay awake via ADB (only if not using `scrcpy -w`) | `global stay_on_while_plugged_in` (or `svc power stayon usb`) | `2` (USB) | saved value (`0`) | Medium–High: if USB is unplugged mid-session, host cannot restore it and the phone stays awake whenever plugged in until manually reset. Avoid in favour of `scrcpy -w`. |
| Manual fallback: screen timeout via ADB (only if not using `--screen-off-timeout`) | `system screen_off_timeout` | `600000` (10 min) | saved value (`30000`) | Medium–High: same unplug-leak risk as above; avoid in favour of `scrcpy --screen-off-timeout`. |

### Settings Dextro should **not** touch

- `wm density` / `secure display_density_forced`: affects Display 0 and persists;
  pass `/<dpi>` in `--new-display` instead.
- `global external_display_resolution`: ignored by virtual displays; pass
  `<w>x<h>` in `--new-display` instead.
- `system dex_on_external_display`, `global dex_touchpad_*`, `global autorun_touchpad`:
  internal One UI state that does not activate `DexTouchpadController` for
  virtual displays, and `TouchpadActivity` cannot be started by non-root ADB
  (`exported=false`).
- `system font_scale`, `secure navigation_mode`: global phone UI settings that
  leak onto Display 0 and have no benefit for the virtual display.

## Wallpaper cannot be applied on the `--new-display` DeX desktop

Choosing a wallpaper in DeX (Settings → Wallpaper and style, or long-press the desktop → Gallery) ends in a picker that cannot apply anything to the virtual display. `logcat` during the attempt shows `SemWallpaperManagerService.getDisplayId` throwing `IllegalStateException: no external display attached` for the scrcpy display (type `TYPE_VIRTUAL`) — the Samsung wallpaper service only tracks real external displays (HDMI / DeX over DisplayPort), so it never creates a wallpaper surface for the virtual display.

Tried and no change: without `--vd-desktop-mode`, with `--no-vd-system-decorations`, `320` dpi, `--display-ime-policy=local`. This is a Samsung DeX limitation for virtual displays, not a scrcpy flag; the DeX desktop keeps its default background.

### Multitask button opens a desktop switcher that cannot be dismissed

Clicking the taskbar multitask/Recents button (`|||`) on the `--new-display=1440x900/240 --vd-desktop-mode` DeX desktop (probed on displays `137` and `138` via `bin/dextro --transport usb --mode dex`) opens `com.sec.android.app.launcher/com.android.quickstep.RecentsActivity` showing the desktop switcher card (`Desktop 80` / `No open windows`). Because `--vd-desktop-mode` sets the virtual display's `DefaultTaskDisplayArea` to `WINDOWING_MODE_FREEFORM` (`5`), `TaskLaunchParamsModifier` launches `RecentsActivity` as an orphan freeform task (`Rect(402, 54 - 1170, 790)`) outside the active desk, and `ShellDesktopMode` rejects it as illegal state:

```text
dumpsys window (display 137):
  mCurrentFocus=Window{dbe6461 u0 com.sec.android.app.launcher/com.android.quickstep.RecentsActivity}
  mFocusedApp=ActivityRecord{89777445 u0 com.sec.android.app.launcher/com.android.quickstep.RecentsActivity t5413}

dumpsys activity activities:
  * Task{6eb5708 #5413 type=recents A=10158:com.sec.android.app.launcher.task.recents U=0 visible=true visibleRequested=true mode=freeform translucent=false sz=1}
    mBounds=Rect(402, 54 - 1170, 790) ... mWindowingMode=freeform mActivityType=recents

logcat:
  ActivityTaskManager: TaskLaunchParamsModifier: phase=3 task=Task{6eb5708 #5413 type=recents ...} display-id=137 task-display-area-windowing-mode=5 ... inherit-from-task=freeform inherit-bounds=Rect(402, 54 - 1170, 790)
  E ShellDesktopMode: DesktopTaskChangeListener: A seemingly 'desktop' task launched outside a desk, will not add it to the repository. This is illegal state, please file a bug.
```

Dismissal attempts on the live DeX display (`id=138`, `Task #5418`):

- **Tap multitask button again** (`52, 872`), **`KEYCODE_BACK` (`4`)** (also what `scrcpy` sends on right-click), and **taskbar Back** (`155, 872`): HoneySpace runs `DesktopTasksController.activateDesk`, which shifts focus to `SecondaryLauncher` and bounces straight back to `RecentsActivity` 1 ms later; the top bar vanishes and the card stays stuck on screen (`Task #5418` remains `hidden=0`).
- **Tap empty desktop** (`1300, 400`, outside `Rect(402, 54 - 1170, 790)`), **`KEYCODE_HOME` (`3`)**, and **taskbar Home** (`104, 872`): focus moves to `SecondaryLauncher`, but `RecentsActivity` is never hidden, paused, or stopped (`HoneySpace.OverviewEventHandler: isOverviewResumed[138]=true`, SurfaceFlinger keeps `Task #5418` visible).
- **`KEYCODE_ESCAPE` (`111`)**: no effect; focus stays on `RecentsActivity`.
- **Open another app** (`com.android.settings/.Settings` on display `138`): the only action that triggers `ActivityRecord.makeInvisible`, `RecentsActivity.onPause()` / `onStop()`, and SurfaceFlinger hiding `Task #5418` (`hidden 0 -> 1`).

**Outcome:** Android 17 / One UI 9 `ShellDesktopMode` + HoneySpace bug on desktop-first virtual displays, not a `bin/dextro` flag bug. I leave `bin/dextro` unchanged because `--vd-desktop-mode` is required for freeform desktop windowing (ADR-013); **workaround:** open or tap another app to dismiss the switcher.
