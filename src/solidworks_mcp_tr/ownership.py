"""Which open documents the agent may change.

A document belongs to the server when it appeared while a tool call was running (new_document, open_document,
import_file, create_drawing, a component opened by an assembly tool, a SaveAs under a new name). A document
that was already open when the server first looked, or that appeared between tool calls, was opened by the
user: tools that change models refuse to touch it until activate_document(..., allow_edit=true) unlocks it.
This keeps an agent from silently editing the engineer's own work.
"""

from __future__ import annotations

from typing import Any

from .com import SW

OWNED: set[str] = set()
UNLOCKED: set[str] = set()

# Tools that change files or create documents but never modify the active document's model
DOES_NOT_EDIT_ACTIVE = {
    "new_document", "open_document", "import_file", "activate_document", "export", "create_drawing", "release",
    "doc_pack", "sim_list", "dialog_list", "dialog_respond", "sw_api_refs",
}


def key(doc: Any) -> str:
    d = SW.cast(doc, "IModelDoc2")
    return (d.GetPathName() or d.GetTitle() or "").lower()


def open_keys() -> set[str]:
    """Keys of every document open in SolidWorks (visible or not)."""
    out: set[str] = set()
    docs = SW.app.GetDocuments() or ()
    for d in docs:
        try:
            out.add(key(d))
        except Exception:  # noqa: BLE001 - a document closing while we look
            continue
    return out


def adopt_new(before: set[str]) -> None:
    """Mark documents that appeared during a tool call as the server's, and forget closed ones."""
    now = open_keys()
    OWNED.update(now - before)
    OWNED.intersection_update(now)
    UNLOCKED.intersection_update(now)


def unlock(doc: Any) -> None:
    UNLOCKED.add(key(doc))


def editable(doc: Any) -> bool:
    k = key(doc)
    return k in OWNED or k in UNLOCKED


def status(doc: Any) -> str:
    k = key(doc)
    return "server" if k in OWNED else ("user, unlocked" if k in UNLOCKED else "user")
