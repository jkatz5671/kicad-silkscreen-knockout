# Silkscreen Knockout

A KiCad PCB Editor action plugin that subtracts one silkscreen from another.
Use it to print a caption, part label, or logo over a decorative silkscreen
graphic: instead of the foreground disappearing into the artwork, the artwork is
carved away under it so it reads as a gap in the ink.

![icon](icon.png)

Version 1.0.0. Targets KiCad 9/10 (`pcbnew` Python API); verified on KiCad 10.0.

## How it works

For every target shape on the affected silkscreen layer:

1. the shape is flattened to the polygon it actually prints (line width
   included),
2. each cut-out source is flattened to its printed outline — text to its stroke
   outline, a graphic/footprint to its filled/stroked shapes,
3. the cut-outs are subtracted from the shape with a polygon boolean
   subtraction,
4. any holes left by the cut are fractured into simple contours, and
5. the result is written back as filled polygons **in the same container**
   (inside the footprint for footprint graphics, on the board for board
   graphics).

Shapes a cut-out does not touch are left exactly as they were — only overlapping
primitives are rewritten. A cut-out only affects targets on its **own silkscreen
layer** (front silk carves front silk), because silkscreen ink is per side. The
cut-out sources themselves are **never modified**: whatever you punch with stays
exactly where it is, and an item that is both selected as a carrier and checked
as a cut-out is excluded from the target set.

## Install

The plugin is a legacy `pcbnew.ActionPlugin` and lives in the KiCad user
*scripting plugins* directory. The release zip contains the plugin folder plus
installers.

### Quick install from the release zip

1. Close KiCad.
2. Run the installer for your platform (the version argument is optional and
   defaults to `10.0`):

   ```sh
   # macOS / Linux
   ./install.sh 10.0
   ```

   ```powershell
   # Windows PowerShell
   powershell -ExecutionPolicy Bypass -File install.ps1 10.0
   ```

3. Restart KiCad. The plugin appears as **Silkscreen Knockout** under
   **Tools ▸ External Plugins** (category "Silkscreen") and as a toolbar button.

The installer copies the whole `silkscreen-knockout` folder into the
versioned scripting-plugins directory. The folder name deliberately uses
underscores/hyphens and **no dots**: KiCad imports each plugin folder as a Python
package, so a dot would be read as a package path and the plugin would silently
fail to load.

### Manual install

Copy the `silkscreen-knockout` folder into the `scripting/plugins`
directory for your KiCad version:

| Platform | Default path |
| --- | --- |
| Linux | `~/.local/share/kicad/<version>/scripting/plugins/` |
| macOS | `~/Documents/KiCad/<version>/scripting/plugins/` |
| Windows | `%HOME%\Documents\KiCad\<version>\scripting\plugins\` |

For example, on macOS with KiCad 10.0:

```
~/Documents/KiCad/10.0/scripting/plugins/silkscreen-knockout/
    __init__.py
    icon.png
    LICENSE
    README.md
```

Note this is *not* the `~/Documents/KiCad/<version>/plugins/` directory — that
one is for the newer `plugin.json` / IPC plugin format, which does not load
legacy `pcbnew.ActionPlugin` classes.

## Usage

1. Select the item(s) you want to keep visible (the cut-out sources) **and**, if
   you want to limit the scope, the footprint(s)/graphic(s) to carve.
2. Run **Silkscreen Knockout**.
3. In the dialog, check any selected footprint/graphic that should be a
   **cut-out source** (unchecked items are the targets). Text is always a cut-out
   source. Set the clearance and click **OK**.

Selection rules:

| Selected item | Default role | Notes |
| --- | --- | --- |
| Text / text box / field, on `F.SilkS` or `B.SilkS` | **cut-out source** | always; hidden fields are ignored |
| Footprint | **target** | check it in the dialog to use its silkscreen as a cut-out source |
| Board graphic (`gr_line`, `gr_poly`, …) on `F.SilkS` / `B.SilkS` | **target** | check it to use it as a cut-out source |

Common tasks:

- **Text over a graphic** — select the text and the graphic; leave the graphic
  unchecked. (Text is the cut-out.)
- **One graphic out of another** — select both graphics and check the one to
  subtract.
- **A logo footprint punched into a filled area** — select the logo footprint
  and the filled graphic; check the logo footprint as the cut-out source.

Dialog options:

- **Checklist** — selected footprints/graphics; checked = subtract them from the
  targets. Checked (cut-out) items are never carved themselves.
- **Clearance (mm)** — inflate the cut-outs by this much before subtracting, so a
  margin of bare board remains around them. `0` cuts exactly at the outline;
  negative and non-numeric values are rejected.
- **Also carve under each footprint's own visible text** — additionally treat the
  reference/value (and other visible fields) of each target footprint as a
  cut-out source.
- **Carve all footprints on the board** — ignore the target selection and carve
  every footprint **except the cut-out sources** (defaults on when no target is
  selected).

## Limitations / notes

- **Destructive, and not on the undo stack.** Python plugins edit the board
  directly; KiCad's undo does not record the change. Save or reload the board if
  the result is not what you wanted.
- **Cut-out sources are never modified** — this holds for text, board graphics,
  and whole footprints, including when **Carve all footprints** is enabled (a
  footprint you punch with is excluded from the target list, and a graphic used
  as a cut-out is never rewritten even if its parent footprint is a target).
- **Primitives become polygons.** A carved shape is replaced by filled polygon
  (`gr_poly`) items; the original arcs/rectangles/etc. are not preserved. Only
  shapes a cut-out actually overlaps are replaced.
- Curved geometry is flattened at ~5 µm; the result is printed, not re-editable
  as a curve.
- A cut-out only affects targets on the same silkscreen layer.
- A footprint used as a cut-out contributes its **silkscreen graphics and its
  visible fields** (reference/value/user fields) that are on a silkscreen layer.
  Pads are not included.
- A **text box** contributes its text strokes; its border and background are not
  part of the cut-out.
- **Dimensions are ignored** (they are not text cut-outs or silk primitives).
- **Hidden fields are ignored** — visibility is respected on both cut-out and
  `own_text` paths.
- A carved target inside a footprint stays inside that footprint; a carved
  board-level graphic stays on the board. Replacement shapes lose any group
  membership the original had.

## Compatibility

Targets KiCad 9/10 (`pcbnew` Python API). Verified on KiCad 10.0. Only
`__init__.py` is needed: this is a legacy `pcbnew.ActionPlugin`, discovered from
the scripting-plugins directory. (`plugin.json` is not shipped because this
plugin runs in-process against the board via `pcbnew`, not as the IPC/`exec`
action the manifest describes.)

## License

Copyright (C) 2026 jkatz5671. Licensed under the GNU General Public License,
version 3 only (GPL-3.0-only). See the [LICENSE](LICENSE) file distributed
with this plugin.
