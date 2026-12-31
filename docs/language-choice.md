# Language choice

Dextro is currently 1,197 lines of Python 3 stdlib (`bin/dextro` at 746 lines, `bin/dextro-watch` at 451 lines) plus 675 lines of `unittest` tests, a `systemd --user` unit, a udev rule, and bash install scripts. It runs on Fedora Silverblue (an immutable image without Go, Rust, or Node toolchains installed by default) and orchestrates host `adb`, `zenity`, and Flatpak `com.genymobile.scrcpy`.

## Comparison for this codebase

| Criterion | Python 3 stdlib (current) | Bash | Go | Rust | Node / TypeScript |
|---|---|---|---|---|---|
| Startup & dialog fork/exec | ~15 ms interpreter, ~89 ms `dextro --help`; `dextro-watch` stays resident so plug-in only forks `zenity` + `dextro`, dwarfed by GTK and Flatpak launch | ~2 ms; fastest fork/exec, still dwarfed by `zenity` and Flatpak | ~5 ms; single binary can run watcher and launcher in-process | ~5 ms; same as Go | ~40–80 ms plus TS build step |
| Distribution on Silverblue | Tarball into `~/.local/bin`; zero build step, uses `/usr/bin/python3` | Same tarball; uses `/usr/bin/bash` | Best single static binary, but needs toolbox/CI to compile | Same single binary, heavier toolchain and link step | Poor; needs bundled runtime or SEA binary |
| Host dependency availability | Preinstalled on base image (`Python 3.11+` includes `tomllib`) | Preinstalled on base image | Missing from base image | Missing from base image | Missing from base image |
| TOML / JSON without deps | `tomllib` and `json` in stdlib | Neither; fragile `awk`/`sed` hacks | `encoding/json` only; TOML needs third-party pkg | Neither in stdlib (`serde` + `toml` crates) | `JSON` only; TOML needs npm pkg |
| Subprocess & binary IPC | Clean argv lists, `selectors` timeout loop, binary `adb track-devices` reads, clean signal/zombie handling | Quoting traps, painful non-blocking timeouts and binary framing | Excellent (`os/exec`, contexts, goroutines) | Strong (`std::process`), more boilerplate for async/select | Good (`child_process`), async callback/stream ceremony |
| Maintainability (~1.2k LOC) | High; readable, typed, single-file scripts with no lockfile | Low past ~300 lines; error-prone state and config validation | High; explicit errors, simple tooling | Medium-high; borrow/error boilerplate is overkill for glue | Medium; TS config, bundler, and lockfile churn |
| Testability | `unittest` in stdlib runs 675 lines of stub-binary tests directly | Awkward (`bats` not installed; hard to unit-test helpers) | Great (`go test` built in) | Great (`cargo test` built in) | Needs test runner and TS loader |
| Windows / macOS portability | Runs anywhere with Python 3.11+, but Windows rarely has it preinstalled | Poor on Windows | Cross-compiles clean single binaries | Cross-compiles clean single binaries | Needs Node or heavy bundle |

Note on portability: Dextro's real Linux lock-in is not Python — it is `zenity`, `systemd --user`, `/sys/bus/usb`, and Flatpak `scrcpy`. Rewriting the wrapper alone does not make the tool cross-platform.

## Verdict

**Keep Python 3 stdlib.**

For a ~1,200-line subprocess orchestrator on Fedora Silverblue, Python 3 stdlib hits the sweet spot: zero third-party packages, zero compiler toolchain on an immutable host, built-in `tomllib` for strict config validation, clean `selectors` and binary-stream handling for `adb track-devices` and the 15-second DeX fallback window, and built-in `unittest`. The measured ~89 ms `bin/dextro` startup is invisible behind `zenity` and `flatpak run com.genymobile.scrcpy`, and `dextro-watch` is already resident under `systemd --user`. Bash would collapse under config parsing, key validation, and non-blocking I/O; Node adds runtime and build friction for no gain; Go and Rust solve a distribution problem I do not have yet while adding a build pipeline I currently avoid.

**The one condition that would change my answer:** if I decide to distribute Dextro to Windows and macOS users (or embed a native GUI / ADB client instead of shelling out to `zenity` and host `adb`), where expecting a preinstalled Python 3.11+ runtime becomes real install friction and a single self-contained binary actually pays for itself.

## If I switched

If that condition arrived, I would pick **Go** over Rust: both produce one static binary and handle subprocesses well, but Go compiles in seconds, cross-compiles effortlessly without native linker headaches, and fits I/O glue code with less ceremony than Rust's crate graph and borrow checker.

- **Shape:** one `dextro` binary with subcommands (`dextro`, `dextro status`, `dextro watch`), merging `bin/dextro` and `bin/dextro-watch` so the watcher can launch sessions directly or invoke itself. Goroutines and `context.WithTimeout` replace `threading` and `selectors`; `BurntSushi/toml` (one external dependency) replaces `tomllib`; `go test` runs the existing stub-binary scenarios.
- **Cost:** roughly 1,200–1,500 lines of Go (~2–3 evenings to port and re-verify on the real S25 Ultra), plus setting up a build environment (Distrobox/toolbox or GitHub Actions) for releases on Silverblue since Go is not in the host image, and ongoing dependency maintenance for the TOML parser.
