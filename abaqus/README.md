# Scaled-Models - Abaqus 2024 model

Ready-to-run Abaqus/CAE 2024 model of the scaled structure in this repository,
built from the AutoCAD drawings in the repo root.

## Quick start

```bash
# 1. build + solve  (thermal + self-weight + seismic + modal)
abaqus cae noGUI=scaled_model.py

# 2. render contour figures (GUI mode)
abaqus cae render_results.py
```

Outputs: `ScaledThermal.odb`, `ScaledStructural.odb`, and
`thermal_temperature.png`, `structural_stress.png`, `modal_mode1.png`.

## What is modelled

| item | value |
|------|-------|
| plan | 1030 x 877.5 mm |
| wall thickness | 57.5 mm |
| side walls | 745.1 mm high, opening 762.5 x 687.5 mm |
| front/back | 802.5 mm high (745.1 + 57.4 parapet), opening 915 x 745.1 mm |
| base slab | 1030 x 877.5 x 57.5 mm |

## Analyses

1. **Heat transfer** - steady state, inner surfaces 50 °C, outer 0 °C
   (the specified 0–50 °C range).
2. **Static** - self-weight (gravity) + equivalent-static seismic per
   IS 1893 (Part 1):2016 Zone III (Z = 0.16 for Jatani/Khurda–Bhubaneswar):
   design acceleration (Z/2)·(I/R)·(Sa/g)·g = 0.20 g with I = R = 1.0,
   Sa/g = 2.5 (all editable in `scaled_model.py`).
3. **Modal** - 10 natural frequencies / mode shapes.

## Before the defence

All material properties are already set in `scaled_model.py` as specified:
E = 28 GPa, nu = 0.22, oven-dry density = 1950 kg/m³, conductivity =
0.7 W/(m·K), volumetric specific heat = 1.62 MJ/(m³·K) (entered as
830.8 J/(kg·K)), CTE = 8×10⁻⁶/K, and slab thickness = 57.5 mm.
`geometry_from_drawings.md` lists the remaining geometry assumptions.

## Files

* `scaled_model.py` - build + solve (parameterised)
* `render_results.py` - export contour PNGs
* `scaled_model_guide.md` - click-by-click Abaqus/CAE 2024 guide
* `geometry_from_drawings.md` - every dimension and how it was read
* `scaled_model_seismic_rs.inp` - optional response-spectrum input template
