# Wireless DeX Feasibility (Miracast Sink, No USB Debugging)

Can my Galaxy S25 Ultra (SM-S938B, Android 17 / One UI 90000) cast Wireless DeX straight to this Bluefin 45 laptop without Developer options or ADB?

## 1. Host capability (measured)

- **Wi-Fi hardware:** Intel Wireless 8265/8275 (`02:00.0`), driver `iwlwifi`, firmware `8265-36.ucode`, kernel `7.3.9-300.fc45.x86_64`.
- **P2P support (`iw list`):** supports `P2P-client`, `P2P-GO`, `P2P-device`, and `#{ managed } <= 1, #{ P2P-client, P2P-GO } <= 1, #{ P2P-device } <= 1, total <= 3, #channels <= 2`. No out-of-tree kernel modules are needed.
- **Current radio & services (`iw dev`, `nmcli dev status`):** `wlp2s0` is connected to my home Wi-Fi (`Phung_Tran`, ch 7) and `enp0s31f6` is `unavailable` (no Ethernet fallback). `p2p-dev-wlp2s0` exists (`disconnected`). `NetworkManager` 1.58.1 and `wpa_supplicant` 2.12.1 (with P2P compiled in) are active.
- **Sink packages:** `miracle-sinkctl` / `miracle-wifid` are not installed. `rpm-ostree search miraclecast` and `dnf search miraclecast` return no matches; Flathub only has `org.gnome.NetworkDisplays` 0.99.0, which is a Miracast **source**, not a sink.

## 2. Phone Wireless DeX exposure (measured over USB ADB)

- Wireless DeX is exposed natively: `settings list global` shows `wireless_dex_scan_device`, `wireless_dex_last_wireless_connection_type`, `wireless_dex_remembered_device_address_list`, `wireless_dex_uuid_tv`, and `wifi_display_on`; `dumpsys display` reports `WifiDisplayAdapter` with `featureState=2`.
- Quick Settings exposes dedicated **Wireless DeX** (`DesktopModeTile`) and **Smart View** (`SmartMirroringTile`, `com.samsung.android.smartmirroring`) tiles. Tapping Wireless DeX scans for Miracast/WFD sinks over Wi-Fi Direct — **no USB debugging or Developer options are required** once a compliant sink answers.

## 3. Existing Linux sinks

- **DexOnLinux:** wraps Miraclecast only to trigger a DeX display, then streams video and input via `scrcpy` over **ADB** — it still needs USB debugging, root, and stopping NetworkManager.
- **Miraclecast** (`albfan/miraclecast`): LGPL, no tagged releases, H.264-only GStreamer decode, needs root and its own `wpa_supplicant` P2P control (typically stopping NetworkManager and dropping Wi-Fi). Samsung P2P handshakes are reported, but actual Wireless DeX video on the sink is unproven.
- **lincast / smartview-sink:** new Rust Miracast sinks (H.264, optional VA-API). `lincast` works for Motorola mirroring on Fedora + Intel, still takes the Wi-Fi radio, and has no confirmed Samsung Wireless DeX report.
- **Latency:** no primary-source Wireless DeX Linux-sink numbers exist; Miracast sinks generally trail USB `scrcpy` (documented 35–70 ms) and lose H.265.

## 4. Verdict for this machine

**Feasible with extra installs/builds for Miracast mirroring; unproven and high-cost for Wireless DeX.** Hardware and kernel support P2P, so it is not impossible, but I am keeping ADB/USB as the default (see also [feasibility-cast-sink.md](feasibility-cast-sink.md)):

- **Install path on Bluefin 45 (Silverblue):** Fedora has no `miraclecast` RPM, so `rpm-ostree install miraclecast` is unavailable. To test without layering build toolchains, build Miraclecast inside a privileged `distrobox` (`--net=host --privileged`) with `meson`, `wpa_supplicant`, and GStreamer H.264 plugins (or layer `gstreamer1-plugins-*` + build deps via `rpm-ostree install` and reboot), then release `p2p-dev-wlp2s0` (`nmcli device set p2p-dev-wlp2s0 managed no`) — or stop `NetworkManager` + `wpa_supplicant`, which cuts my only network connection.
- **Cheaper no-debug alternatives:**
  - `scrcpy --no-adb`: **does not exist.** `scrcpy --otg` avoids ADB for USB keyboard/mouse HID only, with no screen mirroring.
  - Wi-Fi `adb connect` / Wireless debugging: drops the cable after one-time pairing and works today, but **still requires Developer options**.

## 5. Sketch for `transport = "wireless"` (not implemented)

If a container spike proves Samsung's Wireless DeX tile renders video on a Linux sink:

1. Allow `transport = "wireless"` in `bin/dextro` alongside `"usb"` and `"wifi"`, bypassing `adb` and `scrcpy`.
2. Build the sink command in one wrapper function (`build_wireless_cmd`), running the sink via `pkexec` (or a privileged container helper) and mapping `quality` (`fast`/`balanced`/`sharp`) to advertised WFD ceilings (`720p30`/`1080p30`/`1080p60`).
3. Ignore `mode` with a log note (the phone's Wireless DeX vs Smart View tile chooses DeX vs mirror) and trap `EXIT`/`INT`/`TERM` to restore `p2p-dev-wlp2s0` / `NetworkManager`.
