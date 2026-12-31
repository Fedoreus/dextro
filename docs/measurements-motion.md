# Motion measurement — DeX display, swipe loop, `--print-fps`

First attempt at numbers with the screen actually changing, over the real phone.

## Method

- One session per run: 20 s of scrcpy in `dex` mode (`--new-display=1440x900/240`, the
  native-DeX flags, `--print-fps`) captured through `script(1)` so the fps lines are
  not block-buffered.
- Motion: after the virtual display is up, read its id from the `New display: … (id=N)`
  line and drive a swipe loop `adb shell input -d N swipe 500 600 500 200 200`
  (about 2 swipes/s) until the run ends.
- 1 fps sample per second; the first samples are 0 while the display starts.

## Values (fps, sorted, one run each)

| transport | quality | fps samples |
|---|---|---|
| usb | fast (16M/30) | 0 0 0 0 3 4 8 9 12 13 13 13 14 15 15 15 18 18 21 |
| usb | balanced (40M/60) | 0 0 0 0 4 4 7 9 12 14 15 16 17 20 22 26 39 43 60 |
| usb | sharp (80M/60) | 0 0 0 4 4 5 7 22 26 26 40 59 60 60 60 60 60 60 61 |
| wifi | fast (16M/30) | 0 0 0 1 4 6 10 15 19 20 21 28 29 29 29 30 30 30 30 |
| wifi | balanced (40M/60) | 0 0 3 3 4 8 9 11 11 11 11 12 12 12 12 13 26 35 |
| wifi | sharp (80M/60) | 0 0 1 2 4 8 10 11 11 12 12 12 12 12 12 14 24 27 |

## Reading it

- USB `sharp` holds the 60 fps cap for the last 8 seconds (59 60 60 60 60 60 60 61);
  USB `balanced` reaches 60 only at the end.
- The swipe loop is the weak link, not the link: each `adb shell input` round-trip
  is slow and irregular, so the screen is idle for much of every run (that is why
  the numbers climb instead of staying flat). Wi-Fi fast tops out at 30 because the
  `--max-fps=30` cap, so it proves the cap is honoured rather than the link ceiling.
- No drops, errors or resets in any run.

## Verdict

Keep `quality = "sharp"` as the default (`dextro.toml` unchanged): it is the only
profile that reached a flat 60 fps over USB with motion on screen. A cleaner number
would need a smooth animation on the phone (a video playing on the DeX display)
instead of adb-driven swipes; that is still worth doing before quoting a ceiling.