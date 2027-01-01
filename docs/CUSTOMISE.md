# Where to change what

Map of the knobs I actually edit in Dextro — each row points to the real symbol in the tree.

| What to change | Where (`file:symbol`) | How |
|---|---|---|
| Shipped default settings | `dextro.toml` | Edit the TOML defaults shipped in the repo and copied on install. |
| Fallback defaults & allowed TOML keys | `bin/dextro`: `DEFAULT_CONFIG`, `ALLOWED_KEYS`, `validate_config` | Add or update keys in `DEFAULT_CONFIG`, whitelist them in `ALLOWED_KEYS`, and validate types/ranges in `validate_config`. |
| Config directory lookup | `bin/dextro`: `resolve_config_paths`; `bin/dextro-watch`: `CONFIG_DIR`, `CONFIG_PATH`, `LOCAL_CONFIG_PATH` | Update both places so the wrapper and watcher read and write the same `dextro.toml` / `dextro.local.toml`. |
| Quality profiles & `scrcpy` flag builder | `bin/dextro`: `QUALITY_PROFILES`, `build_scrcpy_cmd` | Change `(codec, bitrate, max_fps)` entries in `QUALITY_PROFILES` or adjust flag derivation in `build_scrcpy_cmd`. |
| Wi-Fi tier ladder & ceiling cap | `bin/dextro`: `WIFI_TIERS`, `WIFI_QUALITY_CEILING`, `ceiling_tier` | Edit `(bitrate, max_fps)` rows in `WIFI_TIERS` (best first) or map qualities to a different starting index in `WIFI_QUALITY_CEILING`. |
| Wi-Fi adaptive thresholds & decision logic | `bin/dextro`: `ADAPT_WINDOW`, `ADAPT_DEGRADE_AVG`, `ADAPT_DEGRADE_MIN_NONZERO`, `ADAPT_DEGRADE_ZEROS`, `ADAPT_RECOVER_MARGIN`, `ADAPT_RECOVER_SECS`, `ADAPT_MIN_CHANGE_SECS`, `next_tier`, `AdaptController` | Tune the `ADAPT_*` constants or change degrade/recover rules inside `next_tier`. |
| DeX fallback window & Android desktop-mode SDK | `bin/dextro`: `DEX_FAIL_WINDOW_SECS`, `MIN_DESKTOP_MODE_SDK`, `run_dex_with_fallback`, `run_adaptive` | Adjust `DEX_FAIL_WINDOW_SECS` (15 s) or the SDK threshold for `--vd-desktop-mode` (`MIN_DESKTOP_MODE_SDK`, 37). |
| Resolution presets (USB & Wi-Fi-restricted list) | `bin/dextro-watch`: `RESOLUTION_PRESETS`, `WIFI_RESOLUTION_PRESETS`, `WIFI_RESOLUTION_SET`, `DEFAULT_DISPLAY`, `WIFI_DEFAULT_DISPLAY`, `aspect_ratio`, `screen_aspect`, `aspect_bars`, `format_resolution_note` | Edit the `(width, height, dpi, note)` tuples; `WIFI_RESOLUTION_SET` is derived automatically, and each dialog row computes its `Aspect` column and black-bar note against `screen_aspect()` (override with `DEXTRO_SCREEN_ASPECT`). |
| Frame-rate presets (USB & Wi-Fi) | `bin/dextro-watch`: `FPS_PRESETS_USB`, `FPS_PRESETS_WIFI`, `DEFAULT_MAX_FPS`, `WIFI_DEFAULT_MAX_FPS` | Edit the `(fps, note)` tuples and default caps shown by `show_fps_dialog`. |
| Plug-in dialog texts, labels & window sizes | `bin/dextro-watch`: `ACTION_DEX`, `ACTION_MIRROR`, `ACTION_CHARGE`, `format_dialog_text`, `show_dialog`, `show_resolution_dialog`, `show_fps_dialog` | Change action strings (keep `CHOICE_TO_ACTION` matching), prompt wording, or `--width`/`--height` flags passed to `zenity`. |
| Plug-in debounce interval | `bin/dextro-watch`: `DEBOUNCE_SECS` | Change the reconnect suppression window in seconds (default `3.0`). |
| Active session metadata file name | `bin/dextro`: `session_file_path`, `SessionRecord`; `bin/dextro-watch`: `session_file_path`, `read_active_session` | Change `"dextro-session.json"` in both `session_file_path` helpers so the watcher still suppresses cross-transport prompts. |
| Single-instance lock file path | `bin/dextro`: `session_lock_path`, `acquire_session_lock` | Change the `f"dextro-{mode}.lock"` path or base directory (`XDG_RUNTIME_DIR` with `/tmp` fallback). |
| Flatpak `scrcpy` app ID | `bin/dextro`: `FLATPAK_APP`; `bin/dextro-doctor`: `FLATPAK_APP`; `packaging/tar/install.sh` | Update `FLATPAK_APP` and the `flatpak override` call in `install.sh`. |
