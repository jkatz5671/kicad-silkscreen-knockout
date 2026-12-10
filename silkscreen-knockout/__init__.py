# Copyright (C) 2026 jkatz5671
# SPDX-License-Identifier: GPL-3.0-only

"""Silkscreen Knockout — carve one silkscreen out of another.

A KiCad PCB Editor action plugin. Select what you want to keep visible — text
and/or silkscreen graphics — and the footprints/graphics they should be carved
out of. The plugin subtracts the cut-outs' printed outlines from the overlapping
silkscreen, so a caption or a logo prints as a gap in the artwork instead of
being lost in it.

The cut is a true polygon boolean subtraction: every silkscreen shape on the
affected layer is flattened to its printed outline, the cut-out sources are
flattened to their printed outlines (text to its stroke), the sources are
subtracted, and the result is written back as filled polygons in the same
container (footprint or board). Primitives the cut-outs do not touch are left
exactly as they were, and the cut-out sources themselves are never modified.

See README.md in this directory for installation and usage.
"""

import math
import os

import pcbnew

__version__ = "1.0.0"

# Silkscreen layers. Ink is per side, so a cut-out only ever affects targets on
# its own layer.
_SILK_LAYERS = (pcbnew.F_SilkS, pcbnew.B_SilkS)

# Curve flattening error for the boolean operations (~5 µm, KiCad's own default
# order of magnitude for outline processing).
_MAX_ERROR = pcbnew.FromMM(0.005)

_LAYER_NAMES = {pcbnew.F_SilkS: "F.SilkS", pcbnew.B_SilkS: "B.SilkS"}

_SHAPE_NAMES = {
    pcbnew.SHAPE_T_SEGMENT: "line",
    pcbnew.SHAPE_T_RECTANGLE: "rectangle",
    pcbnew.SHAPE_T_ARC: "arc",
    pcbnew.SHAPE_T_CIRCLE: "circle",
    pcbnew.SHAPE_T_BEZIER: "curve",
    pcbnew.SHAPE_T_POLY: "polygon",
}


# --------------------------------------------------------------------------- #
# Classification
# --------------------------------------------------------------------------- #

def _silk_layer(item):
    """Return the item's layer if it is a silkscreen layer, else None."""
    layer = item.GetLayer()
    return layer if layer in _SILK_LAYERS else None


def _is_text(item):
    """True for anything that renders as text strokes."""
    # PCB_FIELD subclasses PCB_TEXT; PCB_DIMENSION_BASE also subclasses PCB_TEXT,
    # but a dimension is not a plain text cut-out. PCB_TEXTBOX subclasses
    # PCB_SHAPE but carries text, so check it explicitly.
    return (isinstance(item, (pcbnew.PCB_TEXT, pcbnew.PCB_TEXTBOX))
            and not isinstance(item, pcbnew.PCB_DIMENSION_BASE))


def _is_silk_primitive(item):
    """True for a printable (non-text) silkscreen graphic."""
    return (isinstance(item, pcbnew.PCB_SHAPE)
            and not isinstance(item, pcbnew.PCB_TEXTBOX)
            and _silk_layer(item) is not None)


def _item_key(item):
    """Stable identity for a board item.

    SWIG hands out a fresh Python wrapper on every call, so object identity
    cannot be used to match an item returned by GetFootprints() against a stored
    selection item; the KIID can.
    """
    try:
        return item.m_Uuid.AsString()
    except Exception:
        return repr(item)


def _partition(items):
    """Split a selection into (cut-out texts, silk carriers).

    A "carrier" is a footprint or a board graphic that can play either role
    (target or cut-out source); the role is chosen in the dialog.
    """
    texts, carriers = [], []
    for item in items:
        if _is_text(item):
            # Hidden fields do not print, so they must not punch anything.
            if (_silk_layer(item) is not None
                    and not (isinstance(item, pcbnew.PCB_FIELD)
                             and not item.IsVisible())):
                texts.append(item)
        elif isinstance(item, pcbnew.FOOTPRINT):
            carriers.append(item)
        elif _is_silk_primitive(item):
            carriers.append(item)
    return texts, carriers


def _carrier_label(item):
    """Human-readable label for a carrier in the options dialog."""
    if isinstance(item, pcbnew.FOOTPRINT):
        return "Footprint %s" % item.GetReferenceAsString()
    kind = _SHAPE_NAMES.get(item.GetShape(), "graphic")
    return "%s on %s" % (kind.capitalize(), _LAYER_NAMES.get(item.GetLayer(), "silk"))


def _footprints_except(board, exclude_keys):
    """All board footprints whose KIID is not in `exclude_keys`."""
    return [f for f in board.GetFootprints() if _item_key(f) not in exclude_keys]


# --------------------------------------------------------------------------- #
# Geometry
# --------------------------------------------------------------------------- #

def _shape_polygon(shape, layer):
    """Flatten one printed silkscreen shape into a polygon set."""
    poly = pcbnew.SHAPE_POLY_SET()
    shape.TransformShapeToPolygon(poly, layer, 0, _MAX_ERROR, pcbnew.ERROR_INSIDE)
    return poly


def _add_primitive(cutters, shape):
    """Add a printable silk graphic's outline to the per-layer cutter set."""
    if _is_silk_primitive(shape):
        layer = shape.GetLayer()
        shape.TransformShapeToPolygon(cutters[layer], layer, 0, _MAX_ERROR,
                                      pcbnew.ERROR_INSIDE)


def _add_text(cutters, text):
    """Add a text item's printed stroke outline to the per-layer cutter set."""
    layer = _silk_layer(text)
    if layer is not None:
        text.TransformTextToPolySet(
            cutters[layer], 0, _MAX_ERROR, pcbnew.ERROR_INSIDE)


def _collect_cutters(texts, footprint_cutters, graphic_cutters, clearance_mm):
    """Build {layer: polygon} of everything that must stay visible."""
    cutters = {layer: pcbnew.SHAPE_POLY_SET() for layer in _SILK_LAYERS}

    for text in texts:
        _add_text(cutters, text)

    for footprint in footprint_cutters:
        for shape in footprint.GraphicalItems():
            # A footprint text box carries text; treat it as text, not as a
            # stroked border, matching the board-level text-box behavior.
            if isinstance(shape, pcbnew.PCB_TEXTBOX):
                _add_text(cutters, shape)
            else:
                _add_primitive(cutters, shape)
        # A footprint's visible silk text prints too, so a footprint used as a
        # cut-out must include it.
        for field in footprint.GetFields():
            if field.IsVisible():
                _add_text(cutters, field)

    for shape in graphic_cutters:
        _add_primitive(cutters, shape)

    # Overlapping primitives (a stroked rectangle expands to four overlapping
    # outlines, for example) are only equivalent to their union after cleanup.
    for poly in cutters.values():
        if poly.OutlineCount() > 1:
            poly.Simplify()

    if clearance_mm > 0:
        amount = pcbnew.FromMM(clearance_mm)
        for poly in cutters.values():
            if poly.OutlineCount():
                poly.Inflate(amount, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,
                             _MAX_ERROR, True)

    return {layer: poly for layer, poly in cutters.items()
            if poly.OutlineCount()}


def _carve(container, shape, cutter):
    """Subtract `cutter` from one target shape in place.

    Returns True if the shape was rewritten (i.e. a cut-out actually overlapped).
    """
    layer = shape.GetLayer()
    original = _shape_polygon(shape, layer)
    if original.OutlineCount() == 0:
        return False
    if not original.BBox().Intersects(cutter.BBox()):
        return False

    result = pcbnew.SHAPE_POLY_SET(original)
    result.BooleanSubtract(cutter)
    if result.Area() >= original.Area() - 1.0:      # no overlap; leave untouched
        return False

    # A subtraction can leave holes; fracture them into simple contours so each
    # becomes a single, hole-free filled polygon.
    result.Fracture(True)
    for i in range(result.OutlineCount()):
        chain = result.Outline(i)
        if chain.PointCount() < 3:
            continue
        poly = pcbnew.SHAPE_POLY_SET()
        poly.AddOutline(chain)
        new_shape = pcbnew.PCB_SHAPE(container)
        new_shape.SetShape(pcbnew.SHAPE_T_POLY)
        new_shape.SetLayer(layer)
        new_shape.SetWidth(0)
        new_shape.SetFilled(True)
        new_shape.SetPolyShape(poly)
        container.Add(new_shape)

    container.Remove(shape)
    return True


def knockout(board, texts, footprint_cutters, graphic_cutters,
             footprint_targets, graphic_targets, clearance_mm=0.0):
    """Carve the cut-out sources out of the target silkscreen.

    Cut-out sources are text items, whole footprints, or board graphics. Only
    `*_targets` are modified; the cut-out sources are never touched. Returns the
    number of target shapes that were rewritten.
    """
    cutters = _collect_cutters(texts, footprint_cutters, graphic_cutters,
                               clearance_mm)
    if not cutters:
        return 0

    # Nothing that is used as a cut-out may be carved, including a graphic that
    # happens to live inside a target footprint or the item that is both a
    # selected carrier and a checked cut-out source.
    protected = {_item_key(text) for text in texts}
    for footprint in footprint_cutters:
        protected.add(_item_key(footprint))
        protected.update(_item_key(shape)
                         for shape in footprint.GraphicalItems())
    protected.update(_item_key(shape) for shape in graphic_cutters)

    carved = 0
    target_footprint_keys = set()
    for footprint in footprint_targets:
        key = _item_key(footprint)
        if key in protected:
            continue
        target_footprint_keys.add(key)
        for shape in list(footprint.GraphicalItems()):
            if _item_key(shape) in protected:
                continue
            layer = _silk_layer(shape)
            if (_is_silk_primitive(shape) and layer in cutters
                    and _carve(footprint, shape, cutters[layer])):
                carved += 1
    for shape in graphic_targets:
        if _item_key(shape) in protected:
            continue
        # A graphic selected separately from its parent footprint is already
        # handled by the footprint loop; carving it again would use a stale
        # wrapper after the footprint pass replaced it.
        parent = shape.GetParentFootprint()
        if parent is not None and _item_key(parent) in target_footprint_keys:
            continue
        layer = _silk_layer(shape)
        container = parent if parent is not None else board
        if (_is_silk_primitive(shape) and layer in cutters
                and _carve(container, shape, cutters[layer])):
            carved += 1
    return carved


# --------------------------------------------------------------------------- #
# User interface
# --------------------------------------------------------------------------- #

def _parent_window():
    try:
        import wx
        window = wx.GetActiveWindow()
        while window is not None:
            if isinstance(window, wx.Frame):
                return window
            window = window.GetParent()
        frames = [w for w in wx.GetTopLevelWindows() if isinstance(w, wx.Frame)]
        return frames[0] if frames else None
    except Exception:
        return None


def _selected_items():
    """Items selected in the PCB editor, or [] if the selection is unreadable."""
    try:
        return list(pcbnew.GetCurrentSelection())
    except Exception:
        return []


def _ask_options(carriers):
    """Show the options dialog. Returns a dict, or None if cancelled."""
    import wx

    labels = [_carrier_label(c) for c in carriers]

    dlg = wx.Dialog(_parent_window(), title="Silkscreen Knockout",
                    style=wx.DEFAULT_DIALOG_STYLE)
    outer = wx.BoxSizer(wx.VERTICAL)

    hint = wx.StaticText(dlg, label=(
        "Text is always a cut-out source. Check any footprint or graphic below to "
        "subtract it too; unchecked items are carved (the targets). Cut-out "
        "sources are never modified."))
    hint.Wrap(420)
    outer.Add(hint, 0, wx.ALL, 12)

    checklist = wx.CheckListBox(dlg, choices=labels)
    if labels:
        checklist.SetMinSize(wx.Size(420, min(180, 22 * len(labels) + 8)))
    else:
        checklist.SetMinSize(wx.Size(420, 40))
        checklist.Disable()
    outer.Add(checklist, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 12)

    grid = wx.FlexGridSizer(3, 2, 8, 12)
    grid.AddGrowableCol(1, 1)

    grid.Add(wx.StaticText(dlg, label="Clearance (mm)"), 0,
             wx.ALIGN_CENTER_VERTICAL)
    clearance = wx.TextCtrl(dlg, value="0.0")
    grid.Add(clearance, 0)

    own_text = wx.CheckBox(
        dlg, label="Also carve under each footprint's own visible text "
                   "(reference / value)")
    own_text.SetValue(False)
    grid.Add(wx.StaticText(dlg, label=""), 0)
    grid.Add(own_text, 1, wx.EXPAND)

    carve_all = wx.CheckBox(
        dlg, label="Carve all footprints on the board (ignore the target selection)")
    carve_all.SetValue(not labels)      # default when no target carrier is selected
    grid.Add(wx.StaticText(dlg, label=""), 0)
    grid.Add(carve_all, 1, wx.EXPAND)

    outer.Add(grid, 0, wx.EXPAND | wx.ALL, 12)
    outer.Add(dlg.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL),
              0, wx.EXPAND | wx.ALL, 12)
    dlg.SetSizerAndFit(outer)

    try:
        while True:
            if dlg.ShowModal() != wx.ID_OK:
                return None
            try:
                clearance_mm = float(clearance.GetValue())
            except ValueError:
                clearance_mm = None
            if (clearance_mm is not None and math.isfinite(clearance_mm)
                    and clearance_mm >= 0):
                break
            wx.MessageBox("Clearance must be a non-negative number.",
                          "Silkscreen Knockout", wx.OK | wx.ICON_ERROR,
                          dlg.GetParent())
        return {
            "cutout_indices": [i for i in range(checklist.GetCount())
                               if checklist.IsChecked(i)],
            "clearance_mm": clearance_mm,
            "own_text": own_text.GetValue(),
            "all_footprints": carve_all.GetValue(),
        }
    finally:
        dlg.Destroy()


# --------------------------------------------------------------------------- #
# Plugin
# --------------------------------------------------------------------------- #

class SilkKnockout(pcbnew.ActionPlugin):
    def defaults(self):
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.name = "Silkscreen Knockout"
        self.category = "Silkscreen"
        self.description = ("Carve one silkscreen out of another: subtract text, "
                            "footprints or board graphics from overlapping silk")
        self.show_toolbar_button = True
        self.icon_file_name = os.path.join(plugin_dir, "icon.png")
        self.dark_icon_file_name = self.icon_file_name

    def Run(self):
        import wx

        parent = _parent_window()
        board = pcbnew.GetBoard()
        if board is None:
            wx.MessageBox("No board is open.", "Silkscreen Knockout",
                          wx.OK | wx.ICON_ERROR, parent)
            return

        items = _selected_items()
        texts, carriers = _partition(items)

        opts = _ask_options(carriers)
        if opts is None:
            return

        cutout = set(opts["cutout_indices"])
        cutter_carriers = [carriers[i] for i in sorted(cutout)]
        # Cut-out sources must never be carved, even by the "all footprints" scope.
        cutout_keys = {_item_key(c) for c in cutter_carriers}
        target_carriers = [c for i, c in enumerate(carriers) if i not in cutout]

        footprint_cutters = [c for c in cutter_carriers
                             if isinstance(c, pcbnew.FOOTPRINT)]
        graphic_cutters = [c for c in cutter_carriers
                           if not isinstance(c, pcbnew.FOOTPRINT)]
        target_fps = [c for c in target_carriers
                      if isinstance(c, pcbnew.FOOTPRINT)]
        target_graphics = [c for c in target_carriers
                           if not isinstance(c, pcbnew.FOOTPRINT)]

        if opts["all_footprints"] or not (target_fps or target_graphics):
            target_fps = _footprints_except(board, cutout_keys)

        cutout_texts = list(texts)
        if opts["own_text"]:
            for footprint in target_fps:
                for field in footprint.GetFields():
                    if field.IsVisible():
                        cutout_texts.append(field)

        has_cutouts = bool(cutout_texts or footprint_cutters or graphic_cutters)
        if not has_cutouts:
            wx.MessageBox("Select the text or silkscreen you want to keep visible, "
                          "then run the plugin again.", "Silkscreen Knockout",
                          wx.OK | wx.ICON_INFORMATION, parent)
            return
        if not target_fps and not target_graphics:
            wx.MessageBox("Nothing to carve.", "Silkscreen Knockout",
                          wx.OK | wx.ICON_INFORMATION, parent)
            return

        wx.BeginBusyCursor()
        try:
            carved = knockout(board, cutout_texts, footprint_cutters,
                              graphic_cutters, target_fps, target_graphics,
                              opts["clearance_mm"])
        finally:
            wx.EndBusyCursor()
        pcbnew.Refresh()

        if carved:
            wx.MessageBox("Carved %d silkscreen shape%s."
                          % (carved, "" if carved == 1 else "s"),
                          "Silkscreen Knockout", wx.OK | wx.ICON_INFORMATION,
                          parent)
        else:
            wx.MessageBox("No overlapping silkscreen found — nothing changed.",
                          "Silkscreen Knockout", wx.OK | wx.ICON_INFORMATION,
                          parent)


SilkKnockout().register()
