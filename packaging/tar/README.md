# Dextro tarball install

Unpack the release archive and run the installer:

```bash
tar -xzf dextro-<version>.tar.gz
cd dextro-<version>
./packaging/tar/install.sh            # installs into ~/.local/bin
# or: ./packaging/tar/install.sh --prefix /some/dir
```

The script copies `dextro` and `dextro-watch`, installs the desktop entry and
icon under `~/.local/share/`, installs and starts the `dextro-watch.service`
user unit, and sets the Flatpak USB override for `com.genymobile.scrcpy`. Check
the link with `dextro --status`.

To remove Dextro (keeping `dextro.local.toml`):

```bash
./packaging/tar/uninstall.sh
```

## Building

From the repo root, I build the tarball and generate `dist/SHA256SUMS` once
both the tarball and AppImage for the current version are in `dist/`:

```bash
./packaging/build-tarball.sh
./packaging/build-checksums.sh
```
