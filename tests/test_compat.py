"""Version compatibility checks that need no SOLIDWORKS."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from compat_scan import scan  # noqa: E402

from solidworks_mcp_tr import compat  # noqa: E402


def test_matrix_covers_supported_versions():
    assert compat.matrix()["versions"] == sorted(compat.SUPPORTED)
    assert compat.matrix()["all_members"] > 10000


def test_every_version_dependent_call_is_guarded():
    unguarded = [u for u in scan() if not u.guarded]
    detail = "\n".join(f"{u.file}:{u.line} {u.iface}.{u.member or ''} only in {list(u.versions)}" for u in unguarded)
    assert not unguarded, "SOLIDWORKS API used without a compat.has/require guard:\n" + detail


def test_scan_sees_the_known_guarded_paths():
    found = {(u.iface, u.member) for u in scan()}
    assert ("IModelDocExtension", "PublishSTEP242File2") in found
    assert ("IGtol", "SetAllOver") in found


@pytest.mark.parametrize(("iface", "member", "major", "expected"), [
    ("IModelDocExtension", "PublishSTEP242File2", 33, False),
    ("IModelDocExtension", "PublishSTEP242File2", 34, True),
    ("IModelDocExtension", "PublishSTEP242File", 32, True),
    ("IGtol", "SetAllOver", 34, False),
    ("IGtol", "SetAllOver", 35, True),
    ("IGtol", "SetAllOverThisSide", 32, True),
    ("IMBDSTEP242Data", None, 33, False),
    ("IModelDoc2", "GetTitle", 32, True),
    ("IGtol", "SetAllOver", 36, True),  # newer than the matrix: keeps what the newest version has
])
def test_has(iface, member, major, expected):
    assert compat.has(iface, member, major) is expected


def test_missing_member_message(monkeypatch):
    monkeypatch.setattr(compat, "running_major", lambda: 33)
    e = AttributeError("'<win32com.gen_py.SldWorks 2025 Type Library.IGtol instance at 0x1234>' object has no attribute 'SetAllOver'")
    msg = compat.missing_member_message(e)
    assert msg and msg.startswith("NOT_SUPPORTED") and "SOLIDWORKS 2027" in msg and "SOLIDWORKS 2025" in msg
    assert compat.missing_member_message(AttributeError("'dict' object has no attribute 'x'")) is None


def test_support_status():
    assert compat.support_status(35) == {"supported": True, "tested": True}
    assert compat.support_status(32)["supported"] is True
    assert compat.support_status(31)["supported"] is False
    assert compat.support_status(36)["tested"] is False
