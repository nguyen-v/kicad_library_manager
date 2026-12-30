### KiCad Library Manager

An IPC plugin for KiCad for managing local database (sqlite libraries) across many users with a nice UI.

Version history: [CHANGELOG.md](CHANGELOG.md).

- submit part/category requests via GitHub (`Requests/*.json`)
- fetch/sync a local clone/submodule
- browse/edit parts and browse symbols/footprints with previews
- generate footprints with [optional embedded STEP models and a 3D preview](#3c-generate-a-footprint)
- initialize a brand-new database repo with the required CI scaffolding

**Requirements:** KiCad 9 or 10 (PCB Editor), with the **KiCad API** enabled.

This is an **IPC** plugin (`plugin.json`), not a legacy SWIG action plugin. It only appears in the **PCB Editor** toolbar / **Tools → External Plugins**.

KiCad 10 settings, cache and instance lock use a separate `10.0` subfolder;
KiCad 9 keeps its existing locations. Previews can use KiCad's bundled `wx.svg`
without an external SVG converter. For an unreleased checkout, use manual
installation below; PCM installs the latest tagged release.

---

### 1) Install the plugin

#### 0) One-time prerequisites

**All platforms**

1. Open KiCad → **Preferences → Plugins**
2. Enable **Enable KiCad API** (API server)
3. Use KiCad's bundled Python on macOS, Windows and Linux AppImage installations.
   For native Linux packages, select the system `python3` (often `/usr/bin/python3`).

**Linux (Debian/Ubuntu) — one-time host packages**

KiCad’s IPC plugin venv needs `pip`/`venv`/`wx`, previews use bundled `wx.svg` or `rsvg-convert`, and KiCad DBL needs the SQLite ODBC driver. Install everything with:

```bash
sudo ./scripts/setup_linux.sh
```

(PCM install path is usually  
`~/.local/share/kicad/9.0/3rdparty/plugins/com_github_nguyen-v_kicad-library-manager/kicad_library_manager/`.)

On first open, the plugin also detects missing Linux packages and can install them via a password prompt (`pkexec`). You can decline; it won’t ask again until you clear the skip marker or run the script manually.

Equivalent packages if you prefer apt directly:

```bash
sudo apt install python3-pip python3-venv python3-wxgtk4.0 librsvg2-bin unixodbc libsqliteodbc
sudo ./scripts/setup_odbc_linux.sh   # registers "SQLite3 ODBC Driver"
```

#### Recommended: KiCad Plugin and Content Manager (PCM)

1. In KiCad, open **Plugin and Content Manager**
2. Click **Manage...** (bottom left)
3. Add the following repository URL:
   ```
   https://nguyen-v.github.io/kicad_library_manager/repository.json
   ```
4. In the repository dropdown, select **nguyen-v's KiCad PCM repository**
5. Under **Plugins**, find **KiCad Library Manager** and click **Install**
6. Click **Apply Pending Changes**
7. Restart KiCad, then open the **PCB Editor**

On first PCB launch, wait ~30–60s while KiCad creates the plugin environment. The button then appears under **Tools → External Plugins → KiCad Library Manager** (and on the PCB toolbar).

#### Alternative: manual install

Copy or symlink the **entire** repo folder into the KiCad **IPC** plugins directory so that `plugin.json` is at:

```text
…/plugins/kicad_library_manager/plugin.json
```

KiCad IPC plugins directories below use KiCad 9. Replace `9.0` with `10.0` for
KiCad 10:

- **Linux**: `~/.local/share/kicad/9.0/plugins/`
- **macOS**: `~/Documents/KiCad/9.0/plugins/`
- **Windows**: `%USERPROFILE%\Documents\KiCad\9.0\plugins\`

Do **not** install into `scripting/plugins/` — that path is for legacy SWIG plugins and will not register this IPC plugin.

##### Linux / macOS (symlink recommended during development)

```bash
# Replace PLUGDIR with your KiCad IPC plugins directory.
PLUGDIR="$HOME/.local/share/kicad/9.0/plugins"
mkdir -p "$PLUGDIR"
ln -sfn "$(pwd)" "$PLUGDIR/kicad_library_manager"
```

##### Windows (copy recommended)

Copy this `kicad_library_manager/` folder into `%USERPROFILE%\Documents\KiCad\9.0\plugins\`.

Restart KiCad, open the **PCB Editor**, and wait for the first-time plugin environment setup.

#### Troubleshooting: no toolbar icon / empty External Plugins

Usually the plugin was found, but its Python environment failed to finish installing (empty venv / no `pip` / failed deps).

1. Confirm API is enabled (**Preferences → Plugins**).
2. Confirm you are in the **PCB Editor** (not Schematic).
3. Confirm install path contains `plugin.json` under `…/9.0/plugins/…` (not `scripting/plugins`).
4. For native Linux packages, run `sudo ./scripts/setup_linux.sh`, then:

```bash
./scripts/repair_plugin_env.sh
```

For a KiCad 10 AppImage, use its bundled interpreter instead:

```bash
./scripts/repair_plugin_env.sh --major 10 --python /path/to/bundled/python3 --skip-system-deps
```

5. Fully quit KiCad/PCB and reopen the PCB Editor.

The plugin env lives at:

- Linux: `~/.cache/kicad/9.0/python-environments/com.github.nguyen-v.kicad-library-manager/`
- macOS: `~/Library/Caches/kicad/9.0/python-environments/…`
- Windows: `%LOCALAPPDATA%\kicad\9.0\python-environments\…`

In PCB Editor → **Preferences → Plugins**, you can also right-click the plugin action → **Recreate Plugin Environment**.

---

### 2) Set up / select the database repo

You can use any GitHub repo that contains (or will contain) a KiCad library database layout:

- `Database/` (`db-*.csv`, `parts.sqlite`, `*.kicad_dbl`)
- `Requests/` (request JSON files)
- `Symbols/` and `Footprints/`

Recommended: add your database repo to each project as a submodule under `<project>/Libraries/...`.

---

### 3) Configure the plugin (Settings…)

Open the plugin, then click **Settings…** and set:

- **Local database path**: your local clone/submodule of the database repo
- **Repository URL** accepts a GitHub page URL such as `https://github.com/owner/repository`, GitHub shorthand or a Git remote. The field displays GitHub HTTPS links without `.git` and keeps SSH addresses as entered.
- **Branch** defaults to `main`. Pasting a GitHub branch link or `owner/repository@branch` fills both fields.
- **DBL filename**: the `Database/*.kicad_dbl` filename to use when initializing a new repo (existing repos can keep any name)

If you created an empty repo for your database, click:

- **Initialize database repo…** (safe-by-default: creates missing files only, never overwrites existing files)  
  It will add workflows + tools + seed files, then commit+push to `origin`.

---

### 3b) Configure KiCad libraries (DBL, symbols, footprints)

This plugin manages a *KiCad database repo*, but KiCad still needs to be told about the libraries it should use.

- **Add the database (DBL) as a Symbol Library**:
  - KiCad → **Preferences → Manage Symbol Libraries…**
  - Add a new library that points to your repo's `Database/*.kicad_dbl` (KiCad "Database Library" / DBL).
- **Add the dependent symbol + footprint libraries**:
  - KiCad → **Preferences → Manage Symbol Libraries…**: add the repo's symbol libraries under `Symbols/` (and any other symbol libraries your database rows reference).
  - KiCad → **Preferences → Manage Footprint Libraries…**: add the repo's footprint libraries under `Footprints/` (and any other footprint libraries your database rows reference).

### 3c) Generate a footprint

Open **Create footprint**, select a package and enter the dimensions from its drawing in millimetres. The field labels describe the direction of each measurement. Check the preview against the manufacturer's land pattern, particularly pin 1 and the exposed pad.

- **Calculation** controls how the pad dimensions are derived. The default `minmax` uses IPC-7351B-style calculations with component, fabrication and placement tolerances. `nominal` uses nominal dimensions and a separate set of solder joint goals. See [PCB Libraries' solder joint tables](https://www.pcblibraries.com/products/fpx/userguide/default.asp?ch=1.7).
- **Density** controls how much room the lands need. Choose Least, Nominal, Most or all three. The same package and density have the same automatic name under both calculation methods. Use the name override to keep both versions.
- **Exposed pad paste** offers windows with approximately 60% coverage, full coverage or no paste. For a via grid, set both counts above zero. The generated vias have a 0.25 mm drill and a 0.55 mm copper diameter. Check the paste and via pattern against the datasheet and fabrication process.
- **Grid pin names** skip I, O, Q, S, X and Z. Before replacing an older grid footprint, compare its pad numbers with the symbol and datasheet.

#### Optional 3D models

**Preview 3D** renders a temporary board with KiCad CLI. **Embed STEP model** adds a coloured model to each generated `.kicad_mod` file. No separate model directory is needed. Generation uses nominal in-plane dimensions and maximum height where available. Models are approximations for visualization and mechanical review.

The 37 surface-mount patterns support STEP. DIP, radial parts, mounting holes and solder bridges remain 2D. You can generate 2D footprints without installing any CAD packages.

For 3D, run these commands from the plugin folder using Python 3.12. On Linux or macOS use

```sh
python3.12 -m venv "$HOME/.kicad-library-manager/step"
"$HOME/.kicad-library-manager/step/bin/python" -m pip install -r kicad_footprint_generator/requirements-step.txt
```

On Windows use PowerShell

```powershell
py -3.12 -m venv "$HOME\.kicad-library-manager\step"
& "$HOME\.kicad-library-manager\step\Scripts\python.exe" -m pip install -r kicad_footprint_generator/requirements-step.txt
```

The plugin finds this environment automatically. To use an existing CAD environment, set `KICAD_LIBRARY_MANAGER_MODEL_PYTHON` to its Python executable before starting KiCad. If neither is configured, the worker uses the current Python interpreter.

For command-line generation, supply the same element JSON used by the Python generator. For example, from the plugin folder run

```sh
python -m kicad_footprint_generator.generate --kind soic --element element.json --out Demo.pretty --step
```

---

### 4) GitHub authentication (request submission)

The plugin submits request files using the GitHub API. This is separate from your normal
`git push`/`pull` credentials — the GitHub REST API requires its own token.

The plugin looks for a token in this order:

1. `GITHUB_TOKEN` or `KICAD_LIBRARY_MANAGER_GITHUB_TOKEN` environment variable
2. `gh auth token` (GitHub CLI)
3. GitHub CLI config file (`~/.config/gh/hosts.yml` on Linux/macOS, `%APPDATA%\GitHub CLI\hosts.yml` on Windows)

#### Option A: GitHub CLI (recommended)

Install the GitHub CLI (`gh`), then run `gh auth login` and follow the interactive prompts.

**Windows:**

```
winget install GitHub.cli
```

Or download the installer from [cli.github.com](https://cli.github.com/).

**macOS (Homebrew):**

```bash
brew install gh
```

**Linux (Debian/Ubuntu):**

```bash
sudo apt install gh
```

For other Linux distributions, see the [official install instructions](https://github.com/cli/cli/blob/trunk/docs/install_linux.md).

After installing, open a terminal and run:

```
gh auth login
```

Follow the browser-based login flow. Once complete, the plugin will find your token automatically.

#### Option B: personal access token (environment variable)

If you prefer not to install the GitHub CLI:

1. Go to [github.com/settings/tokens](https://github.com/settings/tokens)
2. Click **Generate new token (classic)**
3. Give it a name (e.g. "KiCad Library Manager") and check the **repo** scope
4. Click **Generate token** and copy it
5. Set it as an environment variable:
   - **Windows**: search "Environment Variables" in the Start menu → User variables → New → Name: `GITHUB_TOKEN`, Value: your token
   - **Linux / macOS**: add `export GITHUB_TOKEN="ghp_your_token_here"` to your `~/.bashrc` or `~/.zshrc`
6. Restart KiCad (it needs to pick up the new environment variable)

---

### 5) ODBC driver setup (required for KiCad DBL, not for the plugin UI)

KiCad's DBL uses an ODBC driver to read `Database/parts.sqlite`. Your DBL connection string expects the driver name:

- `SQLite3 ODBC Driver`

You can verify the registered driver list with:

```bash
odbcinst -q -d
```

#### Windows

Install the 64-bit SQLite ODBC driver:

- Download and run `sqliteodbc_w64.exe` from the upstream SQLite ODBC Driver page:  
  `http://www.ch-werner.de/sqliteodbc/`

After installing, the "SQLite3 ODBC Driver" name is typically available for ODBC connection strings.

#### Linux (Debian/Ubuntu)

Preferred (also installs IPC + preview packages):

```bash
sudo ./scripts/setup_linux.sh
```

ODBC-only:

```bash
sudo ./scripts/setup_odbc_linux.sh
```

This installs `unixodbc` + `libsqliteodbc` and registers the driver in `/etc/odbcinst.ini` under the name
`SQLite3 ODBC Driver`. The plugin will also offer to run this setup on first launch if the driver is missing.

#### macOS (Homebrew)

Run:

```bash
bash ./scripts/setup_odbc_macos.sh
```

This installs the Homebrew `sqliteodbc` formula (which depends on `unixodbc`) and registers the driver name
`SQLite3 ODBC Driver` in the unixODBC configuration. See Homebrew:

- `sqliteodbc`: `https://formulae.brew.sh/formula/sqliteodbc`
- `unixodbc`: `https://formulae.brew.sh/formula/unixodbc`

---

### 5b) Preview rendering dependencies (symbols / footprints)

The plugin’s symbol/footprint previews render SVGs and then rasterize them for display.
Bundled `wx.svg` handles this without an additional install. If it is unavailable,
the plugin can use `rsvg-convert`, Inkscape or ImageMagick as described below.

#### Linux

On Debian/Ubuntu, `sudo ./scripts/setup_linux.sh` already installs `librsvg2-bin`.
If previews still fail, install just the rasterizer:

```bash
sudo apt install librsvg2-bin
```

- Fedora: `sudo dnf install librsvg2-tools`
- Arch: `sudo pacman -S librsvg`

The plugin prompts to install missing preview tools when it detects the failure.

#### macOS (Homebrew)

```bash
brew install librsvg
```

Alternative:

```bash
brew install --cask inkscape
```

Restart KiCad after installing.

#### Windows

Install Inkscape and ensure `inkscape` is available on `PATH`, then restart KiCad.

---

### Status colors (icons)

- **Green**: up to date / clean
- **Yellow**: local changes or newly submitted requests not yet confirmed
- **Blue**: remote applied your request; sync needed
- **Red**: remote out-of-date vs your local
- **Gray**: unknown/stale (needs Fetch remote)

### KiCad 9 / 10 compatibility

- Uses the existing IPC API, pinned to `kicad-python==0.8.0`; no SWIG dependency.
- Selects the launching editor's config and matching CLI, follows nested library
  tables, and indexes packed or unpacked symbol libraries (including stock 10 symbols).
- Preview metadata workers now accept successful subprocess results correctly.
- KiCad 9 keeps its existing settings; KiCad 10 uses separate settings, pending
  requests, caches and instance lock. Select the database checkout in Settings
  when using a major for the first time. Database contents and formats are shared.
- Non-ASCII asset filenames no longer appear modified merely because Git quotes
  them differently. Request processing and footprint geometry calculations are unchanged.
- Python 3.9 and later are supported, including KiCad's bundled Mac interpreter.
  PCM compatibility is capped at 10.99 until KiCad 11 is qualified.

Run `python3 -m unittest discover -s tests` for discovery/version regressions.
Maintainers can build the same PCM payload used by release CI with
`python3 scripts/build_package.py`; local builds are marked Testing. A version
tag matching `library_manager.__version__` creates the stable release and updates
the existing PCM feed after the change is merged into main.
