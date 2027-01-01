#!/usr/bin/env python3
"""Stubbed tests for bin/dextro and bin/dextro-watch (no real phone, scrcpy, or zenity)."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import tomllib
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

ADB_STUB = r'''#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
cfg = json.load(open(os.environ["FAKE_CFG"]))
log = os.environ["FAKE_LOG"]

def note(kind, **kw):
    with open(log, "a") as fh:
        fh.write(json.dumps(dict(kind=kind, **kw)) + "\n")

def bump(name):
    p = os.path.join(os.environ["FAKE_DIR"], name)
    n = int(open(p).read()) if os.path.exists(p) else 0
    open(p, "w").write(str(n + 1))
    return n

def out(data):
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()

if args[:1] == ["track-devices"]:
    for step in cfg.get("track", []):
        if step[0] == "sleep":
            time.sleep(step[1])
        elif step[0] in ("frame", "frame_split"):
            lines = []
            for item in step[1]:
                if isinstance(item, list):
                    lines.append(f"{item[0]}\t{item[1]}\n")
                else:
                    lines.append(f"{item}\tdevice\n")
            payload = "".join(lines).encode()
            header = b"%04x" % len(payload)
            if step[0] == "frame_split":
                out(header[:2]); time.sleep(0.2); out(header[2:])
                time.sleep(0.2); out(payload[:3]); time.sleep(0.2); out(payload[3:])
            else:
                out(header + payload)
    sys.exit(0)
elif args[:2] == ["devices", "-l"]:
    print("List of devices attached")
    for row in cfg.get("devices", []):
        serial, state = row[0], row[1]
        extra = row[2] if len(row) > 2 else "product:x model:y"
        print(f"{serial}\t{state}\t{extra}")
elif args[:2] == ["mdns", "services"]:
    print("List of discovered mdns services")
    for line in cfg.get("mdns", []):
        print(line)
elif args[:1] == ["connect"]:
    print("failed to connect to " + args[1])
elif "shell" in args and "ro.build.version.sdk" in " ".join(args[args.index("shell") + 1:]):
    shell_cmd = " ".join(args[args.index("shell") + 1:])
    note("adb_getprop_sdk", argv=args)
    if cfg.get("sdk_fail"):
        sys.exit(1)
    sdk_val = cfg.get("sdk", 37)
    if sdk_val is not None:
        print(sdk_val)
    if "dumpsys power" in shell_cmd:
        print(f"  mWakefulness={cfg.get('wakefulness', 'Awake')}")
    if "dumpsys window" in shell_cmd:
        dream = "true" if cfg.get("dreaming_lockscreen") else "false"
        print(f"    mDreamingLockscreen={dream} mShowingDream=false")
elif "getprop" in args:
    idx = args.index("getprop")
    prop = args[idx + 1] if idx + 1 < len(args) else ""
    if prop == "ro.build.version.sdk":
        note("adb_getprop_sdk", argv=args)
        if cfg.get("sdk_fail"):
            sys.exit(1)
        print(cfg.get("sdk", 37))
    elif prop == "ro.product.model":
        if cfg.get("model_fail"):
            sys.exit(1)
        serial_arg = args[args.index("-s") + 1] if "-s" in args else ""
        model = cfg.get("model", "SM-S938B")
        if isinstance(model, dict):
            print(model.get(serial_arg, "SM-S938B"))
        else:
            print(model)
    else:
        n = bump("getprop")
        if n < cfg.get("getprop_fail_first", 0):
            sys.exit(1)
        serial_arg = args[args.index("-s") + 1] if "-s" in args else ""
        serialno = cfg.get("serialno", "PHONE1")
        if isinstance(serialno, dict):
            print(serialno.get(serial_arg, serial_arg))
        else:
            print(serialno)
'''

FLATPAK_STUB = r'''#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
cfg = json.load(open(os.environ["FAKE_CFG"]))
log = os.environ["FAKE_LOG"]
with open(log, "a") as fh:
    fh.write(json.dumps({"kind": "flatpak", "argv": args}) + "\n")
if args[:2] == ["info", "--show-permissions"]:
    rc = cfg.get("flatpak_permissions_rc", 0)
    if rc != 0:
        sys.exit(rc)
    perms = cfg.get("flatpak_permissions")
    if perms is None:
        perms = (
            "[Context]\n"
            "shared=ipc;network;\n"
            "sockets=fallback-x11;pulseaudio;wayland;\n"
            "devices=all;\n"
            "persistent=.android;\n"
        )
    sys.stdout.write(perms)
    sys.stdout.flush()
    sys.exit(0)
if args[:1] == ["run"]:
    p = os.path.join(os.environ["FAKE_DIR"], "runs")
    n = int(open(p).read()) if os.path.exists(p) else 0
    open(p, "w").write(str(n + 1))
    scen = cfg["scrcpy"]
    step = scen[min(n, len(scen) - 1)]
    sys.stdout.write(step.get("out", ""))
    sys.stdout.flush()
    for item in step.get("lines", []):
        delay, text = item[0], item[1]
        stream = sys.stderr if len(item) > 2 and item[2] == "stderr" else sys.stdout
        if delay:
            time.sleep(delay)
        stream.write(text)
        stream.flush()
    time.sleep(step.get("sleep", 0))
    sys.exit(step.get("rc", 0))
'''

ZENITY_STUB = r'''#!/usr/bin/env python3
import json, os, signal, sys, time
cfg = json.load(open(os.environ["FAKE_CFG"]))
with open(os.environ["FAKE_LOG"], "a") as fh:
    fh.write(json.dumps({"kind": "zenity", "argv": sys.argv[1:]}) + "\n")
time.sleep(cfg.get("zenity_delay", 0))
raw = cfg.get("zenity", "cancel")
if isinstance(raw, list):
    p = os.path.join(os.environ["FAKE_DIR"], "zenity_calls")
    n = int(open(p).read()) if os.path.exists(p) else 0
    open(p, "w").write(str(n + 1))
    mode = raw[min(n, len(raw) - 1)]
else:
    mode = raw
if mode == "kill":
    os.kill(os.getpid(), signal.SIGKILL)
if mode == "cancel":
    sys.exit(1)
print(mode)
'''

DEXTRO_STUB = r'''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["FAKE_LOG"], "a") as fh:
    fh.write(json.dumps({"kind": "dextro", "argv": sys.argv[1:]}) + "\n")
'''

RUNNER = r'''
import importlib.machinery, importlib.util, sys
path, window = sys.argv[1], float(sys.argv[2])
loader = importlib.machinery.SourceFileLoader("dextro_mod", path)
spec = importlib.util.spec_from_loader("dextro_mod", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)
mod.DEX_FAIL_WINDOW_SECS = window
sys.exit(mod.main(sys.argv[3:]))
'''

ADAPT_RUNNER = r'''
import importlib.machinery, importlib.util, json, sys
path, overrides = sys.argv[1], json.loads(sys.argv[2])
loader = importlib.machinery.SourceFileLoader("dextro_mod", path)
spec = importlib.util.spec_from_loader("dextro_mod", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)
for name, value in overrides.items():
    setattr(mod, name, value)
sys.exit(mod.main(sys.argv[3:]))
'''


def write_exec(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class Sandbox:
    """A throw-away repo tree plus stub tools on PATH."""

    def __init__(self, cfg: dict | None = None) -> None:
        self.dir = Path(tempfile.mkdtemp(prefix="dextro-test-"))
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.stubs = self.dir / "stubs"
        self.stubs.mkdir()
        shutil.copy(REPO / "bin" / "dextro", self.bin / "dextro")
        shutil.copy(REPO / "bin" / "dextro-watch", self.bin / "dextro-watch")
        write_exec(self.stubs / "adb", ADB_STUB)
        write_exec(self.stubs / "flatpak", FLATPAK_STUB)
        write_exec(self.stubs / "zenity", ZENITY_STUB)
        self.log = self.dir / "events.log"
        self.log.touch()
        self.cfg_path = self.dir / "fake.json"
        self.set_cfg(cfg or {})
        self.sys_usb = self.dir / "sys_usb"
        self.sys_usb.mkdir()
        self.sys_tb = self.dir / "sys_tb"
        self.sys_tb.mkdir()
        self.sys_drm = self.dir / "sys_drm"
        self.sys_drm.mkdir()
        self.runtime_dir = self.dir / "runtime"
        self.runtime_dir.mkdir()
        self.proc_cmdline = self.dir / "cmdline"
        self.proc_cmdline.write_text("quiet\n")
        self.env = dict(
            os.environ,
            PATH=f"{self.stubs}:{os.environ['PATH']}",
            FAKE_CFG=str(self.cfg_path),
            FAKE_LOG=str(self.log),
            FAKE_DIR=str(self.dir),
            DEXTRO_SYS_USB_DEVICES=str(self.sys_usb),
            DEXTRO_SYS_THUNDERBOLT_DEVICES=str(self.sys_tb),
            DEXTRO_SYS_DRM=str(self.sys_drm),
            DEXTRO_PROC_CMDLINE=str(self.proc_cmdline),
            XDG_RUNTIME_DIR=str(self.runtime_dir),
            WAYLAND_DISPLAY="wayland-fake",
        )
        self.env.pop("APPIMAGE", None)
        self.env.pop("DEXTRO_SCREEN_ASPECT", None)

    def set_usb_speed(self, port: str, speed: str) -> None:
        port_dir = self.sys_usb / port
        port_dir.mkdir(parents=True, exist_ok=True)
        (port_dir / "speed").write_text(f"{speed}\n")

    def set_usb_vendor(self, port: str, vendor: str) -> None:
        port_dir = self.sys_usb / port
        port_dir.mkdir(parents=True, exist_ok=True)
        (port_dir / "idVendor").write_text(f"{vendor}\n")

    def set_thunderbolt_security(self, domain: str, security: str) -> None:
        domain_dir = self.sys_tb / domain
        domain_dir.mkdir(parents=True, exist_ok=True)
        (domain_dir / "security").write_text(f"{security}\n")

    def set_proc_cmdline(self, text: str) -> None:
        self.proc_cmdline.write_text(f"{text}\n")

    def set_drm_panel(self, connector: str, status: str, modes: str | None = None) -> None:
        panel_dir = self.sys_drm / connector
        panel_dir.mkdir(parents=True, exist_ok=True)
        (panel_dir / "status").write_text(f"{status}\n")
        if modes is not None:
            (panel_dir / "modes").write_text(modes)

    def set_cfg(self, cfg: dict) -> None:
        self.cfg_path.write_text(json.dumps(cfg))

    def stub_dextro(self) -> None:
        write_exec(self.bin / "dextro", DEXTRO_STUB)

    def write(self, name: str, content: str | bytes) -> None:
        mode = "wb" if isinstance(content, bytes) else "w"
        with open(self.dir / name, mode) as fh:
            fh.write(content)

    def events(self, kind: str) -> list[dict]:
        rows = [json.loads(x) for x in self.log.read_text().splitlines() if x]
        return [r for r in rows if r["kind"] == kind]

    def scrcpy_runs(self) -> list[list[str]]:
        return [e["argv"][1:] for e in self.events("flatpak") if e["argv"][:1] == ["run"]]

    def dextro(
        self,
        *args: str,
        window: float | None = None,
        timeout: float = 30,
        env_overrides: dict[str, str | None] | None = None,
    ):
        if window is None:
            cmd = [sys.executable, str(self.bin / "dextro"), *args]
        else:
            cmd = [sys.executable, "-c", RUNNER, str(self.bin / "dextro"), str(window), *args]
        run_env = dict(self.env)
        if env_overrides:
            for key, value in env_overrides.items():
                if value is None:
                    run_env.pop(key, None)
                else:
                    run_env[key] = value
        return subprocess.run(
            cmd, env=run_env, capture_output=True, text=True, timeout=timeout, cwd=self.dir
        )

    def watch(
        self,
        *args: str,
        timeout: float = 30,
        env_overrides: dict[str, str | None] | None = None,
    ):
        run_env = dict(self.env)
        if env_overrides:
            for key, value in env_overrides.items():
                if value is None:
                    run_env.pop(key, None)
                else:
                    run_env[key] = value
        return subprocess.run(
            [sys.executable, str(self.bin / "dextro-watch"), *args],
            env=run_env, capture_output=True, text=True, timeout=timeout, cwd=self.dir,
        )

    def cleanup(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)


class SandboxCase(unittest.TestCase):
    def sandbox(self, cfg: dict | None = None) -> Sandbox:
        sb = Sandbox(cfg)
        self.addCleanup(sb.cleanup)
        return sb


DEX_OK = "INFO: New display: 1440x900/240\n"


class ArgvTests(SandboxCase):
    def test_flags_for_scrcpy_5_2(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        res = sb.dextro("--print-cmd")
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout)
        self.assertEqual(argv[:3], ["flatpak", "run", "com.genymobile.scrcpy"])
        for flag in (
            "--video-codec=h265",
            "--video-bit-rate=80M",
            "--max-fps=60",
            "--no-audio",
            "--new-display=1440x900/240",
            "--stay-awake",
            "--screen-off-timeout=600",
            "--vd-desktop-mode",
            "--display-ime-policy=hide",
        ):
            self.assertIn(flag, argv)
        self.assertNotIn("-S", argv)
        self.assertNotIn("--turn-screen-off", argv)
        self.assertEqual(argv[-2:], ["-s", "R5GX4K1AB2CD"])
        self.assertFalse([a for a in argv if a.startswith("--video-bitrate")])

    def test_dex_behaviour_flags_sdk_37(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]], "sdk": 37})
        res = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn(
            "--stay-awake --screen-off-timeout=600 --vd-desktop-mode --display-ime-policy=hide",
            res.stdout,
        )
        argv = shlex.split(res.stdout)
        self.assertNotIn("-S", argv)
        self.assertNotIn("--turn-screen-off", argv)
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)

    def test_dex_omits_vd_desktop_mode_on_sdk_34(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]], "sdk": 34})
        res = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout)
        self.assertIn("--stay-awake", argv)
        self.assertIn("--screen-off-timeout=600", argv)
        self.assertIn("--display-ime-policy=hide", argv)
        self.assertNotIn("--vd-desktop-mode", argv)
        self.assertNotIn("-S", argv)
        self.assertNotIn("--turn-screen-off", argv)

    def test_dex_skips_vd_desktop_mode_when_getprop_fails(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]], "sdk_fail": True})
        res = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout)
        self.assertIn("--stay-awake", argv)
        self.assertIn("--screen-off-timeout=600", argv)
        self.assertIn("--display-ime-policy=hide", argv)
        self.assertNotIn("--vd-desktop-mode", argv)

    def test_mirror_has_no_new_display(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]], "sdk": 37})
        argv = shlex.split(sb.dextro("--print-cmd", "--mode", "mirror").stdout)
        self.assertFalse([a for a in argv if a.startswith("--new-display")])
        self.assertNotIn("--stay-awake", argv)
        self.assertNotIn("--screen-off-timeout=600", argv)
        self.assertNotIn("--vd-desktop-mode", argv)
        self.assertFalse([a for a in argv if a.startswith("--display-ime-policy")])
        self.assertNotIn("--no-vd-system-decorations", argv)
        self.assertNotIn("-S", argv)
        self.assertNotIn("--turn-screen-off", argv)
        self.assertEqual(sb.events("adb_getprop_sdk"), [])

    def test_never_passes_no_vd_system_decorations(self) -> None:
        for mode, transport, sdk in (
            ("dex", "usb", 37),
            ("dex", "usb", 34),
            ("dex", "wifi", 37),
            ("mirror", "usb", 37),
            ("mirror", "wifi", 37),
        ):
            with self.subTest(mode=mode, transport=transport, sdk=sdk):
                serial = "192.0.2.10:5555" if transport == "wifi" else "R5GX4K1AB2CD"
                sb = self.sandbox({"devices": [[serial, "device"]], "sdk": sdk})
                res = sb.dextro("--print-cmd", "--mode", mode, "--transport", transport)
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertNotIn("--no-vd-system-decorations", argv)

    def test_wifi_dex_logs_stay_awake_usb_only_note(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"], ["R5GX4K1AB2CD", "device"]],
                "scrcpy": [{"out": DEX_OK, "rc": 0}],
            }
        )

        res_print = sb.dextro("--print-cmd", "--transport", "wifi", "--mode", "dex")
        self.assertEqual(res_print.returncode, 0, res_print.stderr)
        self.assertIn("--stay-awake", shlex.split(res_print.stdout))
        self.assertIn("--screen-off-timeout=600", shlex.split(res_print.stdout))
        err_lines = [line for line in res_print.stderr.splitlines() if line.strip()]
        self.assertEqual(len(err_lines), 1, res_print.stderr)
        self.assertIn("--stay-awake is USB-only", err_lines[0])

        res_run = sb.dextro("--transport", "wifi", "--mode", "dex")
        self.assertEqual(res_run.returncode, 0, res_run.stderr)
        run_err = [line for line in res_run.stderr.splitlines() if line.strip()]
        self.assertEqual(len(run_err), 1, res_run.stderr)
        self.assertIn("--stay-awake is USB-only", run_err[0])

        res_usb = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex")
        self.assertEqual(res_usb.stderr.strip(), "")
        res_mirror = sb.dextro("--print-cmd", "--transport", "wifi", "--mode", "mirror")
        self.assertEqual(res_mirror.stderr.strip(), "")

    def test_sdk_lookup_is_cached_for_run(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]], "sdk": 37})
        code = textwrap.dedent(
            """
            import importlib.machinery, importlib.util, sys
            loader = importlib.machinery.SourceFileLoader("dextro_mod", sys.argv[1])
            spec = importlib.util.spec_from_loader("dextro_mod", loader)
            mod = importlib.util.module_from_spec(spec)
            loader.exec_module(mod)
            adb = mod.find_tool("adb")
            assert mod.get_device_sdk(adb, "R5GX4K1AB2CD") == 37
            assert mod.get_device_sdk(adb, "R5GX4K1AB2CD") == 37
            """
        )
        res = subprocess.run(
            [sys.executable, "-c", code, str(sb.bin / "dextro")],
            env=sb.env,
            capture_output=True,
            text=True,
            timeout=10,
            cwd=sb.dir,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)

    def test_no_shell_true_anywhere(self) -> None:
        for name in ("dextro", "dextro-watch"):
            text = (REPO / "bin" / name).read_text()
            self.assertNotIn("shell=True", text, name)
            self.assertNotIn("os.system", text, name)

    def test_host_is_one_argv_element(self) -> None:
        sb = self.sandbox()
        sb.write("dextro.local.toml", '[wifi]\nhost = "x; touch pwned"\n')
        res = sb.dextro("--print-cmd", "--transport", "wifi")
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout)
        self.assertEqual(argv[-2:], ["-s", "x; touch pwned:5556"])
        self.assertFalse((sb.dir / "pwned").exists())

    def test_wifi_mdns_name_serial_is_found(self) -> None:
        name = "adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp"
        sb = self.sandbox({"devices": [[name, "device"]]})
        res = sb.dextro("--print-cmd", "--transport", "wifi")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(shlex.split(res.stdout)[-2:], ["-s", name])

    def test_resolution_flag_with_dpi_overrides_without_saving(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        res = sb.dextro(
            "--print-cmd",
            "--transport",
            "usb",
            "--mode",
            "dex",
            "--resolution",
            "1920x1080@240",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout)
        self.assertIn("--new-display=1920x1080/240", argv)
        self.assertFalse((sb.dir / "dextro.local.toml").exists())

    def test_resolution_flag_without_dpi_keeps_config_dpi(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        sb.write("dextro.toml", "[display]\nwidth = 2400\nheight = 1080\ndpi = 280\n")
        res = sb.dextro("--print-cmd", "--mode", "dex", "--resolution", "1920x1080")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("--new-display=1920x1080/280", shlex.split(res.stdout))
        self.assertFalse((sb.dir / "dextro.local.toml").exists())

    def test_display_max_fps_caps_usb_dex_without_affecting_mirror_or_fast(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        sb.write("dextro.local.toml", "[display]\nmax_fps = 30\n")

        res_dex = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex", "--quality", "sharp")
        self.assertEqual(res_dex.returncode, 0, res_dex.stderr)
        self.assertIn("--max-fps=30", shlex.split(res_dex.stdout))

        res_override = sb.dextro(
            "--print-cmd", "--transport", "usb", "--mode", "dex", "--resolution", "1920x1080@240"
        )
        self.assertEqual(res_override.returncode, 0, res_override.stderr)
        argv_override = shlex.split(res_override.stdout)
        self.assertIn("--new-display=1920x1080/240", argv_override)
        self.assertIn("--max-fps=30", argv_override)

        res_mirror = sb.dextro(
            "--print-cmd", "--transport", "usb", "--mode", "mirror", "--quality", "sharp"
        )
        self.assertEqual(res_mirror.returncode, 0, res_mirror.stderr)
        self.assertIn("--max-fps=60", shlex.split(res_mirror.stdout))

        sb.write("dextro.local.toml", "[display]\nmax_fps = 60\n")
        res_fast = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex", "--quality", "fast")
        self.assertEqual(res_fast.returncode, 0, res_fast.stderr)
        self.assertIn("--max-fps=30", shlex.split(res_fast.stdout))

    def test_resolution_flag_invalid_exits_2(self) -> None:
        sb = self.sandbox()
        for bad in ("bad", "1920", "0x1080@240", "1920x0", "1920x1080@0", "1920x1080/240", "1920x1080@"):
            with self.subTest(bad=bad):
                res = sb.dextro("--print-cmd", "--resolution", bad)
                self.assertEqual(res.returncode, 2, (bad, res.stdout, res.stderr))
                self.assertNotIn("Traceback", res.stderr)
                self.assertTrue(res.stderr.startswith("dextro:"), res.stderr)

    def test_fullscreen_default_off_for_dex_and_mirror(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        for mode in ("dex", "mirror"):
            with self.subTest(mode=mode):
                res = sb.dextro("--print-cmd", "--mode", mode)
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertNotIn("-f", argv)
                self.assertNotIn("--fullscreen", argv)

    def test_fullscreen_config_and_local_precedence(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        sb.write("dextro.toml", "[display]\nfullscreen = true\n")
        for mode in ("dex", "mirror"):
            with self.subTest(case="config-true", mode=mode):
                res = sb.dextro("--print-cmd", "--mode", mode)
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertIn("-f", argv)
                self.assertEqual(argv[-2:], ["-s", "R5GX4K1AB2CD"])

        sb.write("dextro.local.toml", "[display]\nfullscreen = false\n")
        res_local_off = sb.dextro("--print-cmd", "--mode", "dex")
        self.assertEqual(res_local_off.returncode, 0, res_local_off.stderr)
        self.assertNotIn("-f", shlex.split(res_local_off.stdout))

        sb.write("dextro.toml", "[display]\nfullscreen = false\n")
        sb.write("dextro.local.toml", "[display]\nfullscreen = true\n")
        res_local_on = sb.dextro("--print-cmd", "--mode", "mirror")
        self.assertEqual(res_local_on.returncode, 0, res_local_on.stderr)
        self.assertIn("-f", shlex.split(res_local_on.stdout))

    def test_fullscreen_and_windowed_cli_overrides(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        for mode in ("dex", "mirror"):
            with self.subTest(flag="--fullscreen", mode=mode):
                res = sb.dextro("--print-cmd", "--mode", mode, "--fullscreen")
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertIn("-f", argv)
                self.assertEqual(argv[-2:], ["-s", "R5GX4K1AB2CD"])
        self.assertFalse((sb.dir / "dextro.local.toml").exists())

        local_text = "[display]\nfullscreen = true\n"
        sb.write("dextro.local.toml", local_text)
        for mode in ("dex", "mirror"):
            with self.subTest(flag="--windowed", mode=mode):
                res = sb.dextro("--print-cmd", "--mode", mode, "--windowed")
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertNotIn("-f", argv)
                self.assertNotIn("--fullscreen", argv)
        self.assertEqual((sb.dir / "dextro.local.toml").read_text(), local_text)

        both = sb.dextro("--print-cmd", "--fullscreen", "--windowed")
        self.assertEqual(both.returncode, 2)


class ConfigTests(SandboxCase):
    def run_with(self, toml: str | bytes, local: bool = False):
        sb = self.sandbox()
        sb.write("dextro.local.toml" if local else "dextro.toml", toml)
        return sb, sb.dextro("--print-cmd")

    def assert_exit2(self, toml: str | bytes, *needles: str, local: bool = False) -> None:
        _, res = self.run_with(toml, local)
        self.assertEqual(res.returncode, 2, (toml, res.stdout, res.stderr))
        self.assertNotIn("Traceback", res.stderr)
        self.assertTrue(res.stderr.startswith("dextro:"), res.stderr)
        for needle in needles:
            self.assertIn(needle, res.stderr)

    def test_missing_files_use_defaults(self) -> None:
        sb = self.sandbox()
        res = sb.dextro("--print-cmd")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("--video-bit-rate=80M", res.stdout)

    def test_local_overrides_base(self) -> None:
        sb = self.sandbox()
        sb.write("dextro.toml", 'quality = "balanced"\n[display]\nwidth = 1000\n')
        sb.write("dextro.local.toml", 'quality = "fast"\n')
        res = sb.dextro("--print-cmd")
        self.assertIn("--video-bit-rate=16M", res.stdout)
        self.assertIn("--new-display=1000x900/240", res.stdout)

    def test_bad_toml(self) -> None:
        self.assert_exit2("mode = [", "dextro.toml")
        self.assert_exit2("mode = [", "dextro.local.toml", local=True)

    def test_invalid_utf8(self) -> None:
        self.assert_exit2(b'mode = "\xff\xfe"\n', "dextro.toml")

    def test_unknown_keys(self) -> None:
        self.assert_exit2('colour = "red"\n', "colour", "dextro.toml")
        self.assert_exit2('[display]\nrefresh = 60\n', "refresh")
        self.assert_exit2('[wifi]\nip = "1.2.3.4"\n', "ip", "dextro.local.toml", local=True)
        self.assert_exit2('[dialog]\nremember = true\n', "remember", "dextro.local.toml", local=True)
        self.assert_exit2('[video]\nfps = 60\n', "video")

    def test_dialog_section_valid(self) -> None:
        sb, res = self.run_with('[dialog]\nskip = true\nlast = "mirror"\n', local=True)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_wrong_types(self) -> None:
        for toml in (
            "mode = 5\n",
            'mode = "tv"\n',
            'transport = "bluetooth"\n',
            'quality = "ultra"\n',
            'audio = "yes"\n',
            'display = "big"\n',
            '[display]\nwidth = "1440"\n',
            "[display]\ndpi = 0\n",
            "[display]\nwidth = 1440.5\n",
            "[display]\nheight = true\n",
            "[display]\nmax_fps = 0\n",
            "[display]\nmax_fps = true\n",
            '[display]\nmax_fps = "60"\n',
            '[display]\nfullscreen = "yes"\n',
            "[display]\nfullscreen = 1\n",
            'wifi = "x"\n',
            "[wifi]\nadb_port = 70000\n",
            '[wifi]\nadb_port = "5555"\n',
            "[wifi]\nhost = 12\n",
            '[wifi]\nhost = "  "\n',
            '[wifi]\nadaptive = "yes"\n',
            "[wifi]\nmax_fps = 0\n",
            "[wifi]\nmax_fps = true\n",
            "[wifi]\nbitrate = 16\n",
            '[wifi]\nbitrate = "0M"\n',
            '[wifi]\nbitrate = "fast"\n',
            'dialog = "skip"\n',
            '[dialog]\nskip = "yes"\n',
            '[dialog]\nlast = "cast"\n',
        ):
            with self.subTest(toml=toml):
                self.assert_exit2(toml)

    def test_bad_cli_value(self) -> None:
        res = self.sandbox().dextro("--mode", "tv")
        self.assertEqual(res.returncode, 2)


class FallbackTests(SandboxCase):
    def sb(self, scrcpy: list[dict]) -> Sandbox:
        return self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]], "scrcpy": scrcpy})

    def test_fails_before_new_display(self) -> None:
        sb = self.sb([{"out": "ERROR: boom\n", "rc": 1}, {"out": "mirror up\n", "rc": 0}])
        res = sb.dextro()
        runs = sb.scrcpy_runs()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(runs), 2)
        self.assertTrue(any(a.startswith("--new-display") for a in runs[0]))
        self.assertIn("--vd-desktop-mode", runs[0])
        self.assertIn("--screen-off-timeout=600", runs[0])
        self.assertIn("--display-ime-policy=hide", runs[0])
        self.assertIn("--stay-awake", runs[0])
        self.assertFalse(any(a.startswith("--new-display") for a in runs[1]))
        self.assertNotIn("--stay-awake", runs[1])
        self.assertNotIn("--vd-desktop-mode", runs[1])
        self.assertNotIn("--screen-off-timeout=600", runs[1])
        self.assertFalse(any(a.startswith("--display-ime-policy") for a in runs[1]))
        self.assertNotIn("--no-vd-system-decorations", runs[1])
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)
        self.assertIn("falling back to mirror", res.stderr)

    def test_fallback_mirror_failure_is_reported(self) -> None:
        sb = self.sb([{"rc": 1}, {"rc": 4}])
        self.assertEqual(sb.dextro().returncode, 4)
        self.assertEqual(len(sb.scrcpy_runs()), 2)

    def test_nonzero_exit_within_window(self) -> None:
        sb = self.sb([{"out": DEX_OK, "rc": 1}, {"rc": 0}])
        res = sb.dextro()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.scrcpy_runs()), 2)

    def test_clean_exit_after_window_close_is_not_a_failure(self) -> None:
        sb = self.sb([{"out": DEX_OK, "sleep": 0.5, "rc": 0}])
        res = sb.dextro()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertNotIn("falling back", res.stderr)

    def test_new_display_split_across_reads_is_seen(self) -> None:
        sb = self.sb([{"out": "INFO: New dis", "sleep": 0, "rc": 0}])
        script = sb.stubs / "flatpak"
        text = script.read_text().replace(
            'sys.stdout.write(step.get("out", ""))\n    sys.stdout.flush()',
            'sys.stdout.write(step.get("out", "")); sys.stdout.flush(); time.sleep(0.4); '
            'sys.stdout.write("play: 1440x900/240\\n"); sys.stdout.flush()',
        )
        script.write_text(text)
        res = sb.dextro()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.scrcpy_runs()), 1)

    def test_late_failure_after_window_is_returned_not_retried(self) -> None:
        sb = self.sb([{"out": DEX_OK, "sleep": 1.6, "rc": 1}, {"rc": 0}])
        res = sb.dextro(window=1.0)
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertEqual(len(sb.scrcpy_runs()), 1)

    def test_sigterm_stops_scrcpy_without_fallback(self) -> None:
        sb = self.sb([{"out": DEX_OK, "sleep": 30, "rc": 0}])
        proc = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro")],
            env=sb.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=sb.dir,
        )
        deadline = time.monotonic() + 10
        while not sb.scrcpy_runs() and time.monotonic() < deadline:
            time.sleep(0.1)
        time.sleep(0.5)
        proc.send_signal(signal.SIGTERM)
        out, err = proc.communicate(timeout=15)
        self.assertEqual(proc.returncode, 128 + signal.SIGTERM, err)
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertTrue([e for e in sb.events("flatpak") if e["argv"][:1] == ["kill"]])

    def test_mirror_mode_never_falls_back(self) -> None:
        sb = self.sb([{"rc": 3}])
        res = sb.dextro("--mode", "mirror")
        self.assertEqual(res.returncode, 3)
        self.assertEqual(len(sb.scrcpy_runs()), 1)

    def test_fallback_relaunch_keeps_fullscreen_flag(self) -> None:
        sb = self.sb([{"out": "ERROR: boom\n", "rc": 1}, {"out": "mirror up\n", "rc": 0}])
        res = sb.dextro("--fullscreen")
        self.assertEqual(res.returncode, 0, res.stderr)
        runs = sb.scrcpy_runs()
        self.assertEqual(len(runs), 2)
        self.assertTrue(any(a.startswith("--new-display") for a in runs[0]))
        self.assertIn("-f", runs[0])
        self.assertFalse(any(a.startswith("--new-display") for a in runs[1]))
        self.assertIn("-f", runs[1])

        wifi_serial = "192.0.2.10:5555"
        sb_wifi = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [{"out": "ERROR: boom\n", "rc": 1}, {"out": "mirror up\n", "rc": 0}],
            }
        )
        sb_wifi.write("dextro.toml", "[display]\nfullscreen = true\n")
        res_wifi = sb_wifi.dextro("--transport", "wifi", "--mode", "dex")
        self.assertEqual(res_wifi.returncode, 0, res_wifi.stderr)
        wifi_runs = sb_wifi.scrcpy_runs()
        self.assertEqual(len(wifi_runs), 2)
        self.assertTrue(any(a.startswith("--new-display") for a in wifi_runs[0]))
        self.assertIn("-f", wifi_runs[0])
        self.assertFalse(any(a.startswith("--new-display") for a in wifi_runs[1]))
        self.assertIn("-f", wifi_runs[1])


class WifiResolveTests(SandboxCase):
    def test_mdns_name_serial_is_used_and_not_saved_as_host(self) -> None:
        name = "adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp"
        sb = self.sandbox({"devices": [[name, "device"]], "scrcpy": [{"rc": 0}]})
        res = sb.dextro("--transport", "wifi", "--mode", "mirror")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(sb.scrcpy_runs()[0][-2:], ["-s", name])
        local = sb.dir / "dextro.local.toml"
        self.assertFalse(local.exists(), "an mDNS name must not be saved as wifi.host")

    def test_saved_wifi_host_refused_explains_port_rotation(self) -> None:
        sb = self.sandbox({"devices": []})
        sb.write("dextro.local.toml", '[wifi]\nhost = "192.0.2.10"\nadb_port = 5555\n')
        res = sb.dextro("--transport", "wifi", "--mode", "mirror")
        self.assertEqual(res.returncode, 2)
        self.assertIn("192.0.2.10:5555", res.stderr)
        self.assertIn("rotated", res.stderr)
        self.assertEqual(sb.scrcpy_runs(), [])

    def test_no_wifi_host_or_mdns_mentions_adb_pair(self) -> None:
        sb = self.sandbox({"devices": []})
        res = sb.dextro("--transport", "wifi", "--mode", "mirror")
        self.assertEqual(res.returncode, 2)
        self.assertIn("adb pair", res.stderr)
        self.assertEqual(sb.scrcpy_runs(), [])


class StatusTests(SandboxCase):
    def test_usb_status_reads_sysfs_speed_and_skips_scrcpy(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B device:pa3q"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
        )
        self.assertNotIn("hint:", res.stdout)
        self.assertEqual(sb.scrcpy_runs(), [])

    def test_usb_status_reflects_cli_overrides_and_usb3_speed(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:2-1 product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        sb.set_usb_speed("2-1", "5000")
        res = sb.dextro("--status", "--quality", "fast", "--mode", "mirror")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=5000 quality=fast mode=mirror res=1440x900@240",
        )
        self.assertNotIn("hint:", res.stdout)
        self.assertEqual(sb.scrcpy_runs(), [])

    def test_wifi_status_without_usb_speed(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["192.0.2.10:5555", "device", "product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        res = sb.dextro("--status", "--transport", "wifi")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B wifi 192.0.2.10:5555 quality=sharp mode=dex res=1440x900@240 adapt=wifi:16M/30(ceil)",
        )
        self.assertNotIn("hint:", res.stdout)
        self.assertEqual(sb.events("flatpak"), [])

    def test_no_device_status_exits_zero_with_hint(self) -> None:
        sb = self.sandbox({"devices": []})
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: none usb - quality=sharp mode=dex res=1440x900@240",
                "hint: phone not connected (USB debugging on? Auto Blocker off?)",
            ],
        )
        self.assertEqual(sb.events("flatpak"), [])

    def test_unauthorized_usb_status_emits_hint(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "unauthorized", "usb:1-4 transport_id:1"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: unauthorized usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
                "hint: accept the USB-debugging prompt on the phone",
            ],
        )
        self.assertEqual(sb.events("flatpak"), [])

    def test_missing_flatpak_usb_grant_emits_hint(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"],
                ],
                "flatpak_permissions": "[Context]\nshared=ipc;network;\ndevices=dri;\n",
            }
        )
        sb.set_usb_speed("1-4", "480")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
                "hint: Flatpak scrcpy lacks USB access (run: flatpak override --user --device=all com.genymobile.scrcpy)",
            ],
        )
        self.assertEqual(sb.scrcpy_runs(), [])

    def test_usb_launch_aborts_when_flatpak_usb_grant_missing(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"]],
                "flatpak_permissions": "[Context]\nshared=ipc;network;\ndevices=dri;\n",
                "scrcpy": [{"rc": 0}],
            }
        )
        res = sb.dextro("--transport", "usb", "--mode", "mirror")
        self.assertEqual(res.returncode, 2)
        self.assertIn("flatpak override --user --device=all com.genymobile.scrcpy", res.stderr)
        self.assertEqual(sb.scrcpy_runs(), [])

    def test_wifi_status_ignores_missing_flatpak_usb_grant(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["192.0.2.10:5555", "device", "product:pa3qxxx model:SM_S938B"],
                ],
                "flatpak_permissions": "[Context]\nshared=ipc;network;\ndevices=dri;\n",
            }
        )
        res = sb.dextro("--status", "--transport", "wifi")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B wifi 192.0.2.10:5555 quality=sharp mode=dex res=1440x900@240 adapt=wifi:16M/30(ceil)",
        )
        self.assertNotIn("hint:", res.stdout)
        self.assertEqual(sb.events("flatpak"), [])

    def test_samsung_usb_without_adb_emits_hint(self) -> None:
        sb = self.sandbox({"devices": []})
        sb.set_usb_vendor("1-4", "04e8")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: none usb - quality=sharp mode=dex res=1440x900@240",
                "hint: Samsung USB device present but not in adb (enable USB debugging or accept the prompt on the phone)",
            ],
        )

    def test_thunderbolt_security_dponly_emits_hint(self) -> None:
        sb = self.sandbox({"devices": []})
        sb.set_thunderbolt_security("domain0", "dponly")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        lines = res.stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].startswith("hint: "))
        self.assertIn("Thunderbolt security is dponly", lines[1])
        self.assertIn("docs/usb-bringup.md", lines[1])

    def test_has_thunderbolt_dponly_base_path_helper(self) -> None:
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader("dextro_tb_mod", str(REPO / "bin" / "dextro"))
        spec = importlib.util.spec_from_loader("dextro_tb_mod", loader)
        assert spec is not None
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)

        with tempfile.TemporaryDirectory(prefix="dextro-tb-") as tmp:
            root = Path(tmp)
            self.assertFalse(mod.has_thunderbolt_dponly(root / "missing"))
            self.assertFalse(mod.has_thunderbolt_dponly(root))

            (root / "0-0").mkdir()
            (root / "0-0" / "security").write_text("dponly\n")
            self.assertFalse(mod.has_thunderbolt_dponly(root))

            (root / "domain0").mkdir()
            (root / "domain0" / "security").write_text("none\n")
            self.assertFalse(mod.has_thunderbolt_dponly(root))

            (root / "domain0" / "security").write_text("user\n")
            self.assertFalse(mod.has_thunderbolt_dponly(root))

            (root / "domain1").mkdir()
            (root / "domain1" / "security").write_text("dponly\n")
            self.assertTrue(mod.has_thunderbolt_dponly(root))

    def test_usb_ready_thunderbolt_dponly_emits_hint(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")
        sb.set_thunderbolt_security("domain0", "dponly")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
                "hint: thunderbolt security is DisplayPort-only: set Security Level = No Security in BIOS",
            ],
        )

    def test_usb_ready_thunderbolt_none_emits_no_hint(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")
        sb.set_thunderbolt_security("domain0", "none")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
        )
        self.assertNotIn("hint:", res.stdout)

    def test_usb_ready_flatpak_hint_precedes_thunderbolt_dponly(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"],
                ],
                "flatpak_permissions": "[Context]\nshared=ipc;network;\ndevices=dri;\n",
            }
        )
        sb.set_usb_speed("1-4", "480")
        sb.set_thunderbolt_security("domain0", "dponly")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
                "hint: Flatpak scrcpy lacks USB access (run: flatpak override --user --device=all com.genymobile.scrcpy)",
            ],
        )

    def test_wifi_ready_ignores_thunderbolt_dponly(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["192.0.2.10:5555", "device", "product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        sb.set_thunderbolt_security("domain0", "dponly")
        res = sb.dextro("--status", "--transport", "wifi")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B wifi 192.0.2.10:5555 quality=sharp mode=dex res=1440x900@240 adapt=wifi:16M/30(ceil)",
        )
        self.assertNotIn("hint:", res.stdout)

    def test_thunderbolt_missing_kargs_emits_hint(self) -> None:
        sb = self.sandbox({"devices": []})
        sb.set_thunderbolt_security("domain0", "none")
        sb.set_proc_cmdline("rhgb quiet")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        lines = res.stdout.splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[1].startswith("hint: "))
        self.assertIn("pci=realloc pcie_port_pm=off", lines[1])
        self.assertIn("docs/usb-bringup.md", lines[1])

    def test_status_shows_dialog_skip_when_active(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")
        sb.write("dextro.local.toml", '[dialog]\nskip = true\nlast = "mirror"\n')
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240 dialog=skip(mirror)",
        )
        self.assertNotIn("hint:", res.stdout)

    def test_no_wifi_device_status_emits_wifi_hint(self) -> None:
        sb = self.sandbox({"devices": []})
        res = sb.dextro("--status", "--transport", "wifi")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: none wifi - quality=sharp mode=dex res=1440x900@240 adapt=wifi:16M/30(ceil)",
                "hint: no Wi-Fi device (enable Wireless debugging on the phone and pair once with adb pair)",
            ],
        )

    def test_offline_usb_status_emits_hint(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "offline", "usb:1-4 transport_id:1"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")
        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: offline usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
                "hint: device is offline (unplug and replug the USB cable)",
            ],
        )

    def test_resolve_device_unauthorized_usb_explains_prompt(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "unauthorized", "usb:1-4 transport_id:1"],
                ]
            }
        )
        res = sb.dextro("--transport", "usb")
        self.assertEqual(res.returncode, 2)
        self.assertIn("unauthorized", res.stderr)
        self.assertIn("Allow", res.stderr)
        self.assertEqual(sb.scrcpy_runs(), [])

    def test_status_reflects_saved_display_and_resolution_override(self) -> None:
        sb = self.sandbox({"devices": []})
        local_text = "[display]\nwidth = 2400\nheight = 1080\ndpi = 280\n"
        sb.write("dextro.local.toml", local_text)

        res = sb.dextro("--status")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: none usb - quality=sharp mode=dex res=2400x1080@280",
                "hint: phone not connected (USB debugging on? Auto Blocker off?)",
            ],
        )

        res = sb.dextro("--status", "--resolution", "1600x900")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: none usb - quality=sharp mode=dex res=1600x900@280",
                "hint: phone not connected (USB debugging on? Auto Blocker off?)",
            ],
        )

        res = sb.dextro("--status", "--resolution", "1280x800@240")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(
            res.stdout.splitlines(),
            [
                "dextro: none usb - quality=sharp mode=dex res=1280x800@240",
                "hint: phone not connected (USB debugging on? Auto Blocker off?)",
            ],
        )
        self.assertEqual((sb.dir / "dextro.local.toml").read_text(), local_text)

    def test_status_shows_fullscreen_token_when_enabled(self) -> None:
        sb = self.sandbox(
            {
                "devices": [
                    ["R5GX4K1AB2CD", "device", "usb:1-4 product:pa3qxxx model:SM_S938B"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")

        res_default = sb.dextro("--status")
        self.assertEqual(res_default.returncode, 0, res_default.stderr)
        self.assertNotIn("fullscreen", res_default.stdout)

        res_flag = sb.dextro("--status", "--fullscreen")
        self.assertEqual(res_flag.returncode, 0, res_flag.stderr)
        self.assertEqual(
            res_flag.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240 fullscreen",
        )

        sb.write("dextro.local.toml", "[display]\nfullscreen = true\n")
        res_cfg = sb.dextro("--status")
        self.assertEqual(res_cfg.returncode, 0, res_cfg.stderr)
        self.assertEqual(
            res_cfg.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240 fullscreen",
        )

        res_windowed = sb.dextro("--status", "--windowed")
        self.assertEqual(res_windowed.returncode, 0, res_windowed.stderr)
        self.assertEqual(
            res_windowed.stdout.strip(),
            "dextro: SM_S938B usb R5GX4K1AB2CD speed=480 quality=sharp mode=dex res=1440x900@240",
        )


class WatchTests(SandboxCase):
    def events_of(self, sb: Sandbox, kind: str, wait: float = 0.0) -> list[dict]:
        deadline = time.monotonic() + wait
        while True:
            rows = sb.events(kind)
            if rows or time.monotonic() >= deadline:
                return rows
            time.sleep(0.1)

    def test_once_with_split_frame(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame_split", ["R5GX4K1AB2CD"]], ["sleep", 5]],
                "zenity": ["DeX desktop on this screen", "1440x900 @ 240", "60 fps"],
            }
        )
        sb.stub_dextro()
        start = time.monotonic()
        res = sb.watch("--once", timeout=20)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertLess(time.monotonic() - start, 4, "--once must not wait for adb to end")
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 3)
        argv = zen[0]["argv"]
        self.assertIn("--width=340", argv)
        self.assertIn("--height=300", argv)
        self.assertIn("--title", argv)
        self.assertEqual(argv[argv.index("--title") + 1], "Dextro")
        self.assertIn("--ok-label=Start", argv)
        self.assertIn("--cancel-label=Dismiss", argv)
        self.assertIn("--print-column=2", argv)
        self.assertIn("SM-S938B connected via USB", argv)
        self.assertIn("DeX desktop on this screen", argv)
        self.assertIn("Mirror phone screen", argv)
        self.assertIn("Charge & transfer only", argv)
        self.assertFalse(any("Always run last choice" in tok or "skip this dialog" in tok for tok in argv))
        self.assertFalse(any("[ ]" in tok for tok in argv))
        res_argv = zen[1]["argv"]
        self.assertIn("--width=460", res_argv)
        self.assertIn("--height=320", res_argv)
        self.assertIn("--title", res_argv)
        self.assertEqual(res_argv[res_argv.index("--title") + 1], "Dextro")
        self.assertIn("--ok-label=Next", res_argv)
        self.assertIn("--cancel-label=Dismiss", res_argv)
        self.assertIn("--print-column=2", res_argv)
        self.assertIn("Aspect", res_argv)
        self.assertIn("Note", res_argv)
        self.assertIn("Choose DeX display resolution (SM-S938B, USB)", res_argv)
        row_tokens = res_argv[res_argv.index("--print-column=2") + 1 :]
        self.assertEqual(len(row_tokens), 5 * 4)
        rows = [tuple(row_tokens[i : i + 4]) for i in range(0, len(row_tokens), 4)]
        self.assertEqual(
            rows,
            [
                ("TRUE", "1440x900 @ 240", "16:10", "bars sides, default"),
                ("FALSE", "1920x1080 @ 240", "16:9", ""),
                ("FALSE", "1600x900 @ 240", "16:9", ""),
                ("FALSE", "1280x800 @ 240", "16:10", "bars sides"),
                ("FALSE", "2400x1080 @ 280", "20:9", "bars top/bottom, phone aspect"),
            ],
        )
        fps_argv = zen[2]["argv"]
        self.assertIn("--width=340", fps_argv)
        self.assertIn("--height=260", fps_argv)
        self.assertIn("--ok-label=Start", fps_argv)
        self.assertIn("--cancel-label=Dismiss", fps_argv)
        self.assertIn("Choose DeX frame rate (SM-S938B, USB)", fps_argv)
        self.assertIn("30 fps", fps_argv)
        self.assertIn("60 fps", fps_argv)
        self.assertEqual(fps_argv[fps_argv.index("60 fps") - 1], "TRUE")
        self.assertEqual(fps_argv[fps_argv.index("30 fps") - 1], "FALSE")
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "dex", "--transport", "usb"])

    def test_dialog_uses_connected_phone_model_from_adb(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "model": "Pixel 9",
                "zenity": "cancel",
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Pixel 9 connected via USB", sb.events("zenity")[0]["argv"])

        sb_fallback = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "model_fail": True,
                "zenity": "cancel",
            }
        )
        sb_fallback.stub_dextro()
        res2 = sb_fallback.watch("--once", timeout=10)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertIn("Phone connected via USB", sb_fallback.events("zenity")[0]["argv"])

    def test_once_without_device_returns(self) -> None:
        sb = self.sandbox({"track": [["frame", []], ["sleep", 5]]})
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(sb.events("zenity"), [])

    def test_wifi_serial_launches_with_wifi_transport(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["192.0.2.10:5555"]]],
                "zenity": "Mirror phone screen",
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("SM-S938B connected via Wi-Fi", sb.events("zenity")[0]["argv"])
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "mirror", "--transport", "wifi"])

    def test_unauthorized_usb_shows_allow_hint_in_single_dialog(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", [["R5GX4K1AB2CD", "unauthorized"]]], ["sleep", 5]],
                "zenity": "cancel",
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 1)
        argv = zen[0]["argv"]
        text = argv[argv.index("--text") + 1]
        self.assertEqual(
            text,
            'Phone connected via USB\n'
            'Unlock your phone and tap "Allow" to let this computer connect.',
        )
        self.assertEqual(sb.events("dextro"), [])

    def test_unauthorized_to_device_while_dialog_open_does_not_open_second_modal(self) -> None:
        sb = self.sandbox(
            {
                "track": [
                    ["frame", [["R5GX4K1AB2CD", "unauthorized"]]],
                    ["sleep", 0.3],
                    ["frame", ["R5GX4K1AB2CD"]],
                    ["sleep", 1.5],
                ],
                "zenity_delay": 1.0,
                "zenity": "cancel",
            }
        )
        sb.stub_dextro()
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)
        self.assertIn("dialog already open", res.stderr)

    def test_unauthorized_ignores_dialog_skip_and_shows_allow_hint(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", [["R5GX4K1AB2CD", "unauthorized"]]], ["sleep", 5]],
                "zenity": "cancel",
            }
        )
        sb.write("dextro.local.toml", '[dialog]\nskip = true\nlast = "dex"\n')
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 1)
        argv = zen[0]["argv"]
        self.assertIn('tap "Allow"', argv[argv.index("--text") + 1])
        self.assertEqual(sb.events("dextro"), [])

    def test_preexisting_dialog_skip_still_prompts(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": "Mirror phone screen",
            }
        )
        original = '[dialog]\nskip = true\nlast = "dex"\n'
        sb.write("dextro.local.toml", original)
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 1)
        self.assertNotIn("dialog skipped", res.stderr)
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "mirror", "--transport", "usb"])
        self.assertEqual((sb.dir / "dextro.local.toml").read_text(), original)

    def test_charge_choice_does_not_launch_dextro_or_write_dialog_section(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": "Charge & transfer only",
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.events("zenity")), 1)
        self.assertEqual(sb.events("dextro"), [])
        self.assertIn("Charge & transfer only", res.stdout)
        self.assertFalse((sb.dir / "dextro.local.toml").exists())

    def test_normal_choice_never_sets_skip_or_writes_dialog_section(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": "Mirror phone screen",
            }
        )
        original = '[wifi]\nhost = "192.0.2.10"\nadb_port = 5556\n'
        sb.write("dextro.local.toml", original)
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 1)
        self.assertFalse(
            any("Always run last choice" in tok or "skip this dialog" in tok for tok in zen[0]["argv"])
        )
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "mirror", "--transport", "usb"])
        saved = (sb.dir / "dextro.local.toml").read_text()
        self.assertEqual(saved, original)
        self.assertNotIn("[dialog]", saved)
        self.assertNotIn("skip", saved)

    def test_resolution_change_persists_preserves_sections_and_preselects_next(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "2400x1080 @ 280", "30 fps"],
                "devices": [["R5GX4K1AB2CD", "device"]],
            }
        )
        sb.write(
            "dextro.local.toml",
            '[wifi]\nhost = "192.0.2.10"\nadb_port = 5556\n\n[dialog]\nskip = false\nlast = "dex"\n',
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "dex", "--transport", "usb"])

        saved = (sb.dir / "dextro.local.toml").read_text()
        self.assertIn("[display]", saved)
        self.assertIn("width = 2400", saved)
        self.assertIn("height = 1080", saved)
        self.assertIn("dpi = 280", saved)
        self.assertIn("max_fps = 30", saved)
        self.assertIn('host = "192.0.2.10"', saved)
        self.assertIn("adb_port = 5556", saved)
        self.assertIn('last = "dex"', saved)

        (sb.dir / "zenity_calls").unlink(missing_ok=True)
        res2 = sb.watch("--once", timeout=10)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        zen_after = sb.events("zenity")
        res_argv = zen_after[-2]["argv"]
        self.assertEqual(res_argv[res_argv.index("2400x1080 @ 280") - 1], "TRUE")
        self.assertEqual(res_argv[res_argv.index("1440x900 @ 240") - 1], "FALSE")
        fps_argv = zen_after[-1]["argv"]
        self.assertEqual(fps_argv[fps_argv.index("30 fps") - 1], "TRUE")
        self.assertEqual(fps_argv[fps_argv.index("60 fps") - 1], "FALSE")

        shutil.copy(REPO / "bin" / "dextro", sb.bin / "dextro")
        cmd_res = sb.dextro("--print-cmd")
        self.assertEqual(cmd_res.returncode, 0, cmd_res.stderr)
        cmd_argv = shlex.split(cmd_res.stdout)
        self.assertIn("--new-display=2400x1080/280", cmd_argv)
        self.assertIn("--max-fps=30", cmd_argv)

    def test_resolution_unchanged_does_not_rewrite_local_toml(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "1440x900 @ 240", "60 fps"],
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((sb.dir / "dextro.local.toml").exists())

        local_path = sb.dir / "dextro.local.toml"
        original = "# custom note\n\n[display]\nwidth = 1920\nheight = 1080\ndpi = 240\n"
        sb.write("dextro.local.toml", original)
        mtime_before = local_path.stat().st_mtime_ns
        sb.set_cfg(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "1920x1080 @ 240", "60 fps"],
            }
        )
        (sb.dir / "zenity_calls").unlink(missing_ok=True)
        res2 = sb.watch("--once", timeout=10)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertEqual(local_path.read_text(), original)
        self.assertEqual(local_path.stat().st_mtime_ns, mtime_before)

    def test_resolution_dialog_dismissed_does_not_launch_or_save(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "cancel"],
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(sb.events("dextro"), [])
        self.assertFalse((sb.dir / "dextro.local.toml").exists())
        self.assertIn("resolution dialog dismissed", res.stderr)

    def test_fps_dialog_dismissed_does_not_launch_or_save(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "1920x1080 @ 240", "cancel"],
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.events("zenity")), 3)
        self.assertEqual(sb.events("dextro"), [])
        self.assertFalse((sb.dir / "dextro.local.toml").exists())
        self.assertIn("fps dialog dismissed", res.stderr)

    def test_wifi_dex_offers_only_wifi_safe_resolutions_and_30fps(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "track": [["frame", [wifi_serial]]],
                "zenity": ["DeX desktop on this screen", "1280x800 @ 240", "30 fps"],
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 3)

        res_argv = zen[1]["argv"]
        self.assertIn("--width=460", res_argv)
        self.assertIn("--height=320", res_argv)
        self.assertIn("Aspect", res_argv)
        self.assertIn("--print-column=2", res_argv)
        row_tokens = res_argv[res_argv.index("--print-column=2") + 1 :]
        self.assertEqual(len(row_tokens), 3 * 4)
        wifi_rows = [tuple(row_tokens[i : i + 4]) for i in range(0, len(row_tokens), 4)]
        self.assertEqual(
            wifi_rows,
            [
                ("FALSE", "1440x900 @ 240", "16:10", "bars sides"),
                ("TRUE", "1280x800 @ 240", "16:10", "bars sides, default"),
                ("FALSE", "1600x900 @ 240", "16:9", ""),
            ],
        )
        for disallowed in ("1920x1080 @ 240", "2400x1080 @ 280"):
            self.assertNotIn(disallowed, res_argv)

        fps_argv = zen[2]["argv"]
        self.assertIn("30 fps", fps_argv)
        self.assertEqual(fps_argv[fps_argv.index("30 fps") - 1], "TRUE")
        self.assertNotIn("60 fps", fps_argv)

        saved_path = sb.dir / "dextro.local.toml"
        saved = saved_path.read_text()
        parsed = tomllib.loads(saved)
        self.assertEqual(parsed["display"], {"width": 1280, "height": 800, "dpi": 240})
        self.assertNotIn("max_fps", parsed["display"])
        self.assertEqual(parsed["wifi"], {"max_fps": 30})
        self.assertEqual(stat.S_IMODE(saved_path.stat().st_mode), 0o600)
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "dex", "--transport", "wifi"])

    def test_wifi_30fps_save_does_not_affect_usb_60fps_and_respects_wifi_max_fps(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        usb_serial = "R5GX4K1AB2CD"
        sb = self.sandbox(
            {
                "track": [["frame", [wifi_serial]]],
                "zenity": ["DeX desktop on this screen", "1280x800 @ 240", "30 fps"],
                "devices": [[usb_serial, "device"], [wifi_serial, "device"]],
            }
        )
        sb.stub_dextro()
        res_wifi = sb.watch("--once", timeout=10)
        self.assertEqual(res_wifi.returncode, 0, res_wifi.stderr)

        (sb.dir / "zenity_calls").unlink(missing_ok=True)
        sb.set_cfg(
            {
                "track": [["frame", [usb_serial]]],
                "zenity": ["DeX desktop on this screen", "1440x900 @ 240", "60 fps"],
                "devices": [[usb_serial, "device"], [wifi_serial, "device"]],
            }
        )
        res_usb = sb.watch("--once", timeout=10)
        self.assertEqual(res_usb.returncode, 0, res_usb.stderr)
        usb_fps_argv = sb.events("zenity")[-1]["argv"]
        self.assertEqual(usb_fps_argv[usb_fps_argv.index("60 fps") - 1], "TRUE")
        self.assertEqual(usb_fps_argv[usb_fps_argv.index("30 fps") - 1], "FALSE")

        sb.write("dextro.local.toml", "[display]\nmax_fps = 60\n\n[wifi]\nmax_fps = 24\n")
        (sb.dir / "zenity_calls").unlink(missing_ok=True)
        sb.set_cfg(
            {
                "track": [["frame", [wifi_serial]]],
                "zenity": ["DeX desktop on this screen", "1280x800 @ 240", "cancel"],
                "devices": [[usb_serial, "device"], [wifi_serial, "device"]],
            }
        )
        res_wifi24 = sb.watch("--once", timeout=10)
        self.assertEqual(res_wifi24.returncode, 0, res_wifi24.stderr)
        wifi_fps_argv = sb.events("zenity")[-1]["argv"]
        self.assertIn("24 fps", wifi_fps_argv)
        self.assertEqual(wifi_fps_argv[wifi_fps_argv.index("24 fps") - 1], "TRUE")
        self.assertEqual(wifi_fps_argv[wifi_fps_argv.index("30 fps") - 1], "FALSE")
        self.assertNotIn("60 fps", wifi_fps_argv)

        shutil.copy(REPO / "bin" / "dextro", sb.bin / "dextro")
        cmd_wifi = sb.dextro("--print-cmd", "--transport", "wifi", "--mode", "dex", "--quality", "sharp")
        self.assertEqual(cmd_wifi.returncode, 0, cmd_wifi.stderr)
        wifi_argv = shlex.split(cmd_wifi.stdout)
        self.assertIn("--video-bit-rate=4M", wifi_argv)
        self.assertIn("--max-fps=24", wifi_argv)

        cmd_usb = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex", "--quality", "sharp")
        self.assertEqual(cmd_usb.returncode, 0, cmd_usb.stderr)
        self.assertIn("--max-fps=60", shlex.split(cmd_usb.stdout))

        sb.write("dextro.local.toml", "[display]\nmax_fps = 24\n\n[wifi]\nmax_fps = 30\n")
        cmd_wifi30 = sb.dextro("--print-cmd", "--transport", "wifi", "--mode", "dex", "--quality", "sharp")
        self.assertEqual(cmd_wifi30.returncode, 0, cmd_wifi30.stderr)
        self.assertIn("--max-fps=30", shlex.split(cmd_wifi30.stdout))
        cmd_usb24 = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex", "--quality", "sharp")
        self.assertEqual(cmd_usb24.returncode, 0, cmd_usb24.stderr)
        self.assertIn("--max-fps=24", shlex.split(cmd_usb24.stdout))

    def test_local_config_written_with_0600_by_dextro_and_watcher(self) -> None:
        sb_dextro = self.sandbox(
            {
                "devices": [["192.0.2.10:5555", "device"]],
                "scrcpy": [{"rc": 0}],
            }
        )
        local_dextro = sb_dextro.dir / "dextro.local.toml"
        local_dextro.write_text("[display]\nmax_fps = 60\n", encoding="utf-8")
        local_dextro.chmod(0o644)
        res_dextro = sb_dextro.dextro("--transport", "wifi", "--mode", "mirror")
        self.assertEqual(res_dextro.returncode, 0, res_dextro.stderr)
        self.assertEqual(stat.S_IMODE(local_dextro.stat().st_mode), 0o600)

        sb_watch = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "1920x1080 @ 240", "30 fps"],
            }
        )
        sb_watch.stub_dextro()
        local_watch = sb_watch.dir / "dextro.local.toml"
        local_watch.write_text('[wifi]\nhost = "192.0.2.10"\n', encoding="utf-8")
        local_watch.chmod(0o644)
        res_watch = sb_watch.watch("--once", timeout=10)
        self.assertEqual(res_watch.returncode, 0, res_watch.stderr)
        self.assertEqual(stat.S_IMODE(local_watch.stat().st_mode), 0o600)

    def test_zenity_dialogs_pass_no_markup_for_model_text(self) -> None:
        model = "Galaxy <b>S25</b> & Ultra"
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "model": model,
                "zenity": ["DeX desktop on this screen", "1440x900 @ 240", "60 fps"],
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 3)
        for ev in zen:
            argv = ev["argv"]
            self.assertIn("--no-markup", argv)
            text = argv[argv.index("--text") + 1]
            self.assertIn(model, text)

    def test_wifi_dex_preset_selection_with_saved_resolution(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "track": [["frame", [wifi_serial]]],
                "zenity": ["DeX desktop on this screen", "cancel"],
            }
        )
        sb.write("dextro.local.toml", "[display]\nwidth = 1920\nheight = 1080\ndpi = 240\n")
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        res_argv = sb.events("zenity")[1]["argv"]
        self.assertNotIn("1920x1080 @ 240", res_argv)
        self.assertNotIn("2400x1080 @ 280", res_argv)
        self.assertEqual(res_argv[res_argv.index("1280x800 @ 240") - 1], "TRUE")

        sb2 = self.sandbox(
            {
                "track": [["frame", [wifi_serial]]],
                "zenity": ["DeX desktop on this screen", "cancel"],
            }
        )
        sb2.write("dextro.local.toml", "[display]\nwidth = 1600\nheight = 900\ndpi = 240\n")
        res2 = sb2.watch("--once", timeout=10)
        self.assertEqual(res2.returncode, 0, res2.stderr)
        res2_argv = sb2.events("zenity")[1]["argv"]
        self.assertEqual(res2_argv[res2_argv.index("1600x900 @ 240") - 1], "TRUE")
        self.assertEqual(res2_argv[res2_argv.index("1280x800 @ 240") - 1], "FALSE")

    def test_custom_config_resolution_is_preselected_in_dialog(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "2560x1440 @ 240", "60 fps"],
            }
        )
        sb.write("dextro.local.toml", "[display]\nwidth = 2560\nheight = 1440\ndpi = 240\n")
        sb.stub_dextro()
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        res_argv = sb.events("zenity")[1]["argv"]
        self.assertIn("2560x1440 @ 240", res_argv)
        row_tokens = res_argv[res_argv.index("--print-column=2") + 1 :]
        self.assertEqual(len(row_tokens), 6 * 4)
        rows = [tuple(row_tokens[i : i + 4]) for i in range(0, len(row_tokens), 4)]
        self.assertEqual(rows[-1], ("TRUE", "2560x1440 @ 240", "16:9", "custom"))
        self.assertEqual(rows[0][0], "FALSE")

    def test_aspect_ratio_screen_aspect_and_bars_helpers(self) -> None:
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader("dextro_watch_aspect", str(REPO / "bin" / "dextro-watch"))
        spec = importlib.util.spec_from_loader("dextro_watch_aspect", loader)
        assert spec is not None
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)

        # Preset aspect ratios + common extra geometries.
        self.assertEqual(mod.aspect_ratio(1440, 900), "16:10")
        self.assertEqual(mod.aspect_ratio(1280, 800), "16:10")
        self.assertEqual(mod.aspect_ratio(1920, 1080), "16:9")
        self.assertEqual(mod.aspect_ratio(1600, 900), "16:9")
        self.assertEqual(mod.aspect_ratio(2400, 1080), "20:9")
        self.assertEqual(mod.aspect_ratio(2560, 1440), "16:9")
        self.assertEqual(mod.aspect_ratio(1920, 1200), "16:10")
        self.assertEqual(mod.aspect_ratio(1024, 768), "4:3")
        self.assertEqual(mod.aspect_ratio(3000, 2000), "3:2")
        for bad_w, bad_h in ((0, 900), (1440, 0), (-1440, 900), (True, 900)):
            with self.assertRaises(ValueError):
                mod.aspect_ratio(bad_w, bad_h)

        # screen_aspect() via env override (WxH and W:H), DRM sysfs, and default fallback.
        with tempfile.TemporaryDirectory(prefix="dextro-drm-") as tmp:
            drm = Path(tmp)
            # Empty DRM dir falls back to 16:9.
            self.assertEqual(mod.screen_aspect(env={}, drm_dir=drm), (16, 9))
            self.assertEqual(mod.screen_aspect(env={}, drm_dir=drm / "missing"), (16, 9))

            # Env overrides accept WxH and W:H, case-insensitive.
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "16:10"}, drm_dir=drm), (16, 10))
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "2560x1600"}, drm_dir=drm), (16, 10))
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "1920X1080"}, drm_dir=drm), (16, 9))
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "20:9"}, drm_dir=drm), (20, 9))

            # Disconnected eDP and connected external HDMI/DP are ignored.
            (drm / "card1-HDMI-A-1").mkdir()
            (drm / "card1-HDMI-A-1" / "status").write_text("connected\n")
            (drm / "card1-HDMI-A-1" / "modes").write_text("1024x768\n")
            (drm / "card1-eDP-1").mkdir()
            (drm / "card1-eDP-1" / "status").write_text("disconnected\n")
            (drm / "card1-eDP-1" / "modes").write_text("2560x1600\n")
            self.assertEqual(mod.screen_aspect(env={}, drm_dir=drm), (16, 9))

            # Connected eDP panel uses its first mode.
            (drm / "card1-eDP-1" / "status").write_text("connected\n")
            (drm / "card1-eDP-1" / "modes").write_text("2560x1600\n1920x1080\n")
            self.assertEqual(mod.screen_aspect(env={}, drm_dir=drm), (16, 10))

            # Env override wins over connected DRM panel; invalid env falls through to DRM.
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "20:9"}, drm_dir=drm), (20, 9))
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "bogus"}, drm_dir=drm), (16, 10))
            self.assertEqual(mod.screen_aspect(env={"DEXTRO_SCREEN_ASPECT": "0x1080"}, drm_dir=drm), (16, 10))

            # Connected DSI panel is also recognized.
            shutil.rmtree(drm / "card1-eDP-1")
            (drm / "card0-DSI-1").mkdir()
            (drm / "card0-DSI-1" / "status").write_text("connected\n")
            (drm / "card0-DSI-1" / "modes").write_text("1280x800\n")
            self.assertEqual(mod.screen_aspect(env={}, drm_dir=drm), (16, 10))

        # Black-bar comparisons and note merging.
        self.assertEqual(mod.aspect_bars(1920, 1080, (16, 9)), "")
        self.assertEqual(mod.aspect_bars(1600, 900, (16, 9)), "")
        self.assertEqual(mod.aspect_bars(1440, 900, (16, 9)), "bars sides")
        self.assertEqual(mod.aspect_bars(1280, 800, (16, 9)), "bars sides")
        self.assertEqual(mod.aspect_bars(2400, 1080, (16, 9)), "bars top/bottom")

        self.assertEqual(mod.aspect_bars(1440, 900, (16, 10)), "")
        self.assertEqual(mod.aspect_bars(1920, 1080, (16, 10)), "bars top/bottom")
        self.assertEqual(mod.aspect_bars(2400, 1080, (16, 10)), "bars top/bottom")

        self.assertEqual(mod.format_resolution_note(1920, 1080, "", (16, 9)), "")
        self.assertEqual(mod.format_resolution_note(1440, 900, "default", (16, 9)), "bars sides, default")
        self.assertEqual(mod.format_resolution_note(1440, 900, "default", (16, 10)), "default")
        self.assertEqual(
            mod.format_resolution_note(2400, 1080, "phone aspect", (16, 9)),
            "bars top/bottom, phone aspect",
        )

    def test_resolution_dialog_adapts_bars_note_to_screen_aspect(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["R5GX4K1AB2CD"]]],
                "zenity": ["DeX desktop on this screen", "cancel"],
            }
        )
        sb.set_drm_panel("card1-eDP-1", "connected", "1920x1200\n1920x1080\n")
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        res_argv = sb.events("zenity")[1]["argv"]
        col_indices = [i for i, tok in enumerate(res_argv) if tok == "--column"]
        self.assertEqual([res_argv[i + 1] for i in col_indices], ["", "Resolution", "Aspect", "Note"])
        row_tokens = res_argv[res_argv.index("--print-column=2") + 1 :]
        rows = [tuple(row_tokens[i : i + 4]) for i in range(0, len(row_tokens), 4)]
        self.assertEqual(
            rows,
            [
                ("TRUE", "1440x900 @ 240", "16:10", "default"),
                ("FALSE", "1920x1080 @ 240", "16:9", "bars top/bottom"),
                ("FALSE", "1600x900 @ 240", "16:9", "bars top/bottom"),
                ("FALSE", "1280x800 @ 240", "16:10", ""),
                ("FALSE", "2400x1080 @ 280", "20:9", "bars top/bottom, phone aspect"),
            ],
        )

        # Env override wins over the 16:10 DRM panel.
        (sb.dir / "zenity_calls").unlink(missing_ok=True)
        res_env = sb.watch("--once", timeout=10, env_overrides={"DEXTRO_SCREEN_ASPECT": "20:9"})
        self.assertEqual(res_env.returncode, 0, res_env.stderr)
        env_argv = sb.events("zenity")[-1]["argv"]
        env_tokens = env_argv[env_argv.index("--print-column=2") + 1 :]
        env_rows = [tuple(env_tokens[i : i + 4]) for i in range(0, len(env_tokens), 4)]
        self.assertEqual(env_rows[-1], ("FALSE", "2400x1080 @ 280", "20:9", "phone aspect"))
        self.assertEqual(env_rows[1], ("FALSE", "1920x1080 @ 240", "16:9", "bars sides"))

    def test_parse_resolution_and_fps_choice_variants(self) -> None:
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader("dextro_watch_mod", str(REPO / "bin" / "dextro-watch"))
        spec = importlib.util.spec_from_loader("dextro_watch_mod", loader)
        assert spec is not None
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)

        self.assertEqual(mod.parse_resolution_choice("1440x900 @ 240"), (1440, 900, 240))
        self.assertEqual(mod.parse_resolution_choice("1920x1080 @ 240"), (1920, 1080, 240))
        self.assertEqual(mod.parse_resolution_choice("1600x900 @ 240"), (1600, 900, 240))
        self.assertEqual(mod.parse_resolution_choice("1280x800 @ 240"), (1280, 800, 240))
        self.assertEqual(mod.parse_resolution_choice("2400x1080 @ 280"), (2400, 1080, 280))
        self.assertEqual(mod.parse_resolution_choice("  1920X1080@240 "), (1920, 1080, 240))
        self.assertIsNone(mod.parse_resolution_choice(""))
        self.assertIsNone(mod.parse_resolution_choice("0x900 @ 240"))
        self.assertIsNone(mod.parse_resolution_choice("1920x1080"))
        self.assertIsNone(mod.parse_resolution_choice("bogus"))

        self.assertEqual(mod.parse_fps_choice("30 fps"), 30)
        self.assertEqual(mod.parse_fps_choice("60 fps"), 60)
        self.assertEqual(mod.parse_fps_choice("  30FPS "), 30)
        self.assertIsNone(mod.parse_fps_choice("0 fps"))
        self.assertIsNone(mod.parse_fps_choice("60"))
        self.assertIsNone(mod.parse_fps_choice("bogus"))

    def test_debounce_short_replug(self) -> None:
        sb = self.sandbox(
            {"track": [["frame", ["S1"]], ["sleep", 0.3], ["frame", []], ["sleep", 0.3],
                       ["frame", ["S1"]], ["sleep", 1]]}
        )
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)
        self.assertIn("debounced", res.stderr)

    def test_replug_after_debounce_prompts_again(self) -> None:
        sb = self.sandbox(
            {"track": [["frame", ["S1"]], ["sleep", 0.5], ["frame", []], ["sleep", 3.5],
                       ["frame", ["S1"]], ["sleep", 1]]}
        )
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 2, res.stderr)

    def test_killed_zenity_does_not_block_next_dialog(self) -> None:
        sb = self.sandbox(
            {"zenity": "kill",
             "track": [["frame", ["S1"]], ["sleep", 1], ["frame", []], ["sleep", 4],
                       ["frame", ["S1"]], ["sleep", 1]]}
        )
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 2, res.stderr)
        self.assertNotIn("already open", res.stderr)

    def test_two_serials_of_one_phone_give_one_dialog(self) -> None:
        sb = self.sandbox({"track": [["frame", ["192.0.2.10:5555", "adb-X._adb-tls-connect._tcp"]], ["sleep", 1]]})
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)

    def test_second_serial_after_dialog_closed_is_same_phone(self) -> None:
        sb = self.sandbox(
            {"track": [["frame", ["192.0.2.10:5555"]], ["sleep", 4],
                       ["frame", ["192.0.2.10:5555", "adb-X._adb-tls-connect._tcp"]], ["sleep", 1]]}
        )
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)

    def test_failed_getprop_is_not_cached(self) -> None:
        sb = self.sandbox(
            {"getprop_fail_first": 1,
             "track": [["frame", ["192.0.2.10:5555"]], ["sleep", 4],
                       ["frame", ["192.0.2.10:5555", "adb-X._adb-tls-connect._tcp"]], ["sleep", 1]]}
        )
        res = sb.watch(timeout=20)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)

    def test_wifi_then_usb_same_phone_prompts_for_usb(self) -> None:
        wifi_serial = "adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp"
        usb_serial = "R5GX4K1AB2CD"
        sb = self.sandbox(
            {
                "serialno": "R5GX4K1AB2CD",
                "zenity": ["cancel", "Mirror phone screen"],
                "track": [
                    ["frame", [wifi_serial]],
                    ["sleep", 0.5],
                    ["frame", [wifi_serial, usb_serial]],
                    ["sleep", 1.0],
                ],
            }
        )
        sb.stub_dextro()
        res = sb.watch(timeout=20)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 2, res.stderr)
        self.assertIn("SM-S938B connected via Wi-Fi", zen[0]["argv"])
        self.assertIn("SM-S938B connected via USB", zen[1]["argv"])
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "mirror", "--transport", "usb"])

    def test_usb_then_wifi_same_phone_does_not_open_second_dialog(self) -> None:
        wifi_serial = "adb-R5GX4K1AB2CD-aB3xYz._adb-tls-connect._tcp"
        usb_serial = "R5GX4K1AB2CD"
        sb = self.sandbox(
            {
                "serialno": "R5GX4K1AB2CD",
                "zenity": "cancel",
                "track": [
                    ["frame", [usb_serial]],
                    ["sleep", 4.0],
                    ["frame", [usb_serial, wifi_serial]],
                    ["sleep", 1.0],
                ],
            }
        )
        sb.stub_dextro()
        res = sb.watch(timeout=20)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 1, res.stderr)
        self.assertIn("SM-S938B connected via USB", zen[0]["argv"])
        self.assertIn("same phone already present over USB", res.stderr)

    def test_both_wifi_and_usb_together_prefer_usb_serial(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        usb_serial = "R5GX4K1AB2CD"
        sb = self.sandbox(
            {
                "serialno": "R5GX4K1AB2CD",
                "zenity": "Mirror phone screen",
                "track": [["frame", [wifi_serial, usb_serial]], ["sleep", 1.0]],
            }
        )
        sb.stub_dextro()
        res = sb.watch("--once", timeout=15)
        self.assertEqual(res.returncode, 0, res.stderr)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 1, res.stderr)
        self.assertIn("SM-S938B connected via USB", zen[0]["argv"])
        rows = self.events_of(sb, "dextro", wait=3)
        self.assertEqual(rows[0]["argv"], ["--mode", "mirror", "--transport", "usb"])

    def test_two_different_phones_both_prompt(self) -> None:
        sb = self.sandbox(
            {
                "serialno": {
                    "PHONE_A_USB": "SERIAL_A",
                    "192.168.1.200:5555": "SERIAL_B",
                },
                "model": {
                    "PHONE_A_USB": "SM-S938B",
                    "192.168.1.200:5555": "Pixel 9",
                },
                "zenity": "cancel",
                "track": [["frame", ["PHONE_A_USB", "192.168.1.200:5555"]], ["sleep", 1.0]],
            }
        )
        sb.stub_dextro()
        res = sb.watch(timeout=20)
        zen = sb.events("zenity")
        self.assertEqual(len(zen), 2, res.stderr)
        texts = {ev["argv"][ev["argv"].index("--text") + 1] for ev in zen}
        self.assertEqual(
            texts,
            {"SM-S938B connected via USB", "Pixel 9 connected via Wi-Fi"},
        )

    def test_launched_dextro_is_reaped(self) -> None:
        sb = self.sandbox(
            {
                "track": [["frame", ["S1"]], ["sleep", 4]],
                "zenity": ["DeX desktop on this screen", "1440x900 @ 240", "60 fps"],
            }
        )
        sb.stub_dextro()
        proc = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro-watch")],
            env=sb.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=sb.dir,
        )
        try:
            self.assertTrue(self.events_of(sb, "dextro", wait=5))
            time.sleep(1.5)
            ps = subprocess.run(
                ["ps", "-o", "stat=", "--ppid", str(proc.pid)], capture_output=True, text=True
            )
            self.assertNotIn("Z", ps.stdout, "finished dextro child left as a zombie")
        finally:
            proc.terminate()
            proc.communicate(timeout=10)

    def test_sigterm_stops_watcher(self) -> None:
        sb = self.sandbox({"track": [["sleep", 30]]})
        proc = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro-watch")],
            env=sb.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=sb.dir,
        )
        time.sleep(1)
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0)


class SingleInstanceLockTests(SandboxCase):
    def test_second_dex_instance_exits_4_without_touching_flatpak(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device", "usb:1-4 model:SM_S938B"]],
                "scrcpy": [{"out": DEX_OK, "sleep": 30, "rc": 0}],
            }
        )
        first = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro")],
            env=sb.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=sb.dir,
        )
        try:
            deadline = time.monotonic() + 10
            while not sb.scrcpy_runs() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(len(sb.scrcpy_runs()), 1)
            flatpak_before = len(sb.events("flatpak"))

            second = sb.dextro()
            self.assertEqual(second.returncode, 4, second.stderr)
            self.assertEqual(second.stderr.strip(), "dextro: a dex session is already running")
            self.assertEqual(len(sb.events("flatpak")), flatpak_before)
            self.assertEqual(len(sb.scrcpy_runs()), 1)
            self.assertFalse([e for e in sb.events("flatpak") if e["argv"][:1] == ["kill"]])

            self.assertEqual(sb.dextro("--status").returncode, 0)
            self.assertEqual(sb.dextro("--print-cmd").returncode, 0)
        finally:
            first.send_signal(signal.SIGTERM)
            first.communicate(timeout=15)

        sb.set_cfg(
            {
                "devices": [["R5GX4K1AB2CD", "device", "usb:1-4 model:SM_S938B"]],
                "scrcpy": [{"out": DEX_OK, "rc": 0}],
            }
        )
        third = sb.dextro()
        self.assertEqual(third.returncode, 0, third.stderr)
        self.assertEqual(len(sb.scrcpy_runs()), 2)

    def test_second_mirror_instance_exits_4_without_touching_flatpak(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device"]],
                "scrcpy": [{"sleep": 30, "rc": 0}],
            }
        )
        first = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro"), "--mode", "mirror"],
            env=sb.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=sb.dir,
        )
        try:
            deadline = time.monotonic() + 10
            while not sb.scrcpy_runs() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertEqual(len(sb.scrcpy_runs()), 1)
            flatpak_before = len(sb.events("flatpak"))

            second = sb.dextro("--mode", "mirror")
            self.assertEqual(second.returncode, 4, second.stderr)
            self.assertEqual(second.stderr.strip(), "dextro: a mirror session is already running")
            self.assertEqual(len(sb.events("flatpak")), flatpak_before)
        finally:
            first.send_signal(signal.SIGTERM)
            first.communicate(timeout=15)

        sb.set_cfg({"devices": [["R5GX4K1AB2CD", "device"]], "scrcpy": [{"rc": 0}]})
        third = sb.dextro("--mode", "mirror")
        self.assertEqual(third.returncode, 0, third.stderr)

    def test_session_lock_path_and_helper(self) -> None:
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader("dextro_lock_mod", str(REPO / "bin" / "dextro"))
        spec = importlib.util.spec_from_loader("dextro_lock_mod", loader)
        assert spec is not None
        mod = importlib.util.module_from_spec(spec)
        loader.exec_module(mod)

        sb = self.sandbox()
        self.assertEqual(
            mod.session_lock_path("dex", {"XDG_RUNTIME_DIR": str(sb.runtime_dir)}),
            sb.runtime_dir / "dextro-dex.lock",
        )
        self.assertEqual(mod.session_lock_path("dex", {}), Path("/tmp/dextro-dex.lock"))
        self.assertEqual(
            mod.session_lock_path("mirror", {"XDG_RUNTIME_DIR": str(sb.dir / "missing")}),
            Path("/tmp/dextro-mirror.lock"),
        )

        lock_file = sb.runtime_dir / "unit-dex.lock"
        with mod.acquire_session_lock("dex", lock_path=lock_file):
            with self.assertRaises(mod.SessionLockError):
                with mod.acquire_session_lock("dex", lock_path=lock_file):
                    pass
        with mod.acquire_session_lock("dex", lock_path=lock_file):
            pass


class LockedPhoneTests(SandboxCase):
    EXPECTED_WARNING = (
        "dextro: the phone is locked; Android does not start display apps while locked — unlock it to see DeX"
    )

    def test_dozing_phone_warns_and_still_launches_reusing_sdk_call(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device"]],
                "sdk": 37,
                "wakefulness": "Dozing",
                "scrcpy": [{"out": DEX_OK, "rc": 0}],
            }
        )
        res = sb.dextro("--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), self.EXPECTED_WARNING)
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertIn("--vd-desktop-mode", sb.scrcpy_runs()[0])
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)

    def test_asleep_phone_warns_and_still_launches(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device"]],
                "sdk": 37,
                "wakefulness": "Asleep",
                "scrcpy": [{"out": DEX_OK, "rc": 0}],
            }
        )
        res = sb.dextro("--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), self.EXPECTED_WARNING)
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)

    def test_dreaming_lockscreen_warns_even_when_awake(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device"]],
                "sdk": 37,
                "wakefulness": "Awake",
                "dreaming_lockscreen": True,
                "scrcpy": [{"out": DEX_OK, "rc": 0}],
            }
        )
        res = sb.dextro("--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), self.EXPECTED_WARNING)
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)

    def test_unlocked_awake_phone_does_not_warn(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device"]],
                "sdk": 37,
                "wakefulness": "Awake",
                "dreaming_lockscreen": False,
                "scrcpy": [{"out": DEX_OK, "rc": 0}],
            }
        )
        res = sb.dextro("--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), "")
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertEqual(len(sb.events("adb_getprop_sdk")), 1)

    def test_print_cmd_does_not_emit_locked_warning(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["R5GX4K1AB2CD", "device"]],
                "sdk": 37,
                "wakefulness": "Dozing",
            }
        )
        res = sb.dextro("--print-cmd", "--mode", "dex")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), "")
        self.assertIn("--vd-desktop-mode", shlex.split(res.stdout))


class AppImageConfigTests(SandboxCase):
    def test_appimage_uses_xdg_config_home_over_repo_copy(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        sb.write("dextro.toml", 'quality = "balanced"\n')
        xdg = sb.dir / "xdg_cfg"
        (xdg / "dextro").mkdir(parents=True)
        (xdg / "dextro" / "dextro.toml").write_text('quality = "fast"\n')

        res_appimage = sb.dextro(
            "--print-cmd",
            env_overrides={
                "APPIMAGE": "/tmp/Dextro-x86_64.AppImage",
                "XDG_CONFIG_HOME": str(xdg),
            },
        )
        self.assertEqual(res_appimage.returncode, 0, res_appimage.stderr)
        self.assertIn("--video-bit-rate=16M", shlex.split(res_appimage.stdout))

        res_repo = sb.dextro(
            "--print-cmd",
            env_overrides={
                "APPIMAGE": None,
                "XDG_CONFIG_HOME": str(xdg),
            },
        )
        self.assertEqual(res_repo.returncode, 0, res_repo.stderr)
        self.assertIn("--video-bit-rate=40M", shlex.split(res_repo.stdout))

    def test_appimage_falls_back_to_repo_toml_and_overlays_xdg_local(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        sb.write("dextro.toml", 'quality = "balanced"\n')
        sb.write("dextro.local.toml", 'quality = "fast"\n')
        xdg = sb.dir / "xdg_cfg"
        (xdg / "dextro").mkdir(parents=True)
        (xdg / "dextro" / "dextro.local.toml").write_text("audio = true\n")

        res = sb.dextro(
            "--print-cmd",
            env_overrides={
                "APPIMAGE": "/tmp/Dextro-x86_64.AppImage",
                "XDG_CONFIG_HOME": str(xdg),
            },
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        argv = shlex.split(res.stdout)
        self.assertIn("--video-bit-rate=40M", argv)
        self.assertNotIn("--no-audio", argv)

    def test_appimage_defaults_to_home_dot_config_when_xdg_unset(self) -> None:
        sb = self.sandbox({"devices": [["R5GX4K1AB2CD", "device"]]})
        sb.write("dextro.toml", 'quality = "balanced"\n')
        fake_home = sb.dir / "fake_home"
        (fake_home / ".config" / "dextro").mkdir(parents=True)
        (fake_home / ".config" / "dextro" / "dextro.toml").write_text('quality = "fast"\n')

        res = sb.dextro(
            "--print-cmd",
            env_overrides={
                "APPIMAGE": "/tmp/Dextro-x86_64.AppImage",
                "XDG_CONFIG_HOME": None,
                "HOME": str(fake_home),
            },
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("--video-bit-rate=16M", shlex.split(res.stdout))

    def test_appimage_writes_local_toml_to_xdg_config_dir(self) -> None:
        sb = self.sandbox(
            {
                "devices": [["192.0.2.10:5555", "device"]],
                "scrcpy": [{"rc": 0}],
            }
        )
        sb.write("dextro.toml", 'quality = "sharp"\n')
        xdg = sb.dir / "xdg_cfg"

        res = sb.dextro(
            "--transport",
            "wifi",
            "--mode",
            "mirror",
            env_overrides={
                "APPIMAGE": "/tmp/Dextro-x86_64.AppImage",
                "XDG_CONFIG_HOME": str(xdg),
            },
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        xdg_local = xdg / "dextro" / "dextro.local.toml"
        self.assertTrue(xdg_local.exists())
        saved = xdg_local.read_text()
        self.assertIn('host = "192.0.2.10"', saved)
        self.assertIn("adb_port = 5555", saved)
        self.assertFalse((sb.dir / "dextro.local.toml").exists())


class WifiAdaptiveTests(SandboxCase):
    @classmethod
    def setUpClass(cls) -> None:
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader("dextro_adapt_mod", str(REPO / "bin" / "dextro"))
        spec = importlib.util.spec_from_loader("dextro_adapt_mod", loader)
        assert spec is not None
        cls.mod = importlib.util.module_from_spec(spec)
        loader.exec_module(cls.mod)

    def run_adaptive_cli(
        self,
        sb: Sandbox,
        overrides: dict[str, object],
        *args: str,
        timeout: float = 20,
    ) -> subprocess.CompletedProcess[str]:
        cmd = [
            sys.executable,
            "-c",
            ADAPT_RUNNER,
            str(sb.bin / "dextro"),
            json.dumps(overrides),
            *args,
        ]
        return subprocess.run(
            cmd,
            env=sb.env,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=sb.dir,
        )

    def test_next_tier_idle_zeros_stay_and_motion_or_low_nonzero_degrades(self) -> None:
        fn = self.mod.next_tier
        self.assertEqual(fn(0, 0, [0] * 5, 60.0), 0)
        self.assertEqual(fn(0, 0, [0] * 10, 60.0), 0)
        self.assertEqual(fn(1, 0, [0] * 10, 60.0), 1)
        self.assertEqual(fn(2, 0, [0] * 10, 60.0), 2)
        self.assertEqual(fn(0, 0, [0, 0, 0, 0, 10], 20.0), 0)
        self.assertEqual(fn(0, 0, [0, 0, 0, 12, 15], 20.0), 0)
        self.assertEqual(fn(0, 0, [0, 0, 15, 18, 20], 20.0), 1)
        self.assertEqual(fn(0, 0, [0, 0, 24, 24, 24], 20.0), 0)
        self.assertEqual(fn(0, 0, [30, 29, 0, 0, 0], 15.0), 1)
        self.assertEqual(fn(0, 0, [28, 0, 0, 0, 0], 15.0), 1)
        self.assertEqual(fn(0, 0, [0, 0, 40, 40, 40], 15.0), 1)
        self.assertEqual(fn(1, 0, [30, 0, 30, 0, 30], 20.0), 2)
        self.assertEqual(fn(2, 0, [22, 0, 0, 0, 0], 20.0), 3)
        self.assertEqual(fn(0, 0, [0, 30, 30, 30, 30], 20.0), 0)
        self.assertEqual(fn(0, 0, [30, 0, 0, 0], 20.0), 0)

    def test_next_tier_degrades_on_avg_below_24(self) -> None:
        fn = self.mod.next_tier
        self.assertEqual(fn(0, 0, [23, 24, 24, 24, 24], 15.0), 1)
        self.assertEqual(fn(0, 0, [14, 14, 14, 15, 14], 15.0), 1)
        self.assertEqual(fn(0, 0, [24, 24, 24, 24, 24], 15.0), 0)
        self.assertEqual(fn(2, 0, [22, 23, 24, 22, 23], 20.0), 2)
        self.assertEqual(fn(2, 0, [21, 22, 22, 22, 22], 20.0), 3)

    def test_next_tier_no_change_inside_15s(self) -> None:
        fn = self.mod.next_tier
        self.assertEqual(fn(0, 0, [14, 14, 14, 14, 14], 0.0), 0)
        self.assertEqual(fn(0, 0, [14, 14, 14, 14, 14], 14.9), 0)
        self.assertEqual(fn(0, 0, [30, 30, 0, 0, 0], 14.9), 0)
        self.assertEqual(fn(1, 0, [30] * 25, 14.99), 1)
        self.assertEqual(fn(0, 0, [0, 0, 0, 0, 0], 15.0), 0)
        self.assertEqual(fn(0, 0, [14, 14, 14, 14, 14], 15.0), 1)
        self.assertEqual(fn(0, 0, [30, 30, 0, 0, 0], 15.0), 1)
        self.assertEqual(fn(1, 0, [28] * 20, 15.0), 0)

    def test_next_tier_recovers_after_20s_at_cap_minus_2(self) -> None:
        fn = self.mod.next_tier
        self.assertEqual(fn(1, 0, [28] * 20, 20.0), 0)
        self.assertEqual(fn(1, 0, [28] * 19, 20.0), 1)
        self.assertEqual(fn(1, 0, [28] * 10 + [27] + [28] * 9, 20.0), 1)
        self.assertEqual(fn(2, 0, [22] * 20, 20.0), 1)
        self.assertEqual(fn(3, 0, [13] * 20, 20.0), 2)
        self.assertEqual(fn(3, 0, [12] + [13] * 19, 20.0), 3)

    def test_next_tier_never_exceeds_ceiling_or_bottom(self) -> None:
        fn = self.mod.next_tier
        self.assertEqual(fn(0, 0, [30] * 30, 60.0), 0)
        self.assertEqual(fn(1, 1, [30] * 30, 60.0), 1)
        self.assertEqual(fn(0, 2, [30] * 30, 60.0), 2)
        self.assertEqual(fn(3, 0, [0, 0, 0, 0, 0], 60.0), 3)
        self.assertEqual(fn(3, 0, [5, 5, 5, 5, 5], 60.0), 3)
        self.assertEqual(fn(3, 0, [15, 15, 0, 0, 0], 60.0), 3)

    def test_wifi_quality_profiles_cap_at_tier0_and_keep_flags(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox({"devices": [[wifi_serial, "device"]], "sdk": 37})
        for quality in ("fast", "balanced", "sharp"):
            with self.subTest(quality=quality):
                res = sb.dextro("--print-cmd", "--transport", "wifi", "--mode", "dex", "--quality", quality)
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertIn("--video-codec=h265", argv)
                self.assertIn("--video-bit-rate=16M", argv)
                self.assertIn("--max-fps=30", argv)
                self.assertIn("--print-fps", argv)
                self.assertIn("--no-audio", argv)
                self.assertIn("--new-display=1440x900/240", argv)
                self.assertIn("--stay-awake", argv)
                self.assertIn("--screen-off-timeout=600", argv)
                self.assertIn("--vd-desktop-mode", argv)
                self.assertIn("--display-ime-policy=hide", argv)
                self.assertFalse(any(a.startswith("--video-buffer") for a in argv))

    def test_wifi_config_ceiling_and_no_adaptive_flags(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox({"devices": [[wifi_serial, "device", "model:SM_S938B"]], "sdk": 37})
        sb.write("dextro.toml", '[wifi]\nbitrate = "8M"\nmax_fps = 30\nadaptive = true\n')

        res_cmd = sb.dextro("--print-cmd", "--transport", "wifi", "--quality", "sharp")
        self.assertEqual(res_cmd.returncode, 0, res_cmd.stderr)
        argv = shlex.split(res_cmd.stdout)
        self.assertIn("--video-bit-rate=8M", argv)
        self.assertIn("--max-fps=30", argv)
        self.assertIn("--print-fps", argv)

        res_status = sb.dextro("--status", "--transport", "wifi")
        self.assertEqual(res_status.returncode, 0, res_status.stderr)
        self.assertIn("adapt=wifi:8M/30(ceil)", res_status.stdout)

        res_static_cmd = sb.dextro("--print-cmd", "--transport", "wifi", "--no-adaptive")
        self.assertEqual(res_static_cmd.returncode, 0, res_static_cmd.stderr)
        static_argv = shlex.split(res_static_cmd.stdout)
        self.assertIn("--video-bit-rate=8M", static_argv)
        self.assertIn("--max-fps=30", static_argv)
        self.assertNotIn("--print-fps", static_argv)

        res_static_status = sb.dextro("--status", "--transport", "wifi", "--no-adaptive")
        self.assertEqual(res_static_status.returncode, 0, res_static_status.stderr)
        self.assertIn("adapt=wifi:8M/30(static)", res_static_status.stdout)

        sb.write("dextro.local.toml", "[wifi]\nmax_fps = 24\nadaptive = false\n")
        res_t2 = sb.dextro("--status", "--transport", "wifi")
        self.assertEqual(res_t2.returncode, 0, res_t2.stderr)
        self.assertIn("adapt=wifi:4M/24(static)", res_t2.stdout)

    def test_usb_unaffected_by_wifi_adaptive_and_ceiling(self) -> None:
        sb = self.sandbox(
            {"devices": [["R5GX4K1AB2CD", "device", "usb:1-4 model:SM_S938B"]], "sdk": 37}
        )
        sb.set_usb_speed("1-4", "480")
        sb.write("dextro.toml", '[wifi]\nadaptive = true\nbitrate = "4M"\nmax_fps = 15\n')
        expected = {
            "fast": ("16M", "30"),
            "balanced": ("40M", "60"),
            "sharp": ("80M", "60"),
        }
        for quality, (bitrate, fps) in expected.items():
            with self.subTest(quality=quality):
                res = sb.dextro("--print-cmd", "--transport", "usb", "--quality", quality)
                self.assertEqual(res.returncode, 0, res.stderr)
                argv = shlex.split(res.stdout)
                self.assertIn(f"--video-bit-rate={bitrate}", argv)
                self.assertIn(f"--max-fps={fps}", argv)
                self.assertNotIn("--print-fps", argv)
                self.assertFalse(any(a.startswith("--video-buffer") for a in argv))

        res_status = sb.dextro("--status", "--transport", "usb")
        self.assertEqual(res_status.returncode, 0, res_status.stderr)
        self.assertNotIn("adapt=", res_status.stdout)

    def test_wifi_below_lowest_tier_clamps_and_warns(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [
                    [wifi_serial, "device", "model:SM_S938B"],
                    ["R5GX4K1AB2CD", "device", "usb:1-4 model:SM_S938B"],
                ]
            }
        )
        sb.set_usb_speed("1-4", "480")

        for label, toml in (
            ("low_bitrate", '[wifi]\nbitrate = "1M"\nmax_fps = 30\n'),
            ("low_fps", '[wifi]\nbitrate = "16M"\nmax_fps = 10\n'),
            ("both_low", '[wifi]\nbitrate = "500K"\nmax_fps = 5\n'),
        ):
            with self.subTest(case=label):
                sb.write("dextro.toml", toml)
                res_cmd = sb.dextro("--print-cmd", "--transport", "wifi", "--mode", "mirror")
                self.assertEqual(res_cmd.returncode, 0, res_cmd.stderr)
                argv = shlex.split(res_cmd.stdout)
                self.assertIn("--video-bit-rate=2.5M", argv)
                self.assertIn("--max-fps=15", argv)
                warn_lines = [line for line in res_cmd.stderr.splitlines() if line.strip()]
                self.assertEqual(len(warn_lines), 1, res_cmd.stderr)
                self.assertIn("warning:", warn_lines[0])
                self.assertIn("2.5M/15", warn_lines[0])

                res_status = sb.dextro("--status", "--transport", "wifi")
                self.assertEqual(res_status.returncode, 0, res_status.stderr)
                self.assertIn("adapt=wifi:2.5M/15(ceil)", res_status.stdout)
                self.assertIn("warning:", res_status.stderr)

        sb.write("dextro.toml", '[wifi]\nbitrate = "1M"\nmax_fps = 10\n')
        res_usb = sb.dextro("--print-cmd", "--transport", "usb", "--mode", "dex", "--quality", "sharp")
        self.assertEqual(res_usb.returncode, 0, res_usb.stderr)
        self.assertEqual(res_usb.stderr.strip(), "")
        usb_argv = shlex.split(res_usb.stdout)
        self.assertIn("--video-bit-rate=80M", usb_argv)
        self.assertIn("--max-fps=60", usb_argv)

    def test_adaptive_idle_all_zeros_10s_does_not_relaunch(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [
                    {
                        "lines": [[0.0, DEX_OK, "stdout"]]
                        + [[0.01, "INFO: 0 fps\n", "stdout"]] * 10,
                        "rc": 0,
                    }
                ],
            }
        )
        res = self.run_adaptive_cli(
            sb,
            {"ADAPT_MIN_CHANGE_SECS": 0.0},
            "--transport",
            "wifi",
            "--mode",
            "dex",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.scrcpy_runs()), 1)
        self.assertNotIn("adapt: tier", res.stderr)

    def test_adaptive_motion_then_zeros_degrades(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [
                    {
                        "lines": [
                            [0.0, DEX_OK, "stdout"],
                            [0.05, "INFO: 30 fps\n", "stdout"],
                            [0.01, "INFO: 29 fps\n", "stdout"],
                            [0.01, "INFO: 0 fps\n", "stdout"],
                            [0.01, "INFO: 0 fps\n", "stdout"],
                            [0.01, "INFO: 0 fps\n", "stdout"],
                        ],
                        "sleep": 5,
                        "rc": 0,
                    },
                    {
                        "lines": [[0.0, DEX_OK, "stdout"], [0.01, "INFO: 30 fps\n", "stdout"]],
                        "rc": 0,
                    },
                ],
            }
        )
        res = self.run_adaptive_cli(
            sb,
            {"ADAPT_MIN_CHANGE_SECS": 0.02},
            "--transport",
            "wifi",
            "--mode",
            "dex",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("adapt: tier 0 -> 1", res.stderr)
        runs = sb.scrcpy_runs()
        self.assertEqual(len(runs), 2)
        self.assertIn("--video-bit-rate=16M", runs[0])
        self.assertIn("--video-bit-rate=8M", runs[1])

    def test_adaptive_degrades_on_avg_below_24_and_holds_lock(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "sdk": 37,
                "scrcpy": [
                    {
                        "lines": [
                            [0.0, DEX_OK, "stdout"],
                            [0.05, "14 fps\n", "stderr"],
                            [0.02, "14 fps\n", "stderr"],
                            [0.02, "14 fps\n", "stderr"],
                            [0.02, "15 fps\n", "stderr"],
                            [0.02, "14 fps\n", "stderr"],
                        ],
                        "sleep": 5,
                        "rc": 0,
                    },
                    {
                        "lines": [[0.0, DEX_OK, "stdout"], [0.05, "INFO: 30 fps\n", "stdout"]],
                        "sleep": 0.8,
                        "rc": 0,
                    },
                ],
            }
        )
        proc = subprocess.Popen(
            [
                sys.executable,
                "-c",
                ADAPT_RUNNER,
                str(sb.bin / "dextro"),
                json.dumps({"ADAPT_MIN_CHANGE_SECS": 0.05}),
                "--transport",
                "wifi",
                "--mode",
                "dex",
                "--resolution",
                "1920x1080@240",
            ],
            env=sb.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=sb.dir,
        )
        deadline = time.monotonic() + 10
        while len(sb.scrcpy_runs()) < 2 and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(sb.scrcpy_runs()), 2, "expected tier 0 -> 1 relaunch")
        second = sb.dextro("--transport", "wifi", "--mode", "dex")
        self.assertEqual(second.returncode, 4, second.stderr)
        self.assertEqual(second.stderr.strip(), "dextro: a dex session is already running")

        _out, err = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0, err)
        self.assertIn("adapt: tier 0 -> 1 (avg 14.2 fps)", err)

        runs = sb.scrcpy_runs()
        self.assertEqual(len(runs), 2)
        self.assertIn("--video-bit-rate=16M", runs[0])
        self.assertIn("--max-fps=30", runs[0])
        self.assertIn("--video-bit-rate=8M", runs[1])
        self.assertIn("--max-fps=30", runs[1])
        for run in runs:
            self.assertIn("--print-fps", run)
            self.assertIn("--video-codec=h265", run)
            self.assertIn("--no-audio", run)
            self.assertIn("--new-display=1920x1080/240", run)
            self.assertIn("--stay-awake", run)
            self.assertIn("--screen-off-timeout=600", run)
            self.assertIn("--vd-desktop-mode", run)
            self.assertIn("--display-ime-policy=hide", run)
        self.assertTrue([e for e in sb.events("flatpak") if e["argv"][:1] == ["kill"]])

    def test_adaptive_degrades_on_two_zeros_and_recovers(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [
                    {
                        "lines": [
                            [0.05, "0 fps\n", "stderr"],
                            [0.01, "30 fps\n", "stderr"],
                            [0.01, "0 fps\n", "stderr"],
                            [0.01, "30 fps\n", "stderr"],
                            [0.01, "30 fps\n", "stderr"],
                        ],
                        "sleep": 5,
                        "rc": 0,
                    },
                    {
                        "lines": [
                            [0.05, "INFO: 28 fps\n", "stdout"],
                            [0.01, "INFO: 29 fps\n", "stdout"],
                            [0.01, "INFO: 30 fps\n", "stdout"],
                        ],
                        "sleep": 5,
                        "rc": 0,
                    },
                    {
                        "lines": [[0.01, "INFO: 30 fps\n", "stdout"]],
                        "rc": 0,
                    },
                ],
            }
        )
        res = self.run_adaptive_cli(
            sb,
            {"ADAPT_MIN_CHANGE_SECS": 0.03, "ADAPT_RECOVER_SECS": 3},
            "--transport",
            "wifi",
            "--mode",
            "mirror",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("adapt: tier 0 -> 1 (avg 18.0 fps)", res.stderr)
        self.assertIn("adapt: tier 1 -> 0 (avg 29.0 fps)", res.stderr)
        runs = sb.scrcpy_runs()
        self.assertEqual(len(runs), 3)
        self.assertIn("--video-bit-rate=16M", runs[0])
        self.assertIn("--video-bit-rate=8M", runs[1])
        self.assertIn("--video-bit-rate=16M", runs[2])

    def test_no_adaptive_keeps_ceiling_statically(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [
                    {
                        "lines": [[0.0, "0 fps\n", "stderr"]] * 6,
                        "rc": 0,
                    }
                ],
            }
        )
        res = self.run_adaptive_cli(
            sb,
            {"ADAPT_MIN_CHANGE_SECS": 0.0},
            "--transport",
            "wifi",
            "--mode",
            "mirror",
            "--no-adaptive",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        runs = sb.scrcpy_runs()
        self.assertEqual(len(runs), 1)
        self.assertIn("--video-bit-rate=16M", runs[0])
        self.assertIn("--max-fps=30", runs[0])
        self.assertNotIn("--print-fps", runs[0])
        self.assertNotIn("adapt: tier", res.stderr)

    def test_adaptive_dex_fallback_and_sigterm(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb_fb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [{"out": "ERROR: boom\n", "rc": 1}, {"out": "mirror up\n", "rc": 0}],
            }
        )
        res_fb = sb_fb.dextro("--transport", "wifi", "--mode", "dex")
        self.assertEqual(res_fb.returncode, 0, res_fb.stderr)
        self.assertIn("falling back to mirror", res_fb.stderr)
        fb_runs = sb_fb.scrcpy_runs()
        self.assertEqual(len(fb_runs), 2)
        self.assertTrue(any(a.startswith("--new-display") for a in fb_runs[0]))
        self.assertFalse(any(a.startswith("--new-display") for a in fb_runs[1]))

        sb_sig = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "scrcpy": [{"out": DEX_OK, "sleep": 30, "rc": 0}],
            }
        )
        proc = subprocess.Popen(
            [sys.executable, str(sb_sig.bin / "dextro"), "--transport", "wifi", "--mode", "dex"],
            env=sb_sig.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=sb_sig.dir,
        )
        deadline = time.monotonic() + 10
        while not sb_sig.scrcpy_runs() and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.2)
        proc.send_signal(signal.SIGTERM)
        _out, err = proc.communicate(timeout=15)
        self.assertEqual(proc.returncode, 128 + signal.SIGTERM, err)
        self.assertEqual(len(sb_sig.scrcpy_runs()), 1)
        self.assertNotIn("falling back", err)
        self.assertTrue([e for e in sb_sig.events("flatpak") if e["argv"][:1] == ["kill"]])


class SessionFileTests(SandboxCase):
    def _write_session(self, sb: Sandbox, data: dict) -> Path:
        path = sb.runtime_dir / "dextro-session.json"
        path.write_text(json.dumps(data) + "\n", encoding="utf-8")
        return path

    def test_dextro_writes_session_json_updates_display_and_removes_on_exit(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "serialno": "R5GX4K1AB2CD",
                "scrcpy": [
                    {
                        "out": "[server] INFO: New display: 1440x900/240 (id=42)\n",
                        "sleep": 30,
                        "rc": 0,
                    }
                ],
            }
        )
        session_path = sb.runtime_dir / "dextro-session.json"
        proc = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro"), "--transport", "wifi", "--mode", "dex"],
            env=sb.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=sb.dir,
        )
        try:
            deadline = time.monotonic() + 10
            data: dict | None = None
            while time.monotonic() < deadline:
                if session_path.exists():
                    try:
                        loaded = json.loads(session_path.read_text(encoding="utf-8"))
                    except ValueError:
                        loaded = None
                    if isinstance(loaded, dict) and loaded.get("display") == 42:
                        data = loaded
                        break
                time.sleep(0.05)
            self.assertIsNotNone(data, "expected dextro-session.json with display=42")
            assert data is not None
            self.assertEqual(data["phone"], "R5GX4K1AB2CD")
            self.assertEqual(data["transport"], "wifi")
            self.assertEqual(data["mode"], "dex")
            self.assertEqual(data["display"], 42)
            self.assertEqual(data["pid"], proc.pid)
            self.assertIsInstance(data["started"], str)
            self.assertIn("T", data["started"])
            self.assertEqual(stat.S_IMODE(session_path.stat().st_mode), 0o600)
        finally:
            proc.send_signal(signal.SIGTERM)
            proc.communicate(timeout=15)

        self.assertFalse(session_path.exists(), "dextro-session.json should be removed on clean exit")

    def test_wifi_session_active_usb_arrival_no_prompt_then_prompts_when_gone(self) -> None:
        wifi_serial = "192.0.2.10:5555"
        usb_serial = "R5GX4K1AB2CD"
        sb = self.sandbox(
            {
                "devices": [[wifi_serial, "device"]],
                "serialno": "R5GX4K1AB2CD",
                "scrcpy": [
                    {
                        "out": "[server] INFO: New display: 1280x800/240 (id=39)\n",
                        "sleep": 30,
                        "rc": 0,
                    }
                ],
                "track": [["frame", [usb_serial]], ["sleep", 5]],
                "zenity": "cancel",
            }
        )
        session_path = sb.runtime_dir / "dextro-session.json"
        proc = subprocess.Popen(
            [sys.executable, str(sb.bin / "dextro"), "--transport", "wifi", "--mode", "dex"],
            env=sb.env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            cwd=sb.dir,
        )
        try:
            deadline = time.monotonic() + 10
            while not session_path.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            self.assertTrue(session_path.exists())

            res_suppressed = sb.watch("--once", timeout=10)
            self.assertEqual(res_suppressed.returncode, 0, res_suppressed.stderr)
            self.assertEqual(sb.events("zenity"), [])
            self.assertIn(
                f"{usb_serial}: session active over wifi — no prompt",
                res_suppressed.stderr,
            )
        finally:
            proc.send_signal(signal.SIGTERM)
            proc.communicate(timeout=15)

        self.assertFalse(session_path.exists())

        res_prompted = sb.watch("--once", timeout=10)
        self.assertEqual(res_prompted.returncode, 0, res_prompted.stderr)
        self.assertEqual(len(sb.events("zenity")), 1, res_prompted.stderr)
        self.assertIn("SM-S938B connected via USB", sb.events("zenity")[0]["argv"])

    def test_stale_session_file_dead_pid_is_ignored_and_prompts(self) -> None:
        dead_proc = subprocess.Popen([sys.executable, "-c", "pass"])
        dead_proc.wait(timeout=10)
        dead_pid = dead_proc.pid

        sb = self.sandbox(
            {
                "serialno": "R5GX4K1AB2CD",
                "track": [["frame", ["R5GX4K1AB2CD"]], ["sleep", 5]],
                "zenity": "cancel",
            }
        )
        self._write_session(
            sb,
            {
                "phone": "R5GX4K1AB2CD",
                "transport": "wifi",
                "mode": "dex",
                "display": 12,
                "pid": dead_pid,
                "started": "2027-01-01T00:00:00+00:00",
            },
        )
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)
        self.assertNotIn("no prompt", res.stderr)

    def test_active_session_for_other_phone_still_prompts(self) -> None:
        sb = self.sandbox(
            {
                "serialno": {"PHONE_B_USB": "SERIAL_B"},
                "model": {"PHONE_B_USB": "Pixel 9"},
                "track": [["frame", ["PHONE_B_USB"]], ["sleep", 5]],
                "zenity": "cancel",
            }
        )
        self._write_session(
            sb,
            {
                "phone": "SERIAL_A",
                "transport": "wifi",
                "mode": "dex",
                "display": 15,
                "pid": os.getpid(),
                "started": "2027-01-01T00:00:00+00:00",
            },
        )
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)
        self.assertIn("Pixel 9 connected via USB", sb.events("zenity")[0]["argv"])

    def test_active_session_same_transport_still_prompts(self) -> None:
        sb = self.sandbox(
            {
                "serialno": "R5GX4K1AB2CD",
                "track": [["frame", ["R5GX4K1AB2CD"]], ["sleep", 5]],
                "zenity": "cancel",
            }
        )
        self._write_session(
            sb,
            {
                "phone": "R5GX4K1AB2CD",
                "transport": "usb",
                "mode": "dex",
                "display": 15,
                "pid": os.getpid(),
                "started": "2027-01-01T00:00:00+00:00",
            },
        )
        res = sb.watch("--once", timeout=10)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(sb.events("zenity")), 1, res.stderr)
        self.assertNotIn("no prompt", res.stderr)


class UnitTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("systemd-analyze"), "systemd-analyze missing")
    def test_unit_verifies(self) -> None:
        # Point ExecStart at a stub that exists, so the check does not depend on an install.
        unit_text = (REPO / "systemd" / "dextro-watch.service").read_text()
        with tempfile.TemporaryDirectory() as tmp:
            stub = Path(tmp) / "dextro-watch"
            stub.write_text("#!/bin/sh\nexit 0\n")
            stub.chmod(0o755)
            lines = []
            for line in unit_text.splitlines():
                if line.startswith("ExecStart="):
                    line = f"ExecStart={stub}"
                lines.append(line)
            unit = Path(tmp) / "dextro-watch.service"
            unit.write_text("\n".join(lines) + "\n")
            res = subprocess.run(
                ["systemd-analyze", "--user", "verify", str(unit)],
                capture_output=True, text=True,
            )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(res.stderr.strip(), "")


if __name__ == "__main__":
    unittest.main()
