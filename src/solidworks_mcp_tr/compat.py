"""Version awareness: which SOLIDWORKS versions are supported, and which API members each one has.

`data/api_matrix.json` (built by tools/build_api_matrix.ps1 from the interop assemblies of SOLIDWORKS 2024-2027)
lists every interface, member and swconst value that is missing from, or differs between, those versions.
Anything not listed exists in all of them. Tools use `has()` to pick a code path that the running version
supports, and `missing_member_message()` turns an AttributeError from an early-bound wrapper (a member that the
running version's type library does not have) into a clear message instead of a Python error.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from .errors import SwError

# SOLIDWORKS major revision number (first field of ISldWorks.RevisionNumber) -> release year
SUPPORTED: dict[int, int] = {32: 2024, 33: 2025, 34: 2026, 35: 2027}
OLDEST, NEWEST = min(SUPPORTED), max(SUPPORTED)


def year(major: int) -> int:
    return major + 1992


def label(major: int) -> str:
    return f"SOLIDWORKS {year(major)}"


@lru_cache(maxsize=1)
def matrix() -> dict[str, Any]:
    path = Path(__file__).with_name("data") / "api_matrix.json"
    return json.loads(path.read_text(encoding="utf-8-sig"))


def levels(tool: str) -> dict[str, str]:
    """Capability level of a tool per SOLIDWORKS version ({"2024": "pilot", ..., "2027": "verified"}): verified
    when a live integration test that passed on that version runs it, pilot otherwise (see tools/build_capabilities.py)."""
    per = matrix().get("capabilities", {}).get("tools", {}).get(tool, {})
    return {str(year(int(m))): lvl for m, lvl in per.items()}


def level_summary(major: int) -> dict[str, Any]:
    """How many tools are verified or pilot on one version, with the pilot tool names and the test evidence."""
    caps = matrix().get("capabilities", {})
    key = str(major)
    pilot = sorted(t for t, per in caps.get("tools", {}).items() if per.get(key, "pilot") != "verified")
    out: dict[str, Any] = {"verified": len(caps.get("tools", {})) - len(pilot), "pilot": len(pilot)}
    if pilot and len(pilot) <= 20:
        out["pilot_tools"] = pilot
    if ev := caps.get("evidence", {}).get(key):
        out["evidence"] = ev
    else:
        out["note"] = f"No live test run on {label(major)} yet: every tool is pilot there, so check each result."
    return out


def versions_with(iface: str, member: str | None = None) -> list[int]:
    """Versions (major numbers) whose API has the interface, or the interface member. A name the matrix does
    not list exists in every version it covers."""
    m = matrix()
    if iface in m["interfaces"]:
        have = list(m["interfaces"][iface])
        if member is None:
            return have
    else:
        have = list(m["versions"])
    if member is None:
        return have
    key = f"{iface}.{member}"
    return [v for v in m["members"].get(key, have) if v in have]


def has(iface: str, member: str | None = None, major: int | None = None) -> bool:
    """Whether the running (or the given) SOLIDWORKS version has the interface or member. Versions newer than
    the matrix are assumed to keep everything the newest known version has."""
    if major is None:
        major = running_major()
    vs = versions_with(iface, member)
    if major > max(matrix()["versions"]):
        return max(matrix()["versions"]) in vs
    return major in vs


def since(iface: str, member: str | None = None) -> int | None:
    vs = versions_with(iface, member)
    return min(vs) if vs else None


def running_major() -> int:
    from .com import SW

    return int(str(SW.revision()).split(".")[0])


def support_status(major: int) -> dict[str, Any]:
    if major in SUPPORTED:
        return {"supported": True, "tested": major == NEWEST}
    if major > NEWEST:
        return {"supported": True, "tested": False,
                "note": f"{label(major)} is newer than this server knows ({label(NEWEST)}); tools are expected to work but are untested."}
    return {"supported": False,
            "note": f"{label(major)} is older than {label(OLDEST)}, the oldest version this server supports. Some tools will fail."}


def require(iface: str, member: str | None, what: str) -> None:
    """Raise a NOT_SUPPORTED error when the running version lacks an API that `what` needs."""
    major = running_major()
    if has(iface, member, major):
        return
    first = since(iface, member)
    name = f"{iface}.{member}" if member else iface
    newer = f" It needs {label(first)} or newer." if first else ""
    raise SwError(f"NOT_SUPPORTED: {what} is not available in {label(major)} ({name} is missing from its API).{newer}")


_ATTR_RE = re.compile(r"\.(I[A-Z]\w*) instance at .*has no attribute '(\w+)'")


def missing_member_message(e: AttributeError) -> str | None:
    """Explain an AttributeError raised by an early-bound SOLIDWORKS wrapper, or None if it is something else."""
    m = _ATTR_RE.search(str(e))
    if not m:
        return None
    iface, member = m.groups()
    try:
        major = running_major()
    except Exception:  # noqa: BLE001 - explaining an error must not raise another one
        return None
    first = since(iface, member)
    if first is None or first <= major:
        return None
    return (f"NOT_SUPPORTED: {iface}.{member} is not in the API of {label(major)}; it was added in {label(first)}. "
            "This operation needs a newer SOLIDWORKS.")
