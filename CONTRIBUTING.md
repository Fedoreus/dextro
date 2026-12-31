# Contributing to Dextro

## What this is

Dextro puts a Galaxy S25 Ultra's DeX desktop (or a plain mirror) on a Linux monitor over USB, with Wi-Fi as a fallback. It is a small wrapper around `scrcpy`; a tiny settings surface matters more than features.

## Layout

```
dextro/
  README.md            project intro
  CONTRIBUTING.md      this file
  ROADMAP.md           phases and definition of done
  dextro.toml          example settings
  docs/                decisions, measurements, USB bring-up, guide
  bin/                 the wrapper (dextro) and the plug-in watcher
  systemd/             systemd --user unit for the plug-in dialog
  udev/                udev rule for Samsung vendor id 04e8 (optional)
  packaging/           tar.gz installer, AppImage recipe, Flatpak notes
  tests/               unittest suite (stub binaries, no phone needed)
  LICENSE              MIT
  NOTICE               third-party attributions
```

## Conventions

- **Language:** every file in this repo — code, comments, commit messages, docs, issues — is written in English.
- **Voice:** one voice, the project developer, first person singular ("I", "my"). No "we".
- **Commits:** `<area>: <imperative summary>` (e.g. `wrapper: derive scrcpy flags from quality profile`).
- **Scope:** everything lives under this folder.
- **Settings surface:** three user-facing choices (`mode`, `transport`, `quality`) plus `audio`. Do not add raw scrcpy flags to the config; map them inside the wrapper.
- **Licensing:** LinDEX is MIT — keep its copyright header in every borrowed file and keep `NOTICE` current. `scrcpy` is used as a CLI dependency, not vendored.

## Environment

- OS: Bluefin 45 (Silverblue), GNOME on Wayland.
- GPU: Intel UHD 620 (Kaby Lake-R) — VA-API H.264/H.265 decode.
- `adb`, `zenity`, `flatpak`, `rpm-ostree`, `toolbox` are installed; `scrcpy` comes from Flatpak `com.genymobile.scrcpy` (needs `flatpak override --user --device=all com.genymobile.scrcpy` to see USB serials); `cargo`/`uv` are not installed.

## Commands

```bash
python3 -m unittest discover -s tests    # stub-based test suite
python3 -m py_compile bin/dextro bin/dextro-watch
bin/dextro --status
bin/dextro --print-cmd --transport usb --mode dex
flatpak run com.genymobile.scrcpy --version
```

## Definition of done for a change

1. `py_compile` clean, tests green.
2. The real phone is exercised, or the change is labelled "not hardware-tested".
3. `ROADMAP.md` checkbox updated, and a decision recorded in `docs/decisions.md` if a default changed.
4. Commit in the repo, message in English, imperative.
