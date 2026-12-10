# Silkscreen Knockout 1.0.0

KiCad PCB Editor action plugin. Boolean-subtracts one silkscreen from another:
select text and/or silkscreen graphics to keep visible, and the plugin carves
their printed outlines out of the overlapping artwork. Cut-out sources are never
modified.

Full usage, behavior, and limitations: `silkscreen-knockout/README.md`.

## Quick install

Close KiCad first.

### macOS / Linux

```sh
./install.sh 10.0
```

### Windows (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1 10.0
```

The argument is the KiCad version directory; omit it to use `10.0`. The script
copies `silkscreen-knockout/` into the user scripting-plugins directory
and replaces an existing copy.

Restart KiCad. **Silkscreen Knockout** appears under **Tools ▸ External
Plugins** (category "Silkscreen") and as a toolbar button.

## Manual install

Copy the `silkscreen-knockout` folder into the `scripting/plugins`
directory for the KiCad version you use:

| Platform | Default path |
| --- | --- |
| Linux | `~/.local/share/kicad/<version>/scripting/plugins/` |
| macOS | `~/Documents/KiCad/<version>/scripting/plugins/` |
| Windows | `%HOME%\Documents\KiCad\<version>\scripting\plugins\` |

Do not rename the folder to contain a dot: KiCad imports plugin folders as
Python packages, and a dot is interpreted as a package path.

## Contents

```
kicad-silkscreen-knockout/
    README.md                       this file
    LICENSE                         GPL-3.0-only
    install.sh                      macOS/Linux installer
    install.ps1                     Windows installer
    silkscreen-knockout/
        __init__.py                 plugin (legacy pcbnew.ActionPlugin)
        icon.png                    toolbar icon
        LICENSE                     GPL-3.0-only
        README.md                   usage and limitations
```

## Compatibility

KiCad 9 and 10 (`pcbnew` Python API). Verified on KiCad 10.0.4. This is a legacy
Python action plugin; `plugin.json` is intentionally not included.

## Known limitations

- Edits are direct `pcbnew` changes and are **not on the undo stack**.
- Carved shapes are rewritten as filled polygons; the original primitive type is
  not preserved.
- Text boxes contribute their text strokes, not their border/background.
- Dimensions and hidden fields are ignored.
- A cut-out only affects the same silkscreen layer.

## License

Copyright (C) 2026 jkatz5671.

This project is licensed under the GNU General Public License, version 3
only (GPL-3.0-only). See [LICENSE](LICENSE).
