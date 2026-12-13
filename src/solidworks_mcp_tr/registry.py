"""Shared runtime for tools: settings, path policy, audit, and the `tool` decorator.

Tool modules import from here (never from server.py), so they can be imported in any order. The
server collects everything registered here and adds it to the MCP server.
"""

from __future__ import annotations

import functools
import hashlib
import inspect
import json
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import Image
from mcp_types import ToolAnnotations

from . import compat, dialogs, ownership
from .audit import AuditLog
from .com import COM, SW, ComTimeout, on_com
from .com import configure as configure_com
from .config import Settings
from .errors import SwError

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITES = ToolAnnotations(read_only_hint=False, destructive_hint=False, open_world_hint=False)
DESTRUCTIVE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)

# (wrapper, annotations) for every tool, in definition order
TOOLS: list[tuple[Callable[..., Any], ToolAnnotations]] = []


class App:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.audit = AuditLog(settings.audit_path)
        configure_com(settings.launch, settings.visible)

    def path(self, value: str, must_exist: bool = False, suffixes: tuple[str, ...] | None = None) -> Path:
        """Resolve a user path: relative paths land in the workspace, absolute paths must be inside an allowed root."""
        if not value or not value.strip():
            raise SwError("A file path is required.")
        p = Path(value.strip().strip('"')).expanduser()
        if not p.is_absolute():
            p = self.settings.workspace / p
        p = p.resolve()
        roots = self.settings.roots
        if not any(p == r or r in p.parents for r in roots):
            allowed = ", ".join(str(r) for r in roots)
            raise SwError(f"{p} is outside the allowed folders ({allowed}). Start the server with --root to allow another folder.")
        if suffixes and p.suffix.lower() not in suffixes:
            raise SwError(f"{p.name}: expected one of {', '.join(suffixes)}.")
        if must_exist and not p.exists():
            raise SwError(f"{p} does not exist.")
        if not must_exist:
            p.parent.mkdir(parents=True, exist_ok=True)
            if p.is_file() and self.settings.backups:
                self.backup(p)
        return p

    def backup(self, p: Path) -> Path:
        """Copy a file that a tool is about to overwrite to <workspace>/backups/<name>.<time><suffix>."""
        d = self.settings.backup_dir
        d.mkdir(parents=True, exist_ok=True)
        target = d / f"{p.stem}.{time.strftime('%Y%m%d-%H%M%S')}{p.suffix}"
        n = 1
        while target.exists():
            target = d / f"{p.stem}.{time.strftime('%Y%m%d-%H%M%S')}-{n}{p.suffix}"
            n += 1
        shutil.copy2(p, target)
        return target


def file_state(p: Path) -> tuple[int, int] | None:
    """(modification time in ns, size) of a file, or None when it does not exist: taken before a write."""
    try:
        st = p.stat()
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size


def check_fresh(p: Path, before: tuple[int, int] | None, what: str) -> dict:
    """Make sure a write really produced `p` in this call. SOLIDWORKS can report success while writing nothing,
    and an older file at the same path (kept there, only copied to backups) would then pass for the result."""
    after = file_state(p)
    if after is None:
        raise SwError(f"{what}: SolidWorks reported no error but wrote no file at {p}.")
    if before is not None and after == before:
        raise SwError(f"STALE: {what}: {p.name} was not rewritten (it is the file that was already there). "
                      "Nothing was exported; check the document and try again.")
    if after[1] == 0:
        raise SwError(f"{what}: {p.name} was written but is empty.")
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return {"file": str(p), "bytes": after[1], "sha256": h.hexdigest(), "fresh": True}


APP: App | None = None


def app() -> App:
    global APP
    if APP is None:
        APP = App(Settings.from_env())
    return APP


def configure(settings: Settings) -> App:
    global APP
    settings.workspace.mkdir(parents=True, exist_ok=True)
    APP = App(settings)
    return APP


def encode(result: Any) -> Any:
    """One compact JSON text block per result (images pass through)."""
    if isinstance(result, Image):
        return result
    if isinstance(result, list) and any(isinstance(x, Image) for x in result):
        return [x if isinstance(x, Image) else encode(x) for x in result]
    if isinstance(result, str):
        return result
    return json.dumps(result, ensure_ascii=False, default=str)


def _active_title() -> str | None:
    try:
        doc = SW.app.ActiveDoc if SW._app is not None else None
        if doc is None:
            return None
        doc = SW.cast(doc, "IModelDoc2")
        return doc.GetPathName() or doc.GetTitle()
    except Exception:
        return None


def _com_message(e: Exception) -> str:
    try:
        hr, msg, exc, _ = e.args
        if exc and exc[2]:
            msg = f"{msg}: {exc[2]}"
        return f"SolidWorks COM error {hr & 0xFFFFFFFF:#010x} ({msg}). The operation was not completed."
    except Exception:
        return f"SolidWorks COM error: {e}"


def _auditable(result: Any) -> Any:
    if isinstance(result, Image):
        return None
    if isinstance(result, list):
        return [x for x in result if not isinstance(x, Image)]
    return result


def _overdue_message() -> str | None:
    """BUSY message when an earlier call still occupies the COM thread past its time limit."""
    cur = COM.current
    if cur is None:
        return None
    name, started = cur
    age = time.time() - started
    if age < app().settings.timeout:
        return None
    msg = f"BUSY: SolidWorks is still working on {name} (started {age:.0f} s ago)."
    blocking = dialogs.blocking_summary()
    if blocking:
        msg += f" A dialog is waiting for an answer: {blocking}. Answer it with dialog_respond."
    else:
        msg += " Wait and retry, or check SolidWorks for a dialog or a long rebuild."
    return msg


def _timeout_message(e: ComTimeout) -> str:
    if not e.started and e.busy_with:
        return (f"BUSY: {e.name} did not start within {e.timeout:g} s because SolidWorks is still working on "
                f"{e.busy_with[0]}. Nothing was changed by {e.name}.")
    msg = (f"TIMEOUT: {e.name} did not finish within {e.timeout:g} s. It is still running inside SolidWorks and was "
           "not cancelled; the model may change when it completes.")
    blocking = dialogs.blocking_summary()
    if blocking:
        msg += f" SolidWorks is waiting on a dialog: {blocking}. Answer it with dialog_respond, then check the result."
    return msg


def _safe_title() -> str | None:
    try:
        return on_com(_active_title, timeout=5, name="audit")
    except Exception:  # noqa: BLE001 - the audit must not hang or fail the call
        return None


def tool(annotations: ToolAnnotations, *, timeout: float | None = None, com: bool = True, requires: str | None = None):
    """Register a tool. Each call runs on the COM thread (unless com=False), is written to the audit log, and is
    refused in read-only mode unless the tool is annotated read-only. A call that runs longer than its time limit
    (`timeout`, else the server setting) returns TIMEOUT, naming any SolidWorks dialog that blocks it. Tools that
    change the active document refuse documents the user opened (see ownership.py). `requires` names a
    Settings flag that must be on for the server to register the tool. The undecorated function is returned."""

    def deco(fn):
        sig = inspect.signature(fn)
        writes = not annotations.read_only_hint
        name = fn.__name__
        guard_doc = writes and com and name not in ownership.DOES_NOT_EDIT_ACTIVE

        def body(*args, **kwargs):
            a = app()
            before = ownership.open_keys()
            try:
                if guard_doc and a.settings.protect_user_documents:
                    raw = SW.app.ActiveDoc
                    if raw is not None and not ownership.editable(raw):
                        title = SW.cast(raw, "IModelDoc2").GetTitle()
                        raise SwError(
                            f"PROTECTED: {title} was opened by the user, not by this server, so {name} will not change it. "
                            f"Ask the user first, then call activate_document(name='{title}', allow_edit=true).")
                return fn(*args, **kwargs)
            finally:
                ownership.adopt_new(before)

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            import pywintypes

            a = app()
            call_args = dict(sig.bind_partial(*args, **kwargs).arguments)
            if writes and a.settings.read_only:
                err = f"{name} changes the model or files, but the server runs in read-only mode."
                a.audit.record(name, call_args, False, error=err)
                raise SwError(err)
            limit = timeout or a.settings.timeout
            try:
                if not com:
                    result = fn(*args, **kwargs)
                else:
                    if busy := _overdue_message():
                        raise SwError(busy)
                    result = on_com(lambda: body(*args, **kwargs), timeout=limit, name=name)
            except SwError as e:
                a.audit.record(name, call_args, False, error=str(e), document=_safe_title())
                raise
            except ComTimeout as e:
                msg = _timeout_message(e)
                a.audit.record(name, call_args, False, error=msg)
                raise SwError(msg) from None
            except pywintypes.com_error as e:
                msg = _com_message(e)
                a.audit.record(name, call_args, False, error=msg, document=_safe_title())
                raise SwError(msg) from None
            except AttributeError as e:
                msg = compat.missing_member_message(e) or f"Internal error in {name}: AttributeError: {e}"
                a.audit.record(name, call_args, False, error=msg, document=_safe_title())
                raise SwError(msg) from e
            except Exception as e:  # noqa: BLE001 - report and audit unexpected failures instead of an empty error
                msg = f"Internal error in {name}: {type(e).__name__}: {e}"
                a.audit.record(name, call_args, False, error=msg, document=_safe_title())
                raise SwError(msg) from e
            a.audit.record(name, call_args, True, result=_auditable(result), document=_safe_title() if com else None)
            return encode(result)

        wrapper.requires = requires  # type: ignore[attr-defined]
        TOOLS.append((wrapper, annotations))
        return fn

    return deco
