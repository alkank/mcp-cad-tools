"""Calls into SOLIDWORKS Simulation (CosmosWorks) by name.

The Simulation add-in's objects do not use the dispatch ids of its own type library (cosworks.tlb): in SOLIDWORKS
2027 ICWPressure.PressureBeginEdit is id 8 in the library but 11 on the object, and ICWMesh has 30 such members.
Early binding through the library then calls the wrong member ("parameter not optional", "type mismatch"), and
the objects give no type information for late binding. This wrapper takes the argument and result types from the
type library and the dispatch id from the object itself (IDispatch.GetIDsOfNames) on every call.
"""

from __future__ import annotations

import ast
import inspect
from functools import cache
from typing import Any

import pythoncom


@cache
def _signature(cls: type, name: str) -> tuple[int, Any, tuple, str | None] | None:
    """(invoke flags, result type, argument types, result interface CLSID) of a generated method."""
    fn = getattr(cls, name, None)
    if fn is None or not callable(fn):
        return None
    try:
        tree = ast.parse(inspect.getsource(fn).strip())
    except (OSError, TypeError, SyntaxError):
        return None
    flags = ret = args = clsid = None
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        a = node.args
        if node.func.attr == "InvokeTypes" and len(a) >= 5:
            flags, ret, args = ast.literal_eval(a[2]), ast.literal_eval(a[3]), ast.literal_eval(a[4])
        elif node.func.attr == "_ApplyTypes_" and len(a) >= 6:
            flags, ret, args = ast.literal_eval(a[1]), ast.literal_eval(a[2]), ast.literal_eval(a[3])
            if isinstance(a[5], ast.Constant) and a[5].value:
                clsid = a[5].value
        elif isinstance(node.func, ast.Name) is False and node.func.attr == "Dispatch" and len(a) >= 3:
            if isinstance(a[2], ast.Constant) and a[2].value:
                clsid = a[2].value
    for node in ast.walk(tree):  # Dispatch(ret, 'Name', '{clsid}') is a plain function call
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Dispatch" and len(node.args) >= 3:
            if isinstance(node.args[2], ast.Constant) and node.args[2].value:
                clsid = node.args[2].value
    if flags is None:
        return None
    return flags, ret, args, clsid


class Sim:
    """A Simulation object called by name; results that are objects come back wrapped too."""

    __slots__ = ("_oleobj_", "_cls", "_mod", "_ids")

    def __init__(self, disp: Any, cls: type | None, mod: Any):
        object.__setattr__(self, "_oleobj_", getattr(disp, "_oleobj_", disp))
        object.__setattr__(self, "_cls", cls)
        object.__setattr__(self, "_mod", mod)
        object.__setattr__(self, "_ids", {})

    def _id(self, name: str) -> int:
        ids = self._ids
        if name not in ids:
            try:
                ids[name] = self._oleobj_.GetIDsOfNames(name)
            except pythoncom.com_error:
                raise AttributeError(f"{self._cls.__name__ if self._cls else 'Simulation object'} has no member '{name}'") from None
        return ids[name]

    def _wrap(self, value: Any, clsid: str | None) -> Any:
        if isinstance(value, tuple):
            return tuple(self._wrap(v, clsid if i == 0 else None) for i, v in enumerate(value))
        if type(value).__name__ == "PyIDispatch":
            cls = self._mod.CLSIDToClassMap.get(clsid) if clsid else None
            return Sim(value, cls, self._mod)
        return value

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        cls = self._cls
        prop = getattr(cls, "_prop_map_get_", {}).get(name) if cls else None
        if prop is not None:  # (dispid, flags, result type, argument types, name, result CLSID)
            value = self._oleobj_.InvokeTypes(self._id(name), 0, prop[1], prop[2], prop[3])
            return self._wrap(value, prop[5] if len(prop) > 5 else None)
        sig = _signature(cls, name) if cls else None
        dispid = self._id(name)
        if sig is None:  # unknown to the library: plain late-bound call
            def late(*args: Any) -> Any:
                return self._wrap(self._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_METHOD | pythoncom.DISPATCH_PROPERTYGET, True, *args), None)
            return late
        flags, ret, argtypes, clsid = sig

        def call(*args: Any) -> Any:
            full = list(args) + [pythoncom.Missing] * (len(argtypes) - len(args))
            return self._wrap(self._oleobj_.InvokeTypes(dispid, 0, flags, ret, argtypes, *full), clsid)
        return call

    def __setattr__(self, name: str, value: Any) -> None:
        put = getattr(self._cls, "_prop_map_put_", {}).get(name) if self._cls else None
        flags = put[0][2] if put else pythoncom.DISPATCH_PROPERTYPUT
        self._oleobj_.Invoke(self._id(name), 0, flags, False, getattr(value, "_oleobj_", value))

    def __eq__(self, other: object) -> bool:
        return self._oleobj_ == getattr(other, "_oleobj_", other)

    def __hash__(self) -> int:
        return hash(self._oleobj_)

    def __repr__(self) -> str:
        return f"<Sim {self._cls.__name__ if self._cls else 'object'}>"


def wrap(disp: Any, mod: Any, iface: str) -> Sim:
    return Sim(disp, getattr(mod, iface), mod)
