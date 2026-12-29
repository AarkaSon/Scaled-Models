# Geometry decoded from the Scaled-Models AutoCAD drawings

All values below were extracted directly from the vector geometry and the
dimension text of the PDFs in the repository root (they are AutoCAD exports,
in **mm**).  The Abaqus model in `scaled_model.py` uses these values converted
to metres.

## How the numbers were recovered

Each PDF is a vector drawing.  For every view the script extracted

* the dimension text with its `(x, y)` position, and
* every line segment with its endpoints.

Matching a dimension label to the pair of object lines it dimensions gives the
**mm-per-point scale** of that view; the scale then converts every line to mm.
The recovered scales cross-check each other, e.g.

| view | graphic distance | labelled distance | implied scale |
|------|------------------|-------------------|---------------|
| Front view  | 269.4 pt | 1030 mm | 3.823 mm/pt |
| Front view  | 239.4 pt | 915 mm  | 3.823 mm/pt |
| Side view   | 312.8 pt | 877.5 mm | 2.8065 mm/pt |
| Side view   | 265.7 pt | 745.1 mm | 2.804 mm/pt |
| Side view   | 20.45 pt | 57.4 mm | 2.807 mm/pt |
| Top view    | 278.1 pt | 1030 mm | 3.704 mm/pt |
| Top view    | 247.0 pt | 915 mm  | 3.704 mm/pt |
| Top view    | 236.9 pt | 877.5 mm | 3.704 mm/pt |

Because several independent labels in the same view give the same scale, the
decoded dimensions are self-consistent.

## Decoded dimensions (mm)

| Item | Value |
|------|-------|
| Plan, outer | **1030 x 877.5** |
| Wall thickness | **57.5** |
| Inner void | **915 x 762.5** |
| Side wall | length 877.5, height **745.1** |
| Side wall opening | **762.5 x 687.5** |
| Front / back wall | length **1030**, height **802.5** |
| Front / back opening | **915 x 745.1** |
| Parapet above side walls | **57.4** |
| Door (centred) | **430** wide (200+100+430+100+200 = 1030) |
| Element inside front opening | **300** wide, **525** high, 132.5 from inner edge |
| Base slab | rectangular, steps/offsets 142.5, 92.5, 387.9, 577.5 |

## What the structure is

Reading the views together:

* a **rectangular ring wall** (57.5 thick) on a **base slab**;
* the **side walls are lower** (745.1) and have a large opening (762.5 x 687.5);
* the **front and back walls are higher** (802.5 = 745.1 + 57.4 parapet) and are
  essentially two 57.5 columns + a 57.4 deep lintel/parapet;
* a 430 mm door is centred in the front elevation.

That is exactly the solid built by `scaled_model.py`.

## Assumptions to confirm before the defence

These are the only places where the drawings are ambiguous:

1. **Base slab thickness** is not dimensioned in the top view; the user has
   specified **57.5 mm** (equal to the wall thickness), and the model uses
   that value (`SLAB_T` in `scaled_model.py`).
2. **Base slab plan** is taken as the wall footprint (1030 x 877.5).  The
   "Base Slab" drawing shows a stepped outline; if the real slab is larger or
   stepped, edit the `slab` box in `BOXES`.
3. **Parapet**: the front view (802.5) is 57.4 taller than the side view
   (745.1); the model treats that as a front/back parapet.  If it is instead a
   57.4 thick roof slab, set `H_PARA = 0` and close the top with a slab.
4. **Openings**: the door (430) and the 300 x 525 element are treated as
   openings / panels.  If they are solid infill panels, tell me and the model
   will be changed.
5. The **photo** you mentioned is not in the repository; if it shows a
   different roof / parapet / slab, send it and the geometry will be updated.
