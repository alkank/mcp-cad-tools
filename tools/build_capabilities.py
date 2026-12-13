"""Writes the "capabilities" section of src/solidworks_mcp_tr/data/api_matrix.json: a level per tool and
SOLIDWORKS version.

  verified  a live integration test calls the tool, and the integration suites passed on that version
            (the runs are listed under "evidence")
  pilot     the tool's API exists in that version (tests/compat_scan.py guards every version-dependent
            call), but no live test has run it there

A tool counts as called when tests/test_integration*.py names it in c.call(...), c.fails(...) or
call_tool(name=...). Add a version to EVIDENCE only after the integration suites pass on it, then run:

  uv run python tools/build_capabilities.py           # rewrite the section
  uv run python tools/build_capabilities.py --check   # exit 1 if the file is out of date (used by the tests)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "src" / "solidworks_mcp_tr" / "data" / "api_matrix.json"

# Live runs of the integration suites, by SOLIDWORKS major version (32 = 2024 ... 35 = 2027)
EVIDENCE: dict[int, dict] = {
    35: {
        "revision": "35.0.0",
        "date": "2026-12-13",
        "ui_language": "Turkish",
        "runs": [
            "tests/test_integration.py: all tests passed (MMGS documents, Y-up)",
            "tests/test_integration_tr.py: all tests passed",
            "drawing tests also passed with MKS, CGS and IPS documents (SWMCP_TEST_UNITS)",
        ],
    },
}

LEVELS = {
    "verified": "Run by a live integration test that passed on this version (at least once; not every option).",
    "pilot": "API present in this version, but not run by a live test there: check the result.",
}

_CALL = re.compile(r"""\bc\.(?:call|fails)\(\s*["'](?:call_tool["']\s*,\s*name\s*=\s*["'])?(\w+)["']""")


def tested_tools(names: set[str]) -> set[str]:
    """Tools the integration tests call (directly or through call_tool)."""
    found: set[str] = set()
    for f in sorted((ROOT / "tests").glob("test_integration*.py")):
        for m in _CALL.finditer(f.read_text(encoding="utf-8")):
            n = m.group(1)
            if n in names:
                found.add(n)
    return found


def all_tools() -> list[str]:
    sys.path.insert(0, str(ROOT / "src"))
    from solidworks_mcp_tr import server  # noqa: F401 - registers every tool
    from solidworks_mcp_tr.registry import TOOLS

    return sorted(fn.__name__ for fn, _ in TOOLS)


def build(matrix: dict) -> dict:
    names = all_tools()
    tested = tested_tools(set(names))
    versions = [int(v) for v in matrix["versions"]]
    tools = {n: {str(v): "verified" if (n in tested and v in EVIDENCE) else "pilot" for v in versions} for n in names}
    return {"levels": LEVELS, "evidence": {str(k): v for k, v in sorted(EVIDENCE.items())}, "tools": tools}


def main() -> int:
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    caps = build(matrix)
    if "--check" in sys.argv:
        if matrix.get("capabilities") != caps:
            print("api_matrix.json capabilities are out of date: run uv run python tools/build_capabilities.py")
            return 1
        return 0
    matrix["capabilities"] = caps
    MATRIX.write_text(json.dumps(matrix, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    per = {v: sum(1 for t in caps["tools"].values() if t[v] == "verified") for v in map(str, matrix["versions"])}
    print(f"{len(caps['tools'])} tools; verified per version: {per}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
