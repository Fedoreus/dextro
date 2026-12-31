# Why Dextro is not packaged as a Flatpak yet

## Why a nested Flatpak scrcpy does not work

Dextro calls `flatpak run com.genymobile.scrcpy`. A Flatpak app runs inside a
bubblewrap sandbox and cannot invoke another Flatpak through the host `flatpak`
CLI. The only way around that is granting `--talk-name=org.freedesktop.Flatpak`
and running `flatpak-spawn --host`, which breaks the sandbox boundary and is
rejected for normal distribution (including Flathub).

## What a native Flatpak manifest would need

To ship Dextro as a real, self-contained Flatpak, the manifest would have to
bundle every dependency inside the same sandbox instead of calling the existing
`com.genymobile.scrcpy` app:

- `scrcpy` client (Meson build, SDL2, FFmpeg with VA-API, libusb) plus the
  matching `scrcpy-server` JAR;
- `adb` (`android-tools`);
- `bin/dextro`, `bin/dextro-watch`, and `dextro.toml`;
- permissions for USB and display: `--device=all`, `--socket=wayland`,
  `--share=network`, and a dialog helper (portal or bundled GTK/zenity);
- a separate host-side systemd user unit if I still want plug-in detection
  while no Dextro window is open.

## Status on this machine

I did **not** write or build a Flatpak manifest here. Although `flatpak-builder`
1.4.12 is present on this image, maintaining a duplicate `scrcpy` + `adb`
Flatpak build is out of scope while `com.genymobile.scrcpy` already works on the
host and the tarball installer solves deployment in a few lines of bash.
