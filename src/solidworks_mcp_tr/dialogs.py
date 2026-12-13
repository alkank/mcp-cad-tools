"""Modal dialogs of SOLIDWORKS, found and answered through Win32 (not COM).

A modal dialog ("Do you want to save Simulation data?", a rebuild error, a VBA error) blocks every COM call
until someone answers it, so these functions never touch the COM thread: they run on the caller's thread and
work while SOLIDWORKS is blocked. Dialogs are top-level windows of class #32770 owned by SLDWORKS.exe.
Buttons are pressed with WM_COMMAND to the dialog, which works without focus; BM_CLICK does not.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

WM_COMMAND = 0x0111
DIALOG_CLASS = "#32770"


@dataclass
class Dialog:
    hwnd: int
    title: str
    text: list[str] = field(default_factory=list)
    buttons: list[dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.hwnd, "title": self.title, "text": self.text, "buttons": [b["text"] for b in self.buttons]}


def _solidworks_pids() -> set[int]:
    import win32api
    import win32con
    import win32process

    pids = set()
    for pid in win32process.EnumProcesses():
        try:
            h = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        except Exception:  # noqa: BLE001 - processes we may not open
            continue
        try:
            name = win32process.GetModuleFileNameEx(h, 0)
        except Exception:  # noqa: BLE001
            name = ""
        finally:
            win32api.CloseHandle(h)
        if name.lower().endswith("\\sldworks.exe"):
            pids.add(pid)
    return pids


def _children(hwnd: int) -> list[int]:
    import win32gui

    out: list[int] = []
    try:
        win32gui.EnumChildWindows(hwnd, lambda h, acc: acc.append(h) or True, out)
    except Exception:  # noqa: BLE001 - a window with no children raises on some Windows versions
        pass
    return out


def list_dialogs() -> list[Dialog]:
    """Visible modal dialogs owned by SOLIDWORKS, with their texts and buttons."""
    import win32gui
    import win32process

    pids = _solidworks_pids()
    if not pids:
        return []
    found: list[Dialog] = []

    def visit(hwnd: int, _: Any) -> bool:
        if not win32gui.IsWindowVisible(hwnd) or win32gui.GetClassName(hwnd) != DIALOG_CLASS:
            return True
        if win32process.GetWindowThreadProcessId(hwnd)[1] not in pids:
            return True
        d = Dialog(hwnd, win32gui.GetWindowText(hwnd))
        for c in _children(hwnd):
            if not win32gui.IsWindowVisible(c):
                continue
            cls, text = win32gui.GetClassName(c), win32gui.GetWindowText(c).strip()
            if cls == "Button" and text:
                d.buttons.append({"text": text.replace("&", ""), "id": win32gui.GetDlgCtrlID(c), "hwnd": c})
            elif cls in ("Static", "Edit", "RichEdit20W", "RICHEDIT50W") and text:
                d.text.append(text)
        found.append(d)
        return True

    win32gui.EnumWindows(visit, None)
    return found


def respond(dialog_id: int | None, button: str) -> dict[str, Any]:
    """Press a button of a SOLIDWORKS dialog by its caption (case-insensitive, '&' ignored); 'ok' and 'cancel'
    also work on dialogs whose buttons are owner-drawn."""
    import win32gui

    dialogs = list_dialogs()
    if dialog_id is not None:
        dialogs = [d for d in dialogs if d.hwnd == dialog_id]
    if not dialogs:
        raise LookupError("No SOLIDWORKS dialog is open" + (f" with id {dialog_id}." if dialog_id is not None else "."))
    if len(dialogs) > 1 and dialog_id is None:
        raise LookupError("Several SOLIDWORKS dialogs are open; pass the dialog id from dialog_list: "
                          + "; ".join(f"{d.hwnd} '{d.title}'" for d in dialogs))
    d = dialogs[0]
    want = button.strip().lower().replace("&", "")
    for b in d.buttons:
        if b["text"].lower() == want:
            win32gui.PostMessage(d.hwnd, WM_COMMAND, b["id"], b["hwnd"])
            return {"dialog": d.title, "pressed": b["text"]}
    standard = {"ok": 1, "tamam": 1, "cancel": 2, "iptal": 2, "yes": 6, "evet": 6, "no": 7, "hayir": 7, "hayır": 7}
    if want in standard:
        win32gui.PostMessage(d.hwnd, WM_COMMAND, standard[want], 0)
        return {"dialog": d.title, "pressed": want, "note": "sent as a standard command id"}
    raise LookupError(f"The dialog '{d.title}' has no button '{button}'. Buttons: {', '.join(b['text'] for b in d.buttons) or 'none found'}.")


def blocking_summary() -> str | None:
    """One line about open SOLIDWORKS dialogs, for error messages, or None when there are none."""
    try:
        ds = list_dialogs()
    except Exception:  # noqa: BLE001 - diagnostics must not raise
        return None
    if not ds:
        return None
    return "; ".join(f"[{d.hwnd}] '{d.title}'" + (f": {' '.join(d.text)[:200]}" if d.text else "")
                     + (f" (buttons: {', '.join(b['text'] for b in d.buttons)})" if d.buttons else "") for d in ds)
