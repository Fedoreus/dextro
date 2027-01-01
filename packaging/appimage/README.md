# Dextro AppImage

This folder holds the AppImage recipe (`AppRun`, `dextro.desktop`, `dextro.svg`,
and `build-appimage.sh`) built around `appimagetool`.

## What it bundles — and what it does not

The AppImage packages only the Dextro wrapper (`bin/dextro`, `bin/dextro-watch`,
and `dextro.toml`). `AppRun` checks for host `adb` and `flatpak`, then execs
`bin/dextro` directly.

It does **not** bundle:

- `scrcpy` (expects `com.genymobile.scrcpy` installed via Flatpak with
  `flatpak override --user --device=all com.genymobile.scrcpy`)
- `adb`
- `zenity`
- `python3`

## How to build

If `appimagetool` is not installed on `PATH`, I fetch the official x86_64
AppImage into `~/.local/share/dextro-tools/` (no root or FUSE required):

```bash
mkdir -p ~/.local/share/dextro-tools
curl -fsSL -o ~/.local/share/dextro-tools/appimagetool-x86_64.AppImage \
  https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x ~/.local/share/dextro-tools/appimagetool-x86_64.AppImage
./packaging/appimage/build-appimage.sh
```

`build-appimage.sh` checks `APPIMAGETOOL`, then `PATH`, then
`~/.local/share/dextro-tools/appimagetool-${ARCH}.AppImage`, and passes
`--appimage-extract-and-run` when invoking an `.AppImage` tool binary.

Once both the tarball (`./packaging/build-tarball.sh`) and the AppImage are in
`dist/`, I generate `dist/SHA256SUMS` from the repo root:

```bash
./packaging/build-checksums.sh
```

To run without FUSE:

```bash
./dist/Dextro-<version>-x86_64.AppImage --appimage-extract-and-run --status
```

## Build status

Built and smoke-tested on this machine with `appimagetool` continuous build
(git `11d54c9`, build 370) via `--appimage-extract-and-run`:

- Artifact: `dist/Dextro-v0.1.0-12-ge605924-x86_64.AppImage`
- Size: `961016` bytes (~938 KiB)
- SHA-256: `bb18938b1adf455ec417208f69b12f1ce0f5e09d99128931a7e23560438a6328`
- Smoke test: `--appimage-extract-and-run --help` and
  `--appimage-extract-and-run --status` both exited `0` (`--status` reported
  the connected Galaxy S25 Ultra).

Known packaging warnings during build: `appimagetool` warns that `.DirIcon`
expects a PNG (`dextro.png`, not `dextro.svg`) and that AppStream metadata
(`usr/share/metainfo/dextro.appdata.xml`) is not present yet.
