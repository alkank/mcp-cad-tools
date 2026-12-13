"""Model orientation: which model axis points up in a document, and templates for each orientation.

Since SOLIDWORKS 2025 a part or assembly can be created "Z up": its default planes are then rotated, so the Top
plane is XY instead of XZ. The plane names stay the same, which matters to anything that turns sketch coordinates
into model coordinates. The orientation is read from the geometry of the default planes (the API has no flag for
it): the Top plane's normal is the up axis.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from .com import SW, with_english_fallback
from .errors import SwError

AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
_KIND_EXT = {"part": ".prtdot", "assembly": ".asmdot"}


def _axis_name(v: list[float]) -> str:
    """'+x', '-z', ... for a unit vector along a model axis, else the rounded vector."""
    for name, a in AXES.items():
        d = sum(p * q for p, q in zip(v, a))
        if abs(abs(d) - 1.0) < 1e-6:
            return ("+" if d > 0 else "-") + name
    return str([round(c, 4) + 0.0 for c in v])


def plane_normals(doc: Any) -> dict[str, list[float]]:
    """Model-space normals of the three default planes (front, top, right), in feature tree order."""
    from .geometry import default_plane

    out = {}
    for which in ("front", "top", "right"):
        f = default_plane(doc, which)
        rp = SW.cast(f.GetSpecificFeature2(), "IRefPlane")
        rows = list(SW.cast(rp.Transform, "IMathTransform").ArrayData)
        out[which] = [round(c, 9) + 0.0 for c in rows[6:9]]
    return out


def describe(doc: Any) -> dict[str, Any]:
    """{'up_axis': 'y' | 'z' | 'custom', 'planes': {'top': 'normal +z (XY plane)', ...}} for a part or assembly."""
    n = plane_normals(doc)
    top = _axis_name(n["top"])
    up = top[1] if top in ("+y", "+z") else "custom"
    planes = {}
    for which, v in n.items():
        a = _axis_name(v)
        plane = "".join(sorted({"x", "y", "z"} - {a[1]})).upper() if a[:1] in "+-" and len(a) == 2 else "inclined"
        planes[which] = f"normal {a} ({plane} plane)"
    return {"up_axis": up, "planes": planes}


def up_axis(doc: Any) -> str:
    return describe(doc)["up_axis"]


# ---------------------------------------------------------------------------------------------- templates


def _cache_file() -> Path:
    from .registry import app

    return app().settings.workspace / ".cache" / "templates.json"


def _load_cache() -> dict[str, Any]:
    try:
        return json.loads(_cache_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _save_cache(cache: dict[str, Any]) -> None:
    p = _cache_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cache, indent=1), encoding="utf-8")


def template_folders(kind: str) -> list[Path]:
    """Folders holding templates: the folder of the default template (and its subfolders) and the folders set in
    Tools > Options > File Locations > Document Templates."""
    from .tools_doc import TEMPLATE_PREFS

    sw, C = SW.app, SW.C
    folders: list[Path] = []
    default = sw.GetUserPreferenceStringValue(getattr(C, TEMPLATE_PREFS[kind]))
    if default:
        folders.append(Path(default).parent)
    locs = sw.GetUserPreferenceStringValue(C.swFileLocationsDocumentTemplates) or ""
    folders += [Path(p) for p in locs.split(";") if p.strip()]
    folders = with_english_fallback(folders)
    seen, out = set(), []
    for f in folders:
        key = str(f).lower()
        if key not in seen and f.is_dir():
            seen.add(key)
            out.append(f)
    return out


def classify(path: Path) -> str:
    """Up axis of a template, found by creating a document from it (cached by path and modification time)."""
    cache = _load_cache()
    key = str(path).lower()
    stamp = path.stat().st_mtime
    hit = cache.get(key)
    if hit and hit.get("mtime") == stamp:
        return hit["up"]
    sw = SW.app
    raw = sw.NewDocument(str(path), 0, 0, 0)
    if raw is None:
        raise SwError(f"SolidWorks could not create a document from the template {path}.")
    doc = SW.cast(raw, "IModelDoc2")
    try:
        up = up_axis(doc)
    finally:
        sw.CloseDoc(doc.GetTitle())
    cache[key] = {"mtime": stamp, "up": up, "checked": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _save_cache(cache)
    return up


def find_template(kind: str, up: str) -> Path:
    """A part or assembly template whose up axis is `up` ('y' or 'z'): the default template if it matches,
    else the first matching template in the template folders."""
    from .tools_doc import TEMPLATE_PREFS

    if kind not in _KIND_EXT:
        raise SwError("up_axis applies to parts and assemblies only.")
    default = SW.app.GetUserPreferenceStringValue(getattr(SW.C, TEMPLATE_PREFS[kind]))
    candidates: list[Path] = []
    if default and Path(default).exists():
        candidates.append(Path(default))
    for folder in template_folders(kind):
        candidates += sorted(p for p in folder.rglob("*") if p.suffix.lower() == _KIND_EXT[kind])
    checked = []
    for p in dict.fromkeys(candidates):  # keep order, drop duplicates
        try:
            got = classify(p)
        except SwError:
            continue
        checked.append(f"{p.name}: {got}-up")
        if got == up:
            return p
    raise SwError(
        f"No {kind} template with {up.upper()} up was found ({'; '.join(checked) or 'no templates found'}). "
        f"Create one in SolidWorks (new {kind}, choose the {up.upper()}-axis-up orientation, save as a template) "
        "or pass template=<path>.")
