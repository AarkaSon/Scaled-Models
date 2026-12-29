"""
Scaled-Models : Abaqus/CAE 2024 build + solve script
====================================================

Builds the scaled structure shown in the AutoCAD drawings in this repository
(3D-Model.pdf, Front/Back/Side/Top views, Base Slab) and runs:

  1. A steady-state HEAT TRANSFER analysis   (thermal loading / gradient)
  2. A STRUCTURAL analysis                    (self-weight + seismic + modal)

The geometry is fully parametric -- every dimension comes from the drawing
dimension labels and is listed in geometry_from_drawings.md.

Units:  metre, newton, pascal, kilogram, second, kelvin  (consistent SI).

Run (headless, recommended):
    abaqus cae noGUI=scaled_model.py

Run (GUI, watch it build):
    abaqus cae scaled_model.py

Render contour plots afterwards (GUI):
    abaqus cae render_results.py
"""

from __future__ import print_function

import os
import sys

from abaqus import mdb
from abaqusConstants import (
    ANALYSIS,
    CARTESIAN,
    CONSTANTVOLUME,
    C3D10,
    DC3D10,
    DEFORMABLE_BODY,
    GEOMETRY,
    ISOTROPIC,
    LANCZOS,
    OFF,
    ON,
    ODB,
    PERCENTAGE,
    SIDE1,
    STANDARD,
    STEADY_STATE,
    TET,
    THREE_D,
    XYPLANE,
)
import mesh
import regionToolset
from odbAccess import openOdb

# ----------------------------------------------------------------------------
# 1. MATERIAL  (all values specified by the user for their model material)
# ----------------------------------------------------------------------------
# Specific heat: the user's value is volumetric, 1.62 MJ/(m^3.K).  Abaqus
# needs the mass specific heat [J/(kg.K)] = volumetric value / density
# = 1.62e6 / 1950 = 830.8 J/(kg.K), written below as an expression so it
# stays consistent if the density is changed.

MAT = {
    "name": "ScaledModelMat",
    "E": 28.0e9,          # Young's modulus            [Pa]
    "NU": 0.22,           # Poisson's ratio            [-]
    "RHO": 1950.0,        # oven-dry density           [kg/m^3]
    "K": 0.7,             # thermal conductivity       [W/(m.K)]
    "CP": 1.62e6 / 1950.0,  # specific heat [J/(kg.K)] = 830.8 (from 1.62 MJ/(m^3.K) / RHO)
    "CTE": 8.0e-6,        # thermal expansion coeff.   [1/K]
    "T_REF": 20.0,        # stress-free reference temp [K]
}

# ----------------------------------------------------------------------------
# 2. ANALYSIS PARAMETERS
# ----------------------------------------------------------------------------
T_HOT = 50.0        # inner (hot side) temperature       [deg C]
T_COLD = 0.0        # outer (cold side) temperature      [deg C]
GRAVITY = 9.81      # gravity magnitude                  [m/s^2]
# --- Seismic design acceleration per IS 1893 (Part 1):2016 ------------------
# Jatani / Khurda (adjoining Bhubaneswar, Mahanadi-valley belt) is in
# Seismic Zone III, zone factor Z = 0.16 (Annex E; most of interior Odisha
# is Zone II, Z = 0.10).  Design acceleration (Cl. 7.5.3):
#     a_design = (Z/2) * (I/R) * (Sa/g) * g
# with I = 1.0 (ordinary importance), R = 1.0 (elastic scaled model; use
# R = 3 for OMRF / 5 for SMRF if you credit ductility), and Sa/g = 2.5
# (5%-damped plateau for this stiff, short-period model, Fig. 2).
# Default: (0.16/2) * 1.0 * 2.5 = 0.20 g = 1.962 m/s^2.
ZONE_Z = 0.16
SEISMIC_I = 1.0
SEISMIC_R = 1.0
SA_G = 2.5
SEISMIC_AX = (ZONE_Z / 2.0) * (SEISMIC_I / SEISMIC_R) * SA_G * GRAVITY
N_MODES = 10        # number of modal frequencies
SEED = 0.025        # global seed size                   [m]

# ----------------------------------------------------------------------------
# 3. GEOMETRY  (all values decoded from the AutoCAD drawings, converted to m)
# ----------------------------------------------------------------------------
# Plan:  1030 x 877.5 mm,  wall thickness 57.5 mm
# Side walls:  877.5 long x 745.1 high, opening 762.5 x 687.5
# Front/back :  1030 wide  x 802.5 high (745.1 wall + 57.4 parapet),
#               opening 915 x 745.1
LX = 1.030
LY = 0.8775
T = 0.0575
SLAB_T = 0.0575   # base slab thickness [m] (user-specified; = wall thickness)
H_SIDE = 0.7451
H_PARA = 0.0574
H_OPEN_SIDE = 0.6875

X_OUT = LX / 2.0                 # 0.515
Y_OUT = LY / 2.0                 # 0.43875
X_IN = X_OUT - T                 # 0.4575
Y_IN = Y_OUT - T                 # 0.38125
Z0 = SLAB_T                      # 0.0575 (top of slab / base of walls)
Z_SIDE = Z0 + H_SIDE             # 0.8026 (top of side walls)
Z_PARA = Z_SIDE + H_PARA         # 0.8600 (top of parapet)
Z_OPEN = Z0 + H_OPEN_SIDE        # 0.7450 (top of side openings)

# The solid is decomposed into 9 axis-aligned boxes (slab + 2 side walls of
# 3 boxes each + 2 parapets).  Boxes share full faces, so a boolean merge
# produces one clean solid.
BOXES = [
    # name,   x0,     x1,    y0,      y1,     z0,    z1
    ("slab", -X_OUT, X_OUT, -Y_OUT, Y_OUT, 0.0, Z0),
    ("lcol_f", -X_OUT, -X_IN, Y_IN, Y_OUT, Z0, Z_SIDE),   # left  front column
    ("lcol_b", -X_OUT, -X_IN, -Y_OUT, -Y_IN, Z0, Z_SIDE),  # left  back  column
    ("llint", -X_OUT, -X_IN, -Y_IN, Y_IN, Z_OPEN, Z_SIDE),  # left  lintel
    ("rcol_f", X_IN, X_OUT, Y_IN, Y_OUT, Z0, Z_SIDE),      # right front column
    ("rcol_b", X_IN, X_OUT, -Y_OUT, -Y_IN, Z0, Z_SIDE),     # right back  column
    ("rlint", X_IN, X_OUT, -Y_IN, Y_IN, Z_OPEN, Z_SIDE),    # right lintel
    ("para_f", -X_OUT, X_OUT, Y_IN, Y_OUT, Z_SIDE, Z_PARA),   # front parapet
    ("para_b", -X_OUT, X_OUT, -Y_OUT, -Y_IN, Z_SIDE, Z_PARA),  # back  parapet
]


# ----------------------------------------------------------------------------
# 4. GEOMETRY BUILD
# ----------------------------------------------------------------------------
def _box_part(model, name, x0, x1, y0, y1, z0, z1):
    """Create a single axis-aligned box as its own part."""
    part = model.Part(name=name, dimensionality=THREE_D, type=DEFORMABLE_BODY)
    feat = part.DatumPlaneByPrincipalPlane(principalPlane=XYPLANE, offset=z0)
    plane = part.datums[feat.id]
    tr = part.MakeSketchTransform(sketchPlane=plane, origin=(0.0, 0.0, z0),
                                  sketchPlaneSide=SIDE1)
    sk = model.ConstrainedSketch(name="sk_" + name, sheetSize=2.0, transform=tr)
    sk.rectangle(point1=(x0, y0), point2=(x1, y1))
    part.BaseSolidExtrude(sketch=sk, depth=(z1 - z0))
    return part


def _boolean_merge(model, asm, insts):
    """Merge box instances into one part (primary Model method, with fallback)."""
    try:
        return model.PartFromBooleanMerge(
            name="Structure",
            instances=tuple(insts),
            keepIntersections=False,
            removeDuplicateElements=ON,
            domain=GEOMETRY,
        )
    except Exception as primary_exc:
        # Fallback: merge at assembly level, then convert the instance to a part.
        try:
            merged_inst = asm.InstanceFromBooleanMerge(
                name="Structure",
                instances=tuple(insts),
                keepIntersections=False,
                removeDuplicateElements=ON,
                domain=GEOMETRY,
            )
            return model.PartFromInstance(name="Structure",
                                          instance=merged_inst.name)
        except Exception:
            raise primary_exc


def build_structure_part(model):
    """Build the whole structure as one merged solid part."""
    asm = model.rootAssembly
    try:
        asm.DatumCsysByDefault(CARTESIAN)
    except Exception:
        pass

    parts, insts = [], []
    for i, (name, x0, x1, y0, y1, z0, z1) in enumerate(BOXES):
        pname = "box_%02d_%s" % (i, name)
        p = _box_part(model, pname, x0, x1, y0, y1, z0, z1)
        parts.append(p)
        insts.append(asm.Instance(name="inst_" + pname, part=p, dependent=ON))

    merged = _boolean_merge(model, asm, insts)

    # remove the temporary boxes / instances
    for inst in insts:
        try:
            del asm.instances[inst.name]
        except Exception:
            pass
    for p in parts:
        try:
            del model.parts[p.name]
        except Exception:
            pass
    return merged


# ----------------------------------------------------------------------------
# 5. COMMON MODEL PIECES
# ----------------------------------------------------------------------------
def _assign_material(model, thermal=False):
    mat = model.Material(name=MAT["name"])
    if thermal:
        mat.Conductivity(table=((MAT["K"],),), type=ISOTROPIC)
        mat.SpecificHeat(table=((MAT["CP"],),), law=CONSTANTVOLUME)
    else:
        mat.Elastic(table=((MAT["E"], MAT["NU"]),), type=ISOTROPIC)
        mat.Density(table=((MAT["RHO"],),))
        mat.Expansion(type=ISOTROPIC, zero=MAT["T_REF"],
                      table=((MAT["CTE"],),))
    model.HomogeneousSolidSection(name="StructureSec", material=MAT["name"])
    return mat


def _assign_section(part):
    part.SectionAssignment(
        region=regionToolset.Region(cells=part.cells),
        sectionName="StructureSec",
    )


def _mesh(part, elem_code):
    part.seedPart(size=SEED, deviationFactor=0.1, minSizeFactor=0.1)
    part.setMeshControls(regions=part.cells, elemShape=TET)
    et = mesh.ElemType(elemCode=elem_code, elemLibrary=STANDARD)
    part.setElementType(regions=(part.cells,), elemTypes=(et,))
    part.generateMesh()


def _job(name, model_name, description):
    return mdb.Job(
        name=name,
        model=model_name,
        description=description,
        type=ANALYSIS,
        memory=90,
        memoryUnits=PERCENTAGE,
        getMemoryFromAnalysis=True,
        resultsFormat=ODB,
    )


def _run(job):
    # remove stale output files so a re-run cannot fail on existing files
    for ext in (".odb", ".dat", ".msg", ".sta", ".inp"):
        try:
            os.remove(job.name + ext)
        except Exception:
            pass
    job.submit(consistencyChecking=OFF)
    job.waitForCompletion()


def _split_inner_outer_faces(inst):
    """Classify instance faces as interior (hot) or exterior (cold).

    A face is 'inner' if its centroid lies on one of the interior boundary
    surfaces: the inner faces of the side walls (x = +/-X_IN), the inner
    faces / opening jambs of the front/back walls (y = +/-Y_IN), the slab top
    inside the void, the lintel soffits (z = Z_OPEN) and the parapet soffits
    over the front/back openings (z = Z_SIDE).  Everything else is exterior.
    Returns (inner_faces, outer_faces) as tuples of Face objects.
    """
    inner, outer = [], []
    tol = 1.0e-3
    for face in inst.faces:
        try:
            cx, cy, cz = face.getCentroid()
        except Exception:
            outer.append(face)
            continue
        is_inner = False
        # inner face of a side wall, x = +/- X_IN
        if (abs(abs(cx) - X_IN) < tol and abs(cy) <= Y_IN + tol
                and Z0 - tol <= cz <= Z_SIDE + tol):
            is_inner = True
        # inner face (incl. opening jamb) of front/back wall, y = +/- Y_IN
        elif (abs(abs(cy) - Y_IN) < tol and abs(cx) <= X_OUT + tol
                and Z0 - tol <= cz <= Z_PARA + tol):
            is_inner = True
        # slab top inside the void
        elif abs(cz - Z0) < tol and abs(cx) < X_IN - 1.0e-6 and abs(cy) < Y_IN - 1.0e-6:
            is_inner = True
        # soffit under a side-wall lintel (over the side opening)
        elif (abs(cz - Z_OPEN) < tol and abs(cx) > X_IN - tol
                and abs(cy) < Y_IN + tol):
            is_inner = True
        # soffit under the front/back parapet (over the front/back opening)
        elif (abs(cz - Z_SIDE) < tol and abs(cy) > Y_IN - tol
                and abs(cx) < X_IN + tol):
            is_inner = True
        (inner if is_inner else outer).append(face)
    return tuple(inner), tuple(outer)


# ----------------------------------------------------------------------------
# 6. THERMAL MODEL
# ----------------------------------------------------------------------------
def build_thermal():
    if "ThermalModel" in mdb.models:
        del mdb.models["ThermalModel"]
    model = mdb.Model(name="ThermalModel")

    part = build_structure_part(model)
    _assign_material(model, thermal=True)
    _assign_section(part)

    asm = model.rootAssembly
    inst = asm.Instance(name="Structure-1", part=part, dependent=ON)

    # inner (hot) faces = interior boundary surfaces of the void / openings
    inner, outer = _split_inner_outer_faces(inst)
    print("thermal faces: %d hot (inner), %d cold (outer)"
          % (len(inner), len(outer)))
    if not inner:
        raise RuntimeError("no inner faces found - check the merged geometry")

    asm.Set(name="inner_faces", faces=inner)
    asm.Set(name="outer_faces", faces=outer)

    model.TemperatureBC(name="Hot", createStepName="Initial",
                        region=asm.sets["inner_faces"], magnitude=T_HOT)
    model.TemperatureBC(name="Cold", createStepName="Initial",
                        region=asm.sets["outer_faces"], magnitude=T_COLD)

    model.HeatTransferStep(name="Thermal", previous="Initial",
                           response=STEADY_STATE, timePeriod=1.0)

    _mesh(part, DC3D10)
    _run(_job("ScaledThermal", "ThermalModel",
              "Steady-state heat transfer of the scaled model"))
    return model


# ----------------------------------------------------------------------------
# 7. STRUCTURAL MODEL  (self-weight + equivalent-static seismic + modal)
# ----------------------------------------------------------------------------
def build_structural():
    if "StructuralModel" in mdb.models:
        del mdb.models["StructuralModel"]
    model = mdb.Model(name="StructuralModel")

    part = build_structure_part(model)
    _assign_material(model, thermal=False)
    _assign_section(part)

    asm = model.rootAssembly
    inst = asm.Instance(name="Structure-1", part=part, dependent=ON)

    # fixed base (bottom face of the slab, z = 0)
    base = inst.faces.findAt(((0.0, 0.0, 0.0),))
    asm.Set(name="base", faces=base)
    model.EncastreBC(name="FixedBase", createStepName="Initial",
                     region=asm.sets["base"])

    all_cells = regionToolset.Region(cells=inst.cells)

    # --- self-weight -------------------------------------------------------
    model.StaticStep(name="Gravity", previous="Initial", nlgeom=OFF)
    model.Gravity(name="Gravity", createStepName="Gravity",
                  comp3=-GRAVITY, region=all_cells)

    # --- seismic (equivalent static lateral inertia force) -----------------
    # body force per unit volume = -rho * a_x  (opposes the ground motion)
    model.StaticStep(name="Seismic", previous="Gravity", nlgeom=OFF)
    model.BodyForce(name="Seismic", createStepName="Seismic",
                    comp1=-MAT["RHO"] * SEISMIC_AX, region=all_cells)

    # --- modal (natural frequencies / mode shapes) -------------------------
    model.FrequencyStep(name="Modal", previous="Seismic",
                        eigensolver=LANCZOS, numEigen=N_MODES)

    _mesh(part, C3D10)
    _run(_job("ScaledStructural", "StructuralModel",
              "Self-weight + seismic + modal of the scaled model"))
    return model


# ----------------------------------------------------------------------------
# 8. RESULTS SUMMARY
# ----------------------------------------------------------------------------
def _max_field(odb, step_name, variable):
    """Maximum absolute value of a field variable in the last frame.

    For stress ('S') the von Mises invariant is used when available; scalar
    fields (e.g. NT11 temperature) have float data, vector/tensor fields have
    tuple data -- both are handled.
    """
    step = odb.steps[step_name]
    frame = step.frames[-1]
    fo = frame.fieldOutputs
    key = variable if variable in fo else variable + "11"
    best = 0.0
    for v in fo[key].values:
        if variable == "S":
            try:
                best = max(best, abs(v.mises))
                continue
            except Exception:
                pass
        data = v.data
        if isinstance(data, (tuple, list)):
            best = max(best, max(abs(c) for c in data))
        else:
            best = max(best, abs(data))
    return best


def summarize():
    print("\n" + "=" * 68)
    print("RESULTS SUMMARY")
    print("=" * 68)
    try:
        odb = openOdb(path="ScaledThermal.odb", readOnly=True)
        try:
            tmax = _max_field(odb, "Thermal", "NT")
            print("Thermal  : max temperature = %.2f K" % tmax)
        finally:
            odb.close()
    except Exception as exc:
        print("Thermal  : could not read results (%s)" % exc)

    try:
        odb = openOdb(path="ScaledStructural.odb", readOnly=True)
        try:
            smax = _max_field(odb, "Seismic", "S")
            umax = _max_field(odb, "Seismic", "U")
            print("Seismic  : max von Mises = %.3f Pa, max |U| = %.6f m"
                  % (smax, umax))
            step = odb.steps["Modal"]
            freqs = []
            for f in step.frames[:N_MODES]:
                # frequency in Hz if the frame provides it, else frameValue
                freqs.append(getattr(f, "frequency", f.frameValue))
            print("Modal    : first frequencies (Hz) = %s"
                  % ", ".join("%.2f" % f for f in freqs))
        finally:
            odb.close()
    except Exception as exc:
        print("Structural: could not read results (%s)" % exc)
    print("=" * 68 + "\n")


# ----------------------------------------------------------------------------
# 9. MAIN
# ----------------------------------------------------------------------------
def main():
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    os.chdir(here)

    run_thermal = True
    run_structural = True
    for arg in sys.argv:
        if "noThermal" in arg:
            run_thermal = False
        if "noStructural" in arg:
            run_structural = False

    if run_thermal:
        print(">>> building + solving THERMAL model")
        build_thermal()
    if run_structural:
        print(">>> building + solving STRUCTURAL model")
        build_structural()

    try:
        mdb.saveAs(pathName="ScaledModels.cae")
        print("saved ScaledModels.cae")
    except Exception as exc:
        print("WARNING: could not save .cae file (%s)" % exc)

    summarize()
    print("Done. Open ScaledThermal.odb / ScaledStructural.odb in Abaqus/Viewer")
    print("or run:  abaqus cae render_results.py")


if __name__ == "__main__":
    main()
