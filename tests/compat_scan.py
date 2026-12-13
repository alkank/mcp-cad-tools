"""Static check that the server only calls SOLIDWORKS API members that every supported version has, unless
the call is guarded by compat.has(...) or compat.require(...).

A use counts as guarded when it sits in the body of an `if compat.has(...)` or follows compat.require(...) in
the same function. The scan follows the interface of each variable inside a function:
    x = SW.cast(obj, "IFoo") / SW.try_cast(obj, "IFoo")     -> IFoo
    x = SW.part(doc) / SW.assembly(doc) / SW.drawing(doc)    -> IPartDoc / IAssemblyDoc / IDrawingDoc
    x = SW.active(...) / SW.cast(...)                        -> IModelDoc2 / as cast
    sw = SW.app                                              -> ISldWorks
and also direct chains such as SW.cast(obj, "IFoo").Member. Every attribute read on a typed expression is checked
against data/api_matrix.json.

Run it on its own with:  uv run python tests/compat_scan.py
"""

from __future__ import annotations

import ast
import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "solidworks_mcp_tr"

FACTORIES = {"part": "IPartDoc", "assembly": "IAssemblyDoc", "drawing": "IDrawingDoc", "active": "IModelDoc2", "math": "IMathUtility"}
# Interfaces of untyped function parameters, by the names the code base uses for them consistently
PARAM_HINTS = {"ext": "IModelDocExtension", "sw": "ISldWorks", "drw": "IDrawingDoc", "asm": "IAssemblyDoc", "gt": "IGtol"}


@dataclass(frozen=True)
class Use:
    file: str
    line: int
    iface: str
    member: str | None  # None: the interface itself (a cast)
    versions: tuple[int, ...]
    guarded: bool


def _matrix() -> dict:
    return json.loads((PKG / "data" / "api_matrix.json").read_text(encoding="utf-8-sig"))


def _iface_of(node: ast.AST, env: dict[str, str]) -> str | None:
    """Interface of an expression, if the scan can tell."""
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "SW" and node.attr == "app":
        return "ISldWorks"
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        f = node.func
        if isinstance(f.value, ast.Name) and f.value.id == "SW":
            if f.attr in ("cast", "try_cast") and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                return str(node.args[1].value)
            if f.attr in FACTORIES:
                return FACTORIES[f.attr]
    return None


def _is_compat_call(n: ast.AST, names: tuple[str, ...]) -> bool:
    return (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
            and n.func.value.id == "compat" and n.func.attr in names)


def _guarded_lines(fn: ast.AST) -> set[int]:
    """Lines that only run when a compat check passed: the body of `if compat.has(...)`, and the whole function
    after a compat.require(...) call."""
    lines: set[int] = set()
    for n in ast.walk(fn):
        if isinstance(n, (ast.If, ast.IfExp)) and any(_is_compat_call(x, ("has",)) for x in ast.walk(n.test)):
            body = n.body if isinstance(n, ast.If) else [n.body]
            for b in body:
                lines.update(range(b.lineno, (b.end_lineno or b.lineno) + 1))
        if isinstance(n, ast.Expr) and _is_compat_call(n.value, ("require",)):
            lines.update(range(n.lineno, (getattr(fn, "end_lineno", None) or n.lineno) + 1))
    return lines


def scan(paths: list[Path] | None = None) -> list[Use]:
    m = _matrix()
    every = tuple(m["versions"])
    uses: list[Use] = []
    for path in paths or sorted(PKG.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
        for fn in funcs:
            guarded = _guarded_lines(fn)
            env: dict[str, str] = {a.arg: PARAM_HINTS[a.arg] for a in fn.args.args if a.arg in PARAM_HINTS}
            # assignments in source order (good enough: names are rarely re-typed inside one tool)
            for n in sorted((x for x in ast.walk(fn) if isinstance(x, ast.Assign)), key=lambda x: x.lineno):
                t = _iface_of(n.value, env)
                if t:
                    for tgt in n.targets:
                        if isinstance(tgt, ast.Name):
                            env[tgt.id] = t
            for n in ast.walk(fn):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) \
                        and n.func.value.id == "SW" and n.func.attr in ("cast", "try_cast") and len(n.args) >= 2 \
                        and isinstance(n.args[1], ast.Constant):
                    iface = str(n.args[1].value)
                    vs = tuple(m["interfaces"].get(iface, every))
                    if vs != every:
                        uses.append(Use(path.name, n.lineno, iface, None, vs, n.lineno in guarded))
                if isinstance(n, ast.Attribute) and not n.attr.startswith("_"):
                    iface = _iface_of(n.value, env)
                    if not iface:
                        continue
                    base = tuple(m["interfaces"].get(iface, every))
                    vs = tuple(v for v in m["members"].get(f"{iface}.{n.attr}", base) if v in base)
                    if vs != every:
                        uses.append(Use(path.name, n.lineno, iface, n.attr, vs, n.lineno in guarded))
    return uses


def main() -> int:
    bad = [u for u in scan() if not u.guarded]
    for u in scan():
        flag = "guarded" if u.guarded else "UNGUARDED"
        name = f"{u.iface}.{u.member}" if u.member else u.iface
        print(f"{flag:9} {u.file}:{u.line} {name} only in {list(u.versions)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
