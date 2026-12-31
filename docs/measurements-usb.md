# USB measurements — first pass

One 30-second run over the USB link (serial R5GX4K1AB2CD), DeX mode, `sharp`
profile, captured through a pty so `--print-fps` lines are not block-buffered:

```
flatpak run com.genymobile.scrcpy --no-audio --video-codec=h265 \
  --video-bit-rate=80M --max-fps=60 --new-display=1440x900/240 --print-fps -s <serial>
```

`--print-fps` reported: `12, 12, 1, 7, 4, 1, 10, 0, 0, 0 ...` fps.

That is not the decode ceiling: scrcpy only encodes frames when the surface
changes, and an idle DeX desktop changes almost nothing, so the counter drops to
zero as soon as the screen is still. A meaningful number needs motion on the
phone (a video playing or a drag on the DeX desktop) during the run.

Still owed: a run with motion on screen, `dropped frames` (scrcpy prints the
summary only on a clean exit, not on SIGTERM), and the same run over Wi-Fi for
comparison. VA-API decode was confirmed earlier (`Video decoding: vaapi`).
