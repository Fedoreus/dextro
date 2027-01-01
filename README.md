# Dextro

I built Dextro so my Galaxy S25 Ultra can drive a desktop session on my Linux monitor: plug the phone in over USB-C, pick a mode in one small dialog, and the phone's DeX desktop (or a plain mirror) shows up on the screen.

Dextro is a thin wrapper around `scrcpy`. I keep the knobs to three choices — mode, transport and quality — and derive the rest of the `scrcpy` flags myself, because remembering and combining a dozen flags is the part I never want to do again.

## Status

Pre-alpha. Registry: phases in [plan.md](plan.md). Decisions in [docs/decisions.md](docs/decisions.md).

## What it gives me

- USB-C first, because it is the fastest path and latency is what I care about most.
- No audio by default — the S25's speakers sound better than my desk speakers.
- Three settings that matter: `mode` (`dex` / `mirror`), `transport` (`usb` / `wifi`), `quality` (`fast` / `balanced` / `sharp`).
- A Wi-Fi fallback (`transport = "wifi"`) for when no cable is at hand.
- A dialog that appears when the phone is plugged in: charge & transfer data, DeX, or mirror.
- Automatic fallback: if DeX does not start, I get the mirror instead of an error.

## Configuration

```toml
# dextro.toml
mode = "dex"          # "dex" | "mirror"
transport = "usb"     # "usb" | "wifi"
quality = "sharp"     # "fast" | "balanced" | "sharp"
audio = false
```

Everything the wrapper derives from those values is documented in [docs/decisions.md](docs/decisions.md) (ADR-005). For every config key, file path, and CLI override, see [docs/CONFIG.md](docs/CONFIG.md).

## Requirements

- Fedora Silverblue / Bluefin, GNOME on Wayland (that is my machine: Intel UHD 620, VA-API).
- `adb` (present on my image).
- `scrcpy` 5.x from Flatpak (`com.genymobile.scrcpy`).
- `zenity` for the plug-in dialog.
- USB debugging enabled on the phone, and the RSA prompt accepted once.

## Verify your download

I publish a `SHA256SUMS` file alongside the tarball and AppImage on each GitHub release page. Download `SHA256SUMS` into the same folder as the asset and check it before running anything:

```bash
# Linux (add --ignore-missing if you only downloaded one asset)
sha256sum -c SHA256SUMS

# macOS
shasum -a 256 -c SHA256SUMS
```

On Windows (PowerShell), compare the hash against the matching line in `SHA256SUMS`:

```powershell
Get-FileHash <file> -Algorithm SHA256
```

## Credits

Dextro borrows the DeX-on-a-virtual-display approach from [BeetleBot/LinDEX](https://github.com/BeetleBot/LinDEX) (MIT). See [NOTICE](NOTICE).
