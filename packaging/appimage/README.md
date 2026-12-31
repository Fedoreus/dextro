# Dextro AppImage (skeleton)

This folder holds a minimal AppImage recipe (`AppRun`, `dextro.desktop`,
`dextro.svg`, and `build-appimage.sh`) built around `appimagetool`.

## What it bundles — and what it does not

The AppImage packages only the Dextro wrapper (`bin/dextro`, `bin/dextro-watch`,
and `dextro.toml`). `AppRun` execs `bin/dextro` directly.

It does **not** bundle `scrcpy`, `adb`, `python3`, or `zenity`. Those must be
present on the host (`com.genymobile.scrcpy` installed in Flatpak with
`flatpak override --user --device=all com.genymobile.scrcpy`, plus host `adb`).

## Build status

**Not built on this machine.** `appimagetool` is not installed here
(`which appimagetool` returns nothing), so this recipe is an untested skeleton
until I build it on a host that has `appimagetool`.

```bash
./packaging/appimage/build-appimage.sh
```
