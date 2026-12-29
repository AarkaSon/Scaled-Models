"""
Render contour plots from the ODB files produced by scaled_model.py.

Run in Abaqus/CAE (GUI mode):
    abaqus cae render_results.py

or, if you prefer the Viewer only:
    abaqus viewer -yes -odb ScaledStructural.odb   (then load the plots manually)

Produces: thermal_temperature.png, structural_stress.png, modal_mode1.png
"""

from __future__ import print_function

import os

from abaqus import session
from abaqusConstants import CONTOURS_ON_DEF, PNG
from odbAccess import openOdb

OUT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()


def _set_frame(vp, odb, step_name):
    """Select the last frame of a step, tolerating API signature variations."""
    frames = odb.steps[step_name].frames
    attempts = (
        {"step": step_name, "frame": frames[-1]},
        {"step": step_name, "frame": len(frames) - 1},
        {"frame": frames[-1]},
    )
    for kwargs in attempts:
        try:
            vp.odbDisplay.setFrame(**kwargs)
            return
        except Exception:
            continue
    print("WARNING: could not set frame for step %r; using the default frame"
          % step_name)


def _set_variable(vp, variable):
    if variable is None:
        return
    try:
        if variable == "S":
            vp.odbDisplay.setPrimaryVariable(
                variableLabel="S",
                outputPosition="INTEGRATION_POINT",
                refinement=("INVARIANT", "Mises"),
            )
        else:
            vp.odbDisplay.setPrimaryVariable(
                variableLabel=variable,
                outputPosition="NODAL",
            )
    except Exception as exc:
        print("WARNING: could not set primary variable %r (%s); "
              "using the ODB default" % (variable, exc))


def _shot(odb_path, step_name, png_name, variable=None):
    odb = openOdb(path=odb_path, readOnly=True)
    try:
        vp = session.viewports["Viewport: 1"]
        vp.setValues(displayedObject=odb)
        vp.odbDisplay.display.setValues(plotState=(CONTOURS_ON_DEF,))
        _set_frame(vp, odb, step_name)
        _set_variable(vp, variable)
        session.printToFile(
            fileName=os.path.join(OUT_DIR, png_name),
            format=PNG,
            canvasObjects=(vp,),
        )
        print("saved", png_name)
    except Exception as exc:
        print("ERROR rendering %s (%s): %s" % (odb_path, step_name, exc))
    finally:
        odb.close()


def main():
    if os.path.exists("ScaledThermal.odb"):
        _shot("ScaledThermal.odb", "Thermal", "thermal_temperature.png",
              variable="NT11")
    else:
        print("ScaledThermal.odb not found - skipping thermal plot")
    if os.path.exists("ScaledStructural.odb"):
        _shot("ScaledStructural.odb", "Seismic", "structural_stress.png",
              variable="S")
        _shot("ScaledStructural.odb", "Modal", "modal_mode1.png",
              variable="U")
    else:
        print("ScaledStructural.odb not found - skipping structural plots")
    print("rendering complete")


if __name__ == "__main__":
    main()
