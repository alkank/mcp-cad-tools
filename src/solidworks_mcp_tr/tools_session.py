"""Session tools: SOLIDWORKS dialogs, Pack and Go, and (opt-in) raw access to the SOLIDWORKS API."""

from __future__ import annotations

import itertools
import shutil
from pathlib import Path
from typing import Annotated, Any

from pydantic import BaseModel, Field

from . import dialogs
from .com import SW, doc_kind
from .errors import SwError
from .registry import DESTRUCTIVE, READ_ONLY, WRITES, app, tool

# ------------------------------------------------------------------------------------------------ dialogs


@tool(READ_ONLY, com=False)
def dialog_list() -> dict:
    """Modal dialogs SOLIDWORKS has open (title, text, buttons). A dialog blocks every other tool until it is
    answered; tools that time out name the blocking dialog. Works while SOLIDWORKS is busy."""
    return {"dialogs": [d.as_dict() for d in dialogs.list_dialogs()]}


@tool(WRITES, com=False)
def dialog_respond(
    button: Annotated[str, Field(description="Caption of the button to press, e.g. 'OK', 'Yes', 'No', 'Cancel', 'Don't Save'.")],
    dialog: Annotated[int | None, Field(description="Dialog id from dialog_list; needed only when several are open.")] = None,
) -> dict:
    """Press a button on a SOLIDWORKS dialog. Read the dialog with dialog_list first and pick the answer the
    user would want; 'Cancel' is the safe choice when unsure."""
    try:
        return dialogs.respond(dialog, button)
    except LookupError as e:
        raise SwError(str(e)) from None


# ------------------------------------------------------------------------------------------------ Pack and Go


@tool(WRITES)
def doc_pack(
    folder: Annotated[str, Field(description="Destination folder (created if needed).")],
    include_drawings: Annotated[bool, Field(description="Also copy drawings of the documents.")] = True,
    include_simulation: Annotated[bool, Field(description="Also copy Simulation results.")] = False,
    flatten: Annotated[bool, Field(description="Put every file in the folder itself instead of keeping sub-folders.")] = True,
    prefix: str = "",
    suffix: str = "",
) -> dict:
    """Pack and Go: copy the active saved document with every file it references (parts of an assembly,
    drawings) to one folder, renaming with prefix/suffix, so it can be archived or sent."""
    doc = SW.active()
    if not doc.GetPathName():
        raise SwError("Save the document first: Pack and Go copies files from disk.")
    dest = app().path(folder)
    dest.mkdir(parents=True, exist_ok=True)
    ext = SW.cast(doc.Extension, "IModelDocExtension")
    try:
        pg = SW.cast(ext.GetPackAndGo(), "IPackAndGo")
    except Exception:  # noqa: BLE001 - SOLIDWORKS 2027 rejects the call through COM (DISP_E_PARAMNOTOPTIONAL)
        pg = None
    if pg is None:
        return _copy_with_references(doc, dest, include_drawings, flatten, prefix, suffix)
    pg.IncludeDrawings = include_drawings
    pg.IncludeSimulationResults = include_simulation
    pg.IncludeToolboxComponents = True
    pg.FlattenToSingleFolder = flatten
    if prefix:
        pg.AddPrefix = prefix
    if suffix:
        pg.AddSuffix = suffix
    if not pg.SetSaveToName(True, str(dest)):
        raise SwError(f"SOLIDWORKS refused the destination {dest}.")
    statuses = ext.SavePackAndGo(pg)
    codes = list(statuses or [])
    files = sorted(p.name for p in dest.rglob("*") if p.is_file())
    failed = [c for c in codes if c != 0]
    out = {"folder": str(dest), "files": files, "documents": len(codes) or len(files)}
    if failed:
        out["warning"] = f"{len(failed)} document(s) were not copied (status codes {failed})."
    return out


def _copy_with_references(doc: Any, dest: Path, include_drawings: bool, flatten: bool, prefix: str, suffix: str) -> dict:
    """Pack and Go without IPackAndGo (which SOLIDWORKS 2027 rejects through COM): copy the saved files, then point
    each copied assembly and drawing at the renamed copies with ISldWorks.ReplaceReferencedDocument. Works while
    the originals are open, unlike ISldWorks.CopyDocument."""
    sw = SW.app
    top = Path(doc.GetPathName())
    deps = list(sw.GetDocumentDependencies2(str(top), True, True, False) or [])
    refs = [Path(x) for x in deps[1::2] if x]  # pairs of (name, path)
    files = [f for f in dict.fromkeys(refs) if f.exists() and f != top]
    if include_drawings:
        for f in [top, *files]:
            for d in f.parent.glob("*.slddrw"):
                if d.stem.lower() == f.stem.lower() and d not in files and d != top:
                    files.append(d)
    root = top.parent

    def target(f: Path) -> Path:
        name = f"{prefix}{f.stem}{suffix}{f.suffix}"
        if not flatten and f.is_relative_to(root):
            return dest / f.relative_to(root).parent / name
        return dest / name

    mapping = {f: target(f) for f in [top, *files]}
    failed = []
    for f, t in mapping.items():
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, t)
    for f, t in mapping.items():
        if f.suffix.lower() not in (".sldasm", ".slddrw"):
            continue
        for child, new in mapping.items():  # False when the copy does not reference that child; checked below
            if child != f and child != new:
                sw.ReplaceReferencedDocument(str(t), str(child), str(new))
        stale = [x for x in list(sw.GetDocumentDependencies2(str(t), False, False, False) or [])[1::2]
                 if x and Path(x) in mapping and Path(x) != mapping[Path(x)]]
        if stale:
            failed.append(f"{t.name} (still references {', '.join(Path(x).name for x in stale)})")
    out: dict[str, Any] = {"folder": str(dest), "files": sorted(p.name for p in dest.rglob("*") if p.is_file()),
                           "documents": len(mapping)}
    unsaved = [Path(d.GetPathName()).name for d in (SW.cast(x, "IModelDoc2") for x in (sw.GetDocuments() or []))
               if d is not None and d.GetPathName() and Path(d.GetPathName()) in mapping and d.GetSaveFlag()]
    if unsaved:
        out["note"] = f"Packed as last saved; unsaved changes in {', '.join(unsaved)} are not included."
    if failed:
        out["warning"] = f"References not updated: {'; '.join(failed)}."
    return out


# ------------------------------------------------------------------------------------------------ raw API (opt-in)

_REFS: dict[str, Any] = {}
_IDS = itertools.count(1)
_MAX_REFS = 500


def _is_com(x: Any) -> bool:
    return hasattr(x, "_oleobj_")


def _keep(obj: Any, name: str | None = None) -> str:
    if name is None:
        name = f"r{next(_IDS)}"
    if len(_REFS) >= _MAX_REFS and name not in _REFS:
        _REFS.pop(next(iter(_REFS)))
    _REFS[name] = obj
    return name


def _out(x: Any, depth: int = 0) -> Any:
    if _is_com(x):
        return {"ref": _keep(x), "interface": type(x).__name__}
    if isinstance(x, (list, tuple)):
        if depth > 3 or len(x) > 2000:
            return f"<{len(x)} items>"
        return [_out(v, depth + 1) for v in x]
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return str(x)


def _arg(x: Any) -> Any:
    if isinstance(x, str) and x.startswith("ref:"):
        name = x[4:]
        if name not in _REFS:
            raise SwError(f"Unknown reference '{name}'. References: {list(_REFS)[-20:]}")
        return _REFS[name]
    if isinstance(x, list):
        return [_arg(v) for v in x]
    return x


def _root(name: str) -> Any:
    doc = None
    if name in ("doc", "ext", "sketch", "features", "selection"):
        doc = SW.active()
    roots = {
        "app": lambda: SW.app,
        "doc": lambda: doc,
        "ext": lambda: SW.cast(doc.Extension, "IModelDocExtension"),
        "sketch": lambda: doc.SketchManager,
        "features": lambda: doc.FeatureManager,
        "selection": lambda: SW.cast(doc.SelectionManager, "ISelectionMgr"),
        "part": lambda: SW.part(SW.active()),
        "assembly": lambda: SW.assembly(SW.active()),
        "drawing": lambda: SW.drawing(SW.active()),
    }
    if name in roots:
        return roots[name]()
    if name in _REFS:
        return _REFS[name]
    raise SwError(f"Unknown root '{name}'. Use app, doc, ext, sketch, features, selection, part, assembly, drawing or a reference name.")


class ApiCall(BaseModel):
    path: str = Field(description="Dotted path from a root: 'doc.GetTitle', 'ext.GetMassProperties2', 'r3.Name', "
                                  "'features.FeatureExtrusion3'. Roots: app, doc, ext, sketch, features, selection, part, assembly, drawing, or a reference.")
    args: list[Any] = Field(default_factory=list, description="Arguments in SOLIDWORKS API units (metres, radians). 'ref:NAME' passes a kept object.")
    set: Any = Field(None, description="Assign this value to the property at the end of the path instead of reading or calling it.")
    cast: str | None = Field(None, description="Cast the result to this interface (e.g. 'IFeature').")
    keep_as: str | None = Field(None, description="Keep the result under this reference name.")


def _run(c: ApiCall) -> dict:
    parts = c.path.split(".")
    obj = _root(parts[0])
    for i, member in enumerate(parts[1:], start=1):
        last = i == len(parts) - 1
        if last and c.set is not None:
            setattr(obj, member, _arg(c.set))
            return {"path": c.path, "set": True}
        attr = getattr(obj, member)
        obj = attr(*[_arg(a) for a in c.args]) if (last and callable(attr)) else attr
        if not last and obj is None:
            raise SwError(f"{'.'.join(parts[:i + 1])} is None.")
    if c.cast and obj is not None:
        obj = SW.cast(obj, c.cast)
    out: dict[str, Any] = {"path": c.path, "result": _out(obj)}
    if c.keep_as and obj is not None:
        out["kept_as"] = _keep(obj, c.keep_as)
    return out


@tool(DESTRUCTIVE, requires="allow_raw_api")
def sw_api(
    path: Annotated[str, Field(description=ApiCall.model_fields["path"].description)],
    args: Annotated[list[Any], Field(description=ApiCall.model_fields["args"].description)] = [],  # noqa: B006
    set: Annotated[Any, Field(description=ApiCall.model_fields["set"].description)] = None,  # noqa: A002
    cast: Annotated[str | None, Field(description=ApiCall.model_fields["cast"].description)] = None,
    keep_as: Annotated[str | None, Field(description=ApiCall.model_fields["keep_as"].description)] = None,
) -> dict:
    """Call any SOLIDWORKS API member when no dedicated tool covers it (only registered with --allow-raw-api).
    Returned objects are kept as references ('r12') for later calls. Units are SOLIDWORKS API units: metres
    and radians. There is no undo and no safety net: prefer the dedicated tools."""
    return _run(ApiCall(path=path, args=args, set=set, cast=cast, keep_as=keep_as))


@tool(DESTRUCTIVE, requires="allow_raw_api")
def sw_api_batch(
    calls: Annotated[list[ApiCall], Field(description="Calls run in order; the batch stops at the first error.")],
) -> dict:
    """Run several raw SOLIDWORKS API calls in one round trip (only registered with --allow-raw-api)."""
    done = []
    for i, c in enumerate(calls):
        try:
            done.append(_run(c))
        except Exception as e:  # noqa: BLE001 - report where the batch stopped
            return {"results": done, "failed_at": i, "error": f"{type(e).__name__}: {e}"}
    return {"results": done}


@tool(READ_ONLY, requires="allow_raw_api")
def sw_api_refs() -> dict:
    """References kept by sw_api, newest last."""
    return {"refs": {k: type(v).__name__ for k, v in _REFS.items()}, "active_document": doc_kind(SW.active()) if SW.app.ActiveDoc else None}
