# USB bring-up on the ThinkPad X1 Carbon 6th (20KH, BIOS N23ET93W)

What it took to make the S25 Ultra enumerate over USB-C on this machine. Written
down because every one of these was a full stop.

## What was actually broken

1. Kernel could not allocate PCIe windows for the Thunderbolt controller on hotplug
   (`bridge window ... can't assign; no space`), so the Alpine Ridge xHCI never
   registered: `pci=realloc` fixes it.
2. Thunderbolt root ports auto-suspended with nothing plugged in and never got
   their resources back: `pcie_port_pm=off` fixes it.
3. BIOS Thunderbolt Security Level was `DisplayPort only` (`domain0/security` =
   `dponly`) — no USB or PCIe tunneling at all. Set Security Level = No Security
   in BIOS; the file is read-only for the OS.
4. Thunderbolt BIOS Assist Mode: left Disabled. With items 1–3 in place the
   Linux `thunderbolt` driver binds the NHI (`07:00.0`) and the port works.
5. Flatpak `scrcpy` could not see the USB serial even with adb running: the
   sandbox needs `flatpak override --user --device=all com.genymobile.scrcpy`.
   (Wi-Fi serials worked without it.)
6. Phone side: with Auto Blocker on and/or the phone's USB gadget in a stale
   state, the phone only offered PD/charging — the "USB connection" menu on the
   phone was greyed out. Turning Auto Blocker off and rebooting the phone brought
   the MTP/adb device back. The phone only enumerated right after that reboot.
   Thunderbolt BIOS Assist Mode turned out not to matter (Enabled worked too);
   the Security Level = No Security is the setting that does.
7. `ucsi_acpi` on this machine is flaky (`possible UCSI driver bug 4`, role swap
   writes return EINVAL, typec port numbering moves). Do not trust the typec
   `port0`/`port1` naming for physical ports; identify a port by what appears in
   `lsusb` instead.

## Persistent vs temporary

- Persistent: kargs via `rpm-ostree kargs` (`pci=realloc`, `pcie_port_pm=off`),
  BIOS settings, and the Flatpak override (stored in `~/.local/share/flatpak/overrides`).
- Temporary (lost on reboot): `power/control=on` writes on `3b:00.0` / `06:*` /
  `07:00.0`, `ucsi_acpi` and `xhci_hcd` rebinds. Not needed once the kargs are in.

## Verified commands

```
lsusb | grep 04e8      -> 04e8:6860 Samsung Electronics ... (MTP mode)
adb devices -l         -> R5GX4K1AB2CD    device usb:1-4 ...
bin/dextro --transport usb --mode dex    -> [server] INFO: New display: 1440x900/240 (id=6)
bin/dextro --transport usb --mode mirror -> window opens, no error
```

The link runs at `speed=480` (read from `/sys/bus/usb/devices/1-4/speed` and
`lsusb -t`), i.e. USB 2.0 high speed, even though the cables are sold as 100 W
USB-C: the watt rating says nothing about data lanes, and both the Samsung box
cable and the Ugreen 100 W cable are USB 2.0 data cables. USB-C does not imply
USB 3. 80 Mbit/s of H.265 is well inside USB 2.0, so latency is unaffected; a
USB-3 data cable would read `5000` in `.../speed`.
