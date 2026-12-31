# Wi-Fi measurements — mode × quality

Measured on 2026-12-31 over the Wi-Fi ADB link, because USB-C still does not
enumerate the phone on this laptop. Every run goes through the wrapper, not raw
`scrcpy`, so what I measure is exactly what Dextro launches.

## Method

- Command per run: `python3 bin/dextro --transport wifi --mode <mode> --quality <quality>`
- 12 seconds per run, then `SIGTERM` to the wrapper; `flatpak kill com.genymobile.scrcpy`
  after each run confirmed nothing was left behind (`error: com.genymobile.scrcpy is not running`).
- Logs captured through a pseudo-terminal so `scrcpy`'s stdout is line-buffered
  instead of lost in a block buffer when the process is stopped.
- The phone address in `dextro.local.toml` moved from `192.168.1.50:5555` to
  `192.168.1.50:5555` on the first run, when the wrapper reconnected over mDNS
  and saved the live port. All six runs used `192.168.1.50:5555`.

## Results

| mode | quality | video / fps | argv (from `--print-cmd`) | decode + texture | WARN / ERROR | frames rendered / dropped |
|---|---|---|---|---|---|---|
| mirror | fast | h265 16M / 30 | `flatpak run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=16M --max-fps=30 --no-audio -s 192.168.1.50:5555` | `Video decoding: vaapi`, `Texture (VA-API): 1080x2340` | 1 WARN: window icon unsupported on this compositor | not printed |
| mirror | balanced | h265 40M / 60 | `flatpak run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=40M --max-fps=60 --no-audio -s 192.168.1.50:5555` | `Video decoding: vaapi`, `Texture (VA-API): 1080x2340` | same 1 WARN | not printed |
| mirror | sharp | h265 80M / 60 | `flatpak run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=80M --max-fps=60 --no-audio -s 192.168.1.50:5555` | `Video decoding: vaapi`, `Texture (VA-API): 1080x2340` | same 1 WARN | not printed |
| dex | fast | h265 16M / 30 | `flatpak run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=16M --max-fps=30 --no-audio --new-display=1440x900/240 -s 192.168.1.50:5555` | `New display: 1440x900/240 (id=39)`; decoder/texture lines not seen (see below) | same 1 WARN | not printed |
| dex | balanced | h265 40M / 60 | `flatpak run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=40M --max-fps=60 --no-audio --new-display=1440x900/240 -s 192.168.1.50:5555` | `New display: 1440x900/240 (id=40)`; same caveat | same 1 WARN | not printed |
| dex | sharp | h265 80M / 60 | `flatpak run com.genymobile.scrcpy --video-codec=h265 --video-bit-rate=80M --max-fps=60 --no-audio --new-display=1440x900/240 -s 192.168.1.50:5555` | `New display: 1440x900/240 (id=41)`; same caveat | same 1 WARN | not printed |

Full log of a mirror run (identical except the argv values for the other runs):

```
scrcpy 5.2 <https://github.com/Genymobile/scrcpy>
INFO: ADB device found:
INFO:     --> (tcpip)  192.168.1.50:5555             device  SM_S938B
INFO:         (tcpip)  adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp            device  SM_S938B
/app/extra/scrcpy/scrcpy-server: 1 file pushed, 0 skipped. 110.3 MB/s (734678 bytes in 0.006s)
[server] INFO: Device: [samsung] samsung SM-S938B (Android 17)
INFO: Renderer: opengl
INFO: OpenGL version: 4.6 (Compatibility Profile) Mesa 26.2.8
INFO: Trilinear filtering enabled
INFO: Trilinear filtering disabled for VA-API frames
INFO: Interop: vaapi
WARN: Could not set window icon: wayland: cannot set icon; required xdg_toplevel_icon_v1 protocol not supported
INFO: Video decoding: vaapi
INFO: Texture (VA-API): 1080x2340
```

Full log of a dex run:

```
/app/extra/scrcpy/scrcpy-server: 1 file pushed, 0 skipped. 475.8 MB/s (734678 bytes in 0.001s)
[server] INFO: Device: [samsung] samsung SM-S938B (Android 17)
[server] INFO: New display: 1440x900/240 (id=39)
WARN: Could not set window icon: wayland: cannot set icon; required xdg_toplevel_icon_v1 protocol not supported
```

## What the numbers say

- **Decode is hardware** in mirror mode: `Video decoding: vaapi` on all three
  profiles, texture 1080x2340 (the phone's native panel). Nothing fell back to
  software decode.
- **DeX starts** on all three profiles: `New display: 1440x900/240` with a fresh
  display id each time, so `--new-display` works over Wi-Fi at every bitrate.
- **No frame counter**: scrcpy 5.2 does not print rendered/dropped frames when
  it is stopped with `SIGTERM`, and the wrapper kills the child on exit, so
  there are no fps-of-rendering numbers in these logs. Only the requested
  `--max-fps` is visible in the argv.
- **Only WARN** in all six runs is the Wayland window-icon protocol notice; it
  is cosmetic and not related to decoding or transport.
- **Dex log is quieter than mirror log**: in `mode = dex` the wrapper pipes
  scrcpy's stdout/stderr and forwards it, so scrcpy's C stdio is block-buffered
  and the startup `INFO:` lines (renderer, vaapi, texture) stay in the buffer
  and are lost when the process is terminated. `[server]` lines and `WARN` arrive
  because they go to stderr. Raised for the audit; not changed here.

## Default quality

I keep `quality = "sharp"` in `dextro.toml`. The logs do not differ between
the three profiles — same VA-API decode, same startup, same single cosmetic
WARN — and there are no frame-drop numbers to argue for a cheaper profile.
`sharp` gives the 80 Mbit/s / 60 fps headroom I want for a desk session, so
the default stays as it is; this file records the reason.