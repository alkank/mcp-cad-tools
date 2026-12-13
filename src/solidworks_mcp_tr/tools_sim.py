"""SOLIDWORKS Simulation: linear static, frequency, buckling and steady-state thermal studies on the active part.

Simulation is a separate add-in (cosworks.dll) with its own licence; these tools load it on first use and
refuse with a clear message when it is not installed. Inputs and results are SI-friendly: pressures in MPa,
forces in N, accelerations in m/s^2, temperatures in degrees C, stresses in MPa, displacements in mm.
Each study runs synchronously inside SolidWorks; the tools have a long time limit (see `timeout`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field

from . import geometry as g
from . import simcom
from .com import SW, doc_kind
from .errors import SwError
from .registry import DESTRUCTIVE, READ_ONLY, WRITES, app, tool

SIM_TIMEOUT = 3600.0

STUDY_TYPES = {"static": 0, "frequency": 1, "buckling": 2, "thermal": 3}
FIXTURES = {"fixed": 0, "symmetric": 2, "roller": 3, "hinge": 4}
RUN_ERRORS = {
    1: "the study is not meshed or the mesh failed", 2: "the solver failed", 3: "no study is active",
    4: "a material is missing (set_material first)", 30: "fixtures or loads are missing or invalid",
}

_CW: Any = None


def _cosmos() -> Any:
    """The ICosmosWorks object, loading the Simulation add-in if needed."""
    global _CW
    if _CW is not None:
        return _CW
    sw = SW.app
    dll = Path(sw.GetExecutablePath()) / "Simulation" / "cosworks.dll"
    if not dll.exists():
        raise SwError("NOT_AVAILABLE: SOLIDWORKS Simulation is not installed on this computer (no Simulation\\cosworks.dll).")
    addin = sw.GetAddInObject("SldWorks.Simulation")
    if addin is None:
        sw.LoadAddIn(str(dll))
        addin = sw.GetAddInObject("SldWorks.Simulation")
    if addin is None:
        raise SwError("NOT_AVAILABLE: the SOLIDWORKS Simulation add-in could not be loaded. Check that a Simulation licence "
                      "(Premium, Simulation Standard/Professional) is available and enable it under Tools > Add-Ins.")
    # early binding from the installed add-in's type library (Simulation\\cosworks.tlb), so it matches its version;
    # the CosmosWorks object itself gives no type information for makepy to work from
    mod = SW._library("Simulation\\cosworks.tlb")
    _CW = simcom.wrap(addin.CosmosWorks, mod, "ICosmosWorks")  # by name: the objects' dispatch ids differ from the library's
    return _CW


def _begin_edit(begin: Any) -> None:
    """XxxBeginEdit of a Simulation load. SOLIDWORKS 2027 answers some of them through COM with DISP_E_PARAMNOTOPTIONAL
    although they take no arguments; the property changes and XxxEndEdit still apply without it."""
    import pythoncom

    try:
        begin()
    except pythoncom.com_error as e:
        if e.args[0] & 0xFFFFFFFF != 0x8002000F:
            raise


def _default_element_size(doc: Any, mesh: Any) -> tuple[float, float, str]:
    """Simulation's default global element size and tolerance in mm. SOLIDWORKS 2027 rejects
    GetDefaultElementSizeAndTolerance through COM (type mismatch on its out arguments); then the size comes from
    the part's extent: a third of its thinnest dimension, at most 1/50 of its diagonal coarser."""
    try:
        got = mesh.GetDefaultElementSizeAndTolerance(0)
        size, tol = (got[-2], got[-1]) if isinstance(got, tuple) else (got, got * 0.05)
        if size and size > 0:
            return float(size), float(tol), "SOLIDWORKS default"
    except Exception:  # noqa: BLE001 - fall back to the part's extent
        pass
    box = list(SW.part(doc).GetPartBox(True))
    dims = sorted(abs(box[i + 3] - box[i]) * 1000 for i in range(3))
    diag = sum(d * d for d in dims) ** 0.5
    size = max(min(dims[0] / 3, diag / 20), diag / 50)
    return size, size * 0.05, "from the part's extent"


def _per_mode(values: Any, width: int, column: int) -> list[float]:
    """One value per mode from a flat result array of rows [mode number, ...]; a plain list is returned as is."""
    v = [float(x) for x in (values or [])]
    if v and len(v) % width == 0 and v[0::width] == [float(i) for i in range(1, len(v) // width + 1)]:
        return v[column::width]
    return v


def _err(result: Any) -> tuple[Any, int]:
    """Early-bound Simulation calls return (value, error_code) for methods with an out error code."""
    if isinstance(result, tuple) and len(result) == 2 and isinstance(result[1], int):
        return result[0], result[1]
    return result, 0


def _study_manager() -> Any:
    doc = SW.active()
    if doc_kind(doc) not in ("part", "assembly"):
        raise SwError("Simulation needs an active part or assembly.")
    cwdoc = _cosmos().ActiveDoc
    if cwdoc is None:
        raise SwError("Simulation has no data for the active document; save it and try again.")
    return cwdoc.StudyManager


def _studies(sm: Any) -> list[Any]:
    return [sm.GetStudy(i) for i in range(sm.StudyCount)]


def _find_study(sm: Any, name: str | None) -> Any:
    studies = _studies(sm)
    if not studies:
        raise SwError("The active document has no Simulation studies. Create one with simulate.")
    if name is None:
        return sm.GetStudy(sm.ActiveStudy) if sm.ActiveStudy >= 0 else studies[-1]
    for s in studies:
        if s.Name.lower() == name.lower():
            return s
    raise SwError(f"No study named '{name}'. Studies: {[s.Name for s in studies]}")


def _faces(doc: Any, refs: list[str]) -> list[Any]:
    out = []
    for r in refs:
        ref = g.resolve(doc, r)
        if ref.kind != "face":
            raise SwError(f"{r} is a {ref.kind}; Simulation fixtures and loads here take faces ('face:N' or 'face@x,y,z').")
        out.append(ref.obj)
    return out


def _area(faces: list[Any]) -> float:
    return sum(SW.cast(f, "IFace2").GetArea() for f in faces)


class Fixture(BaseModel):
    faces: list[str] = Field(description="Faces to hold: 'face:N' or 'face@x,y,z'.")
    type: Literal["fixed", "roller", "hinge", "symmetric"] = Field("fixed", description="fixed: all DOF; roller: slides in the face plane; hinge: cylindrical face pivots; symmetric: symmetry plane.")


class Load(BaseModel):
    type: Literal["pressure", "force", "gravity", "temperature", "convection", "heat_power", "heat_flux"] = Field(
        description="pressure (MPa, normal to the faces, positive pushes in), force (N total, normal to the faces, spread evenly "
                    "by area), gravity (m/s^2 along 'direction'); thermal studies: temperature (deg C on faces), convection "
                    "(W/m^2K with ambient deg C), heat_power (W), heat_flux (W/m^2).")
    faces: list[str] = Field(default_factory=list, description="Faces the load acts on (not used by gravity).")
    value: float = Field(description="Magnitude in the units of the load type.")
    ambient: float | None = Field(None, description="convection only: ambient temperature in deg C.")
    direction: Literal["x", "y", "z", "-x", "-y", "-z"] | None = Field(None, description="gravity only: direction of g in model axes (default the part's down axis).")


def _apply_load(doc: Any, lbc: Any, load: Load, up_axis: str) -> dict:
    t = load.type
    if t == "gravity":
        plane = g.resolve(doc, "plane:Top").obj  # gravity is given by a plane and components
        grav, err = _err(lbc.AddGravity(plane))
        if grav is None or err:
            raise SwError(f"Could not add gravity (error {err}).")
        d = load.direction or f"-{up_axis}"
        sign = -1.0 if d.startswith("-") else 1.0
        comps = [0.0, 0.0, 0.0]
        comps["xyz".index(d[-1])] = sign * load.value
        _begin_edit(grav.GravityBeginEdit)
        grav.Unit = 0  # SI
        grav.SetGravitationalAcclerationValues(comps)
        grav.GravityEndEdit()
        return {"type": t, "acceleration_m_s2": comps}
    faces = _faces(doc, load.faces)
    if not faces:
        raise SwError(f"A {t} load needs faces.")
    if t in ("pressure", "force"):
        mpa = load.value if t == "pressure" else load.value / (_area(faces) * 1e6)  # N / mm^2
        pr, err = _err(lbc.AddPressure(0, faces, None))
        if pr is None or err:
            raise SwError(f"Could not add the {t} (error {err}).")
        _begin_edit(pr.PressureBeginEdit)
        pr.Unit = 0  # SI: N/m^2
        pr.Value = mpa * 1e6
        pr.PressureEndEdit()
        out = {"type": t, "faces": load.faces, "pressure_mpa": round(mpa, 6)}
        if t == "force":
            out["force_n"] = load.value
            out["area_mm2"] = round(_area(faces) * 1e6, 3)
        return out
    if t == "temperature":
        obj, err = _err(lbc.AddTemperature(faces))
        if obj is None or err:
            raise SwError(f"Could not add the temperature (error {err}).")
        _begin_edit(obj.TemperatureBeginEdit)
        obj.Unit = 0  # Kelvin
        obj.TemperatureValue = load.value + 273.15
        obj.TemperatureEndEdit()
        return {"type": t, "faces": load.faces, "deg_c": load.value}
    if t == "convection":
        if load.ambient is None:
            raise SwError("A convection load needs ambient (deg C).")
        obj, err = _err(lbc.AddConvection(faces))
        if obj is None or err:
            raise SwError(f"Could not add the convection (error {err}).")
        _begin_edit(obj.ConvectionBeginEdit)
        obj.Unit = 0
        obj.ConvectionCoefficient = load.value
        obj.BulkAmbientTemperature = load.ambient + 273.15
        obj.ConvectionEndEdit()
        return {"type": t, "faces": load.faces, "h_w_m2k": load.value, "ambient_deg_c": load.ambient}
    if t == "heat_power":
        obj, err = _err(lbc.AddHeatPower(faces))
        if obj is None or err:
            raise SwError(f"Could not add the heat power (error {err}).")
        _begin_edit(obj.HeatPowerBeginEdit)
        obj.Unit = 0
        obj.HPValue = load.value
        obj.HeatPowerEndEdit()
        return {"type": t, "faces": load.faces, "watts": load.value}
    obj, err = _err(lbc.AddHeatFlux(faces))
    if obj is None or err:
        raise SwError(f"Could not add the heat flux (error {err}).")
    _begin_edit(obj.HeatFluxBeginEdit)
    obj.Unit = 0
    obj.HFValue = load.value
    obj.HeatFluxEndEdit()
    return {"type": t, "faces": load.faces, "w_m2": load.value}


def _minmax(values: Any) -> dict:
    v = list(values or [])
    if len(v) >= 4:
        return {"min": float(v[1]), "min_node": int(v[0]), "max": float(v[3]), "max_node": int(v[2])}
    return {"raw": v}


def results(study: Any) -> dict:
    """Key results of a solved study."""
    kind = {v: k for k, v in STUDY_TYPES.items()}.get(study.AnalysisType, str(study.AnalysisType))
    res = study.Results
    if res is None:
        return {"study": study.Name, "type": kind, "solved": False}
    out: dict[str, Any] = {"study": study.Name, "type": kind, "solved": True}
    if kind == "static":
        s, e1 = _err(res.GetMinMaxStress(9, 0, 1, None, 3))  # von Mises, N/mm^2
        d, e2 = _err(res.GetMinMaxDisplacement(3, 1, None, 0))  # resultant, mm
        stress, disp = _minmax(s), _minmax(d)
        out["von_mises_mpa"] = {"max": round(stress.get("max", 0.0), 4), "min": round(stress.get("min", 0.0), 4)}
        out["displacement_mm"] = {"max": round(disp.get("max", 0.0), 6)}
        yield_mpa = _yield_mpa()
        if yield_mpa and stress.get("max"):
            out["yield_mpa"] = round(yield_mpa, 2)
            out["factor_of_safety"] = round(yield_mpa / stress["max"], 3)
    elif kind == "frequency":
        f, _ = _err(res.GetResonantFrequencies())
        out["frequencies_hz"] = [round(x, 4) for x in _per_mode(f, 4, 2)]  # rows: mode, rad/s, Hz, period
    elif kind == "buckling":
        b, _ = _err(res.GetBucklingLoadFactors())
        out["load_factors"] = [round(x, 5) for x in _per_mode(b, 2, 1)]  # rows: mode, load factor
    elif kind == "thermal":
        t, _ = _err(res.GetMinMaxThermal(0, 1, None, 0))  # temperature, Kelvin
        mm_ = _minmax(t)
        if "max" in mm_:
            out["temperature_deg_c"] = {"min": round(mm_["min"] - 273.15, 3), "max": round(mm_["max"] - 273.15, 3)}
        else:
            out["temperature"] = mm_
    return out


def _yield_mpa() -> float | None:
    """Yield strength of the active part's material, from the material databases, in MPa."""
    try:
        from .tools_doc import materials

        got = SW.part(SW.active()).GetMaterialPropertyName2("", "")
        name, db = (got[0], got[1]) if isinstance(got, tuple) else (got, "")
        if not name:
            return None
        hits = [m for m in materials() if m["name"] == name and m.get("yield_mpa")]
        hits.sort(key=lambda m: m["database"] != db)
        return hits[0]["yield_mpa"] if hits else None
    except Exception:  # noqa: BLE001 - the safety factor is informative only
        return None


@tool(WRITES, timeout=SIM_TIMEOUT)
def simulate(
    study_type: Annotated[Literal["static", "frequency", "buckling", "thermal"], Field(description="Analysis type.")],
    fixtures: Annotated[list[Fixture], Field(description="Supports. Thermal studies may have none.")] = [],  # noqa: B006
    loads: Annotated[list[Load], Field(description="Loads (static, buckling) or thermal loads (thermal). Frequency studies may have none.")] = [],  # noqa: B006
    name: Annotated[str | None, Field(description="Study name; default '<type> N'.")] = None,
    mesh: Annotated[Literal["coarse", "default", "fine"], Field(description="Mesh density: element size x1.5, x1 or x0.6 of the SolidWorks default.")] = "default",
    modes: Annotated[int, Field(ge=1, le=50, description="frequency/buckling: number of modes.")] = 5,
) -> dict:
    """Create, mesh and run a Simulation study on the active part, and return its key results (max von Mises
    stress and displacement with the factor of safety against yield, natural frequencies, buckling load factors
    or the temperature range). The part needs a material (set_material). Use sim_plot to see the result."""
    doc = SW.active()
    if doc_kind(doc) != "part":
        raise SwError("simulate works on parts. Open the part on its own (assemblies need contact set-up in SolidWorks).")
    if not doc.GetPathName():
        raise SwError("Save the part first (save_document): Simulation stores its data next to the file.")
    import pythoncom

    from .orientation import up_axis as part_up

    step = "start"
    try:
        up = part_up(doc)
        if up not in ("y", "z"):
            up = "y"
        step = "study manager"
        sm = _study_manager()
        existing = {s.Name for s in _studies(sm)}
        if name is None:
            n = 1
            while f"{study_type} {n}" in existing:
                n += 1
            name = f"{study_type} {n}"
        elif name in existing:
            raise SwError(f"A study named '{name}' exists; pick another name or delete it with sim_delete.")
        step = "create study"
        study, err = _err(sm.CreateNewStudy3(name, STUDY_TYPES[study_type], 0))
        if study is None or err:
            raise SwError(f"Could not create the study (error {err}). Is a Simulation licence available?")
        applied: dict[str, Any] = {"fixtures": [], "loads": []}
        step = "fixtures"
        lbc = study.LoadsAndRestraintsManager
        for fx in fixtures:
            faces = _faces(doc, fx.faces)
            r, err = _err(lbc.AddRestraint(FIXTURES[fx.type], faces, None))
            if r is None or err:
                raise SwError(f"Could not add the {fx.type} fixture on {fx.faces} (error {err}).")
            applied["fixtures"].append({"type": fx.type, "faces": fx.faces})
        step = "loads"
        for ld in loads:
            if study_type == "thermal" and ld.type not in ("temperature", "convection", "heat_power", "heat_flux"):
                raise SwError(f"A thermal study takes temperature, convection, heat_power or heat_flux loads, not {ld.type}.")
            if study_type != "thermal" and ld.type in ("temperature", "convection", "heat_power", "heat_flux"):
                raise SwError(f"{ld.type} loads need study_type='thermal'.")
            applied["loads"].append(_apply_load(doc, lbc, ld, up))
        step = "study options"
        if study_type == "frequency":
            study.FrequencyStudyOptions.NoOfFrequencies = modes
        elif study_type == "buckling":
            study.BucklingStudyOptions.BucklingModes = modes
        elif study_type == "thermal":
            study.ThermalStudyOptions.SolutionType = 0  # steady state
        step = "mesh"
        m = study.Mesh
        m.Quality = 1  # high quality (second-order) elements
        size, tol, sizing = _default_element_size(doc, m)
        size *= {"coarse": 1.5, "default": 1.0, "fine": 0.6}[mesh]
        tol = min(tol, size * 0.05)
        merr = study.CreateMesh(0, size, tol)
        if merr:
            raise SwError(f"Meshing failed (error {merr}). Try mesh='fine' or check the geometry with check_geometry.")
        step = "run"
        rerr = study.RunAnalysis()
        if rerr:
            raise SwError(f"The analysis did not run: {RUN_ERRORS.get(rerr, f'error {rerr}')}.")
        step = "results"
        out = results(study)
        out["applied"] = applied
        out["mesh"] = {"density": mesh, "element_size_mm": round(size, 4), "sizing": sizing}
        out["note"] = "Linear analysis: check results against hand calculations and the material's allowables before relying on them."
        return out
    except pythoncom.com_error as e:
        raise SwError(f"Simulation failed at step '{step}': {e.args[1] if len(e.args) > 1 else e} (COM error {e.args[0] & 0xFFFFFFFF:#010x}).") from None


@tool(READ_ONLY, timeout=SIM_TIMEOUT)
def sim_list() -> dict:
    """Simulation studies of the active document with their results when solved."""
    sm = _study_manager()
    return {"studies": [results(s) for s in _studies(sm)]}


@tool(WRITES, timeout=SIM_TIMEOUT)
def sim_plot(
    study: Annotated[str | None, Field(description="Study name; default the active study.")] = None,
    quantity: Annotated[Literal["stress", "displacement", "temperature", "mode_shape"], Field(description="Result to show.")] = "stress",
    mode: Annotated[int, Field(ge=1, description="frequency/buckling: mode number to show.")] = 1,
    report: Annotated[str | None, Field(description="Also write an HTML Simulation report to this folder.")] = None,
) -> list:
    """Show a result plot of a solved study in SolidWorks and return a screenshot of it."""
    from .tools_inspect import screenshot

    sm = _study_manager()
    s = _find_study(sm, study)
    sm.ActiveStudy = [x.Name for x in _studies(sm)].index(s.Name)
    res = s.Results
    if res is None:
        raise SwError(f"Study '{s.Name}' has no results; run it first.")
    kinds = {"stress": (0, 9, 3), "displacement": (1, 3, 0), "temperature": (2, 0, 0), "mode_shape": (1, 3, 0)}
    rtype, comp, units = kinds[quantity]
    plot, err = _err(res.CreatePlot(rtype, comp, units, False))
    if plot is None or err:
        raise SwError(f"Could not create the {quantity} plot (error {err}).")
    try:
        plot.SetComponentUnitAndValueByElem(comp, units, False)
        if quantity == "mode_shape":
            plot.SetPlotStepNumber(mode)
    except Exception:  # noqa: BLE001 - older versions lack some plot options
        pass
    res.ActivatePlot(plot.Name if hasattr(plot, "Name") else plot)
    shot = screenshot("current")
    extra = {"study": s.Name, "plot": quantity}
    if report:
        folder = app().path(report)
        folder.mkdir(parents=True, exist_ok=True)
        s.GenerateReport(str(folder), s.Name.replace(" ", "_"), False)
        extra["report_folder"] = str(folder)
    return [extra, *(shot if isinstance(shot, list) else [shot])]


@tool(DESTRUCTIVE, timeout=SIM_TIMEOUT)
def sim_delete(study: Annotated[str, Field(description="Name of the study to delete.")]) -> dict:
    """Delete a Simulation study from the active document."""
    sm = _study_manager()
    s = _find_study(sm, study)
    err = sm.DeleteStudy(s.Name)
    if err:
        raise SwError(f"Could not delete '{s.Name}' (error {err}).")
    return {"deleted": s.Name, "remaining": [x.Name for x in _studies(sm)]}

