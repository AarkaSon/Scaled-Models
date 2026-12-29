# Step-by-step: building the Scaled-Models structure in Abaqus/CAE 2024

This guide builds the scaled structure from your `Scaled-Models` AutoCAD
drawings in **SIMULIA Abaqus 2024**, and runs a **thermal + self-weight +
seismic** simulation.  Two routes are given:

* **Route A (fast, reproducible)** - run the supplied Python script.  ~2 min.
* **Route B (click-by-click)** - build the same model by hand in Abaqus/CAE.

Both produce the same model.  Route A is recommended for a defence because it
is parameterised and re-runnable.

---

## 0. What the model is

| | |
|---|---|
| Plan (outer) | 1030 x 877.5 mm |
| Wall thickness | 57.5 mm |
| Inner void | 915 x 762.5 mm |
| Side walls | 745.1 mm high, opening 762.5 x 687.5 mm |
| Front/back walls | 802.5 mm high (745.1 + 57.4 parapet), opening 915 x 745.1 mm |
| Base slab | 1030 x 877.5 x 57.5 mm |
| Door | 430 mm, centred |

See `geometry_from_drawings.md` for how each number was read off the drawings.

---

## Route A - run the script

```bash
# headless (recommended)
abaqus cae noGUI=scaled_model.py

# or watch it build in the GUI
abaqus cae scaled_model.py
```

What it does, in order:

1. creates the 9-box solid and merges it into one part (`Structure`);
2. assigns the material in `MAT` at the top of the file;
3. meshes with 25 mm quadratic tets (`C3D10` structural / `DC3D10` thermal);
4. runs a **steady-state heat transfer** job (`ScaledThermal`);
5. runs a **structural** job: gravity -> seismic -> modal (`ScaledStructural`);
6. prints a summary (max temperature, max stress, first natural frequencies).

Then render (GUI):

```bash
abaqus cae render_results.py
```

> **Material**: all properties are already set in the script as you
> specified — E = 28 GPa, ν = 0.22, oven-dry density = 1950 kg/m³,
> conductivity = 0.7 W/(m·K), volumetric specific heat = 1.62 MJ/(m³·K)
> (entered as 830.8 J/(kg·K)), CTE = 8×10⁻⁶/K — and the slab thickness is
> set to 57.5 mm.

---

## Route B - build it by hand in Abaqus/CAE 2024

### B.1 Start and units

1. Start **Abaqus/CAE 2024**.
2. `File > New Model Database`.  Save as `scaled_model.cae`.
3. Abaqus has no units - use a consistent set.  Use **m, N, Pa, kg, s, K**
   (the script uses this set; 1030 mm = 1.030 m).

### B.2 Create the part

The solid is a ring wall with openings.  The quickest exact way is to build it
from 9 boxes and merge them.

1. **Part module > Create Part**: name `box_00_slab`, 3D, Deformable, Solid,
   base feature **Extrusion**.  Approximate size `2`.
2. **Sketch**: `Sketch > Create Sketch`.  You are on the XY plane.
3. Draw the slab rectangle: `Sketch > Rectangle`, corners
   `(-0.515, -0.43875)` and `(0.515, 0.43875)`.  Done.
4. `Add > Extrusion`: depth `0.0575`.  OK.
5. Repeat for the remaining 8 boxes.  For a box whose base is at `z = z0`,
   create a **datum plane** first:
   `Part > Create Datum Plane > Principal Plane > XY`, offset `z0`;
   then sketch on that plane (right-click the datum plane > **Sketch**), draw the
   rectangle, and extrude the box height.

   | box | x0 | x1 | y0 | y1 | z0 | z1 |
   |-----|----|----|----|----|----|----|
   | lcol_f | -0.515 | -0.4575 | 0.38125 | 0.43875 | 0.0575 | 0.8026 |
   | lcol_b | -0.515 | -0.4575 | -0.43875 | -0.38125 | 0.0575 | 0.8026 |
   | llint | -0.515 | -0.4575 | -0.38125 | 0.38125 | 0.7450 | 0.8026 |
   | rcol_f | 0.4575 | 0.515 | 0.38125 | 0.43875 | 0.0575 | 0.8026 |
   | rcol_b | 0.4575 | 0.515 | -0.43875 | -0.38125 | 0.0575 | 0.8026 |
   | rlint | 0.4575 | 0.515 | -0.38125 | 0.38125 | 0.7450 | 0.8026 |
   | para_f | -0.515 | 0.515 | 0.38125 | 0.43875 | 0.8026 | 0.8600 |
   | para_b | -0.515 | 0.515 | -0.43875 | -0.38125 | 0.8026 | 0.8600 |

6. **Merge into one part**: `Assembly > Create Instance` for all 9 parts
   (Dependent).  Then merge the 9 instances into a single part named
   `Structure` with a **Geometry** (not Mesh) boolean merge - in the GUI this
   is the *Merge Instances* operation in the Assembly module; the script
   (Route A) does exactly this with `PartFromBooleanMerge`.  Delete the 9
   temporary instances/parts.  You now have a single solid.

   *(If you prefer one feature: extrude the outer rectangle 1030 x 877.5 to
   0.8600 m, then `Shape > Cut > Extrude` the inner void, the top middle and
   the two side openings.  The 9-box merge is simpler and less error-prone.)*

### B.3 Material

**Property module > Create Material** `ScaledModelMat`:

* **General > Density** = 1950 kg/m3 (oven-dry)
* **Mechanical > Elasticity > Elastic**: E = 28e9 Pa, nu = 0.22
* **Mechanical > Expansion**: isotropic, CTE = 8e-6 1/K, reference = 20
* **Thermal > Conductivity** = 0.7 W/(m.K)
* **Thermal > Specific Heat** = 830.8 J/(kg.K)  (from volumetric 1.62 MJ/(m3.K) / density 1950)

> Replace with your real material.  For a **thermal-only** material you only
> need Conductivity + Specific Heat.

**Property > Create Section** `StructureSec`: Homogeneous Solid, material
`ScaledModelMat`.  **Assign** it to the whole part.

### B.4 Assembly

`Assembly > Create Instance` of `Structure`, Dependent.  Keep the default
Cartesian datum coordinate system.

### B.5 Thermal analysis

1. **Step module > Create Step**: `Thermal`, procedure **Heat Transfer**,
   response **Steady state**.
2. **Load module > Create Boundary Condition** (in the Initial step):
   * `Hot`, category **Thermal**, type **Temperature**, select the inner faces
     (the faces bounding the inner void), magnitude `50`.
   * `Cold`, type **Temperature**, select all remaining (outer) faces,
     magnitude `0`.
3. **Mesh module**: seed the part at `0.025` m; `Mesh > Controls` = **Tet**;
   `Mesh > Element Type` = **DC3D10** (Standard); `Mesh > Mesh Part`.
4. **Job module > Create Job** `ScaledThermal`, model `Model-1`, **Submit**,
   then **Monitor**.  When it finishes, **Results**.

### B.6 Structural analysis (self-weight + seismic + modal)

Make a second model (`Model > Copy Model`, or change the element type in place).

1. **Step > Create Step**: `Gravity`, **Static, General**.
2. **Load > Create Load** in `Gravity`: category **Mechanical**, type
   **Gravity**, component 3 = `-9.81`.
3. **Step > Create Step**: `Seismic`, **Static, General** (after `Gravity`).
4. **Load > Create Load** in `Seismic`: type **Body Force**, component 1 =
   `-rho * a_design`.  Per IS 1893 (Part 1):2016, Jatani/Khurda (adjoining
   Bhubaneswar) is **Zone III, Z = 0.16**, and
   `a_design = (Z/2)·(I/R)·(Sa/g)·g = (0.16/2)·(1.0/1.0)·2.5·9.81 = 1.962 m/s²`
   (0.20 g), so component 1 = `-1950 * 1.962` = `-3825.9` (N/m3).
   (I = 1.0 ordinary importance; R = 1.0 elastic model — set R = 3/5 if you
   credit OMRF/SMRF ductility; Sa/g = 2.5 is the short-period plateau.)
5. **Step > Create Step**: `Modal`, procedure **Linear Perturbation >
   Frequency**, eigensolver **Lanczos**, number of eigenvalues `10`.
6. **Load > Create Boundary Condition** in `Initial`: **Displacement/Rotation**
   on the slab bottom face (z = 0), all DOF fixed (or use **Encastre**,
   `Create Boundary Condition > Mechanical > Encastre`).
7. **Mesh**: same seed, element type **C3D10**.
8. **Job > Create Job** `ScaledStructural`, **Submit**.

### B.7 Look at the results (rendering)

1. **Results** tab opens the ODB automatically.
2. `Plot Contours on Deformed Shape` for `S, Mises` and `U`.
3. `Report > Field Output` for exact maxima.
4. `File > Save As` / `Print` (choose **PNG**) to export figures for the slides.
5. For the modal step, use `Animate > Time History` to show the mode shapes.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `PartFromBooleanMerge` fails | make sure the 9 boxes share exact coordinates (no gaps).  Re-type the numbers. |
| Mesh fails on the merged part | use **Tet** (free) controls, or coarsen the seed to 0.04 m. |
| Thermal job says "no mass" | a heat-transfer step needs only conductivity + specific heat; remove Density if present. |
| Modal job has rigid-body modes | the base is not fixed - apply Encastre to the slab bottom face. |
| Units look wrong | Abaqus is unitless; everything above is m/N/Pa/kg/s/K. |
| Negative eigenvalues / noise | increase the mesh density or use C3D10 (already the default). |

---

## Files in this folder

| file | purpose |
|------|---------|
| `scaled_model.py` | build + solve (thermal and structural) |
| `render_results.py` | export contour PNGs from the ODBs |
| `geometry_from_drawings.md` | every dimension and how it was read |
| `scaled_model_seismic_rs.inp` | optional response-spectrum input template |
| `README.md` | quick start |
