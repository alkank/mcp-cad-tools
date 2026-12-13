"""Integration tests for what solidworks-mcp-tr adds: version reporting, Y-up/Z-up orientation, protection of
the user's documents, backups, dialogs, Pack and Go and Simulation. They need a real SOLIDWORKS session."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from test_integration import Session, run  # noqa: E402  (skips the module when SOLIDWORKS is missing)

pytestmark = pytest.mark.integration


def test_version_and_orientation(tmp_path: Path):
    async def body(c: Session):
        info = await c.call("sw_info")
        assert info["support"]["supported"] is True
        assert "SOLIDWORKS 2024" in info["support"]["supported_versions"]

        z = await c.call("new_document", kind="part", up_axis="z")
        try:
            assert z["orientation"]["up_axis"] == "z"
            assert z["orientation"]["planes"]["top"].startswith("normal +z")
            sk = await c.call("start_sketch", on="plane:Top")
            assert sk["normal"] == [0.0, 0.0, 1.0] and sk["part_up_axis"] == "z"
            await c.call("sketch", entities=[{"type": "rectangle", "corner1": [-10, -10], "corner2": [10, 10]}])
            await c.call("finish_sketch")
            await c.call("extrude", depth=5)
            box = await c.call("bounding_box")
            assert box["size"][2] == pytest.approx(5.0)  # Z-up: the Top-plane extrude grows along +Z
        finally:
            await c.call("close_document")

        y = await c.call("new_document", kind="part", up_axis="y")
        try:
            assert y["orientation"]["up_axis"] == "y"
            assert y["orientation"]["planes"]["front"].startswith("normal +z")
        finally:
            await c.call("close_document")

    run(tmp_path, body, "--up-axis", "template")


def _open_as_user(path: Path):
    """Open a document straight through COM, as if the engineer had opened it in SOLIDWORKS."""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    sw = win32com.client.Dispatch("SldWorks.Application")
    err = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    warn = win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, 0)
    doc = sw.OpenDoc6(str(path), 1, 1, "", err, warn)
    assert doc is not None, (err.value, warn.value)
    return sw, doc


def test_user_documents_are_protected_and_backed_up(tmp_path: Path):
    part = tmp_path / "user_part.sldprt"

    async def make(c: Session):
        await c.call("new_document", kind="part")
        await c.call("start_sketch", on="plane:Front")
        await c.call("sketch", entities=[{"type": "circle", "center": [0, 0], "radius": 10}])
        await c.call("finish_sketch")
        await c.call("extrude", depth=10)
        await c.call("save_document", path=str(part))
        await c.call("save_document", path=str(part))  # overwrite: the first file goes to backups
        await c.call("close_document")

    run(tmp_path, make)
    assert list((tmp_path / "backups").glob("user_part.*.sldprt"))

    sw, doc = _open_as_user(part)
    assert doc is not None
    try:
        async def body(c: Session):
            await c.call("activate_document", name="user_part")
            msg = await c.fails("rebuild")
            assert "PROTECTED:" in msg, msg
            info = await c.call("sw_info")
            assert info["active"]["owner"] == "user"
            act = await c.call("activate_document", name="user_part", allow_edit=True)
            assert act["owner"] == "user, unlocked"
            await c.call("rebuild")

        run(tmp_path, body)
    finally:
        path = doc.GetPathName  # late bound: a property, not a method
        sw.CloseDoc(Path(path() if callable(path) else path).name)


def test_dialogs_and_pack_and_go(tmp_path: Path):
    async def body(c: Session):
        assert isinstance((await c.call("dialog_list"))["dialogs"], list)
        if not (await c.call("dialog_list"))["dialogs"]:
            assert "No SOLIDWORKS dialog" in await c.fails("dialog_respond", button="OK")
        await c.call("new_document", kind="part")
        try:
            await c.call("start_sketch", on="plane:Front")
            await c.call("sketch", entities=[{"type": "rectangle", "corner1": [0, 0], "corner2": [20, 10]}])
            await c.call("finish_sketch")
            await c.call("extrude", depth=3)
            await c.call("save_document", path="packme.sldprt")
            packed = await c.call("doc_pack", folder="packed", prefix="P-")
            assert any(f.lower() == "p-packme.sldprt" for f in packed["files"])
        finally:
            await c.call("close_document")
        # an assembly: the packed assembly must reference the renamed packed part, not the original
        await c.call("new_document", kind="assembly")
        try:
            await c.call("insert_component", path="packme.sldprt", fix=True)
            await c.call("save_document", path="packasm.sldasm")
            packed = await c.call("doc_pack", folder="packed_asm", prefix="P-")
            names = {f.lower() for f in packed["files"]}
            assert {"p-packasm.sldasm", "p-packme.sldprt"} <= names, packed
        finally:
            await c.call("close_document")
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        sw = win32com.client.Dispatch("SldWorks.Application")
        deps = list(sw.GetDocumentDependencies2(str(tmp_path / "packed_asm" / "P-packasm.sldasm"), True, True, False) or [])
        paths = [Path(x).name.lower() for x in deps[1::2] if x]
        assert paths == ["p-packme.sldprt"], deps

    run(tmp_path, body)


def test_raw_api_is_opt_in(tmp_path: Path):
    async def without(c: Session):
        tools = {t.name for t in (await c.s.list_tools()).tools}
        assert "sw_api" not in tools and "dialog_list" in tools and "simulate" in tools

    run(tmp_path, without)

    async def with_api(c: Session):
        rev = await c.call("sw_api", path="app.RevisionNumber")
        assert str(rev["result"]).split(".")[0].isdigit()
        batch = await c.call("sw_api_batch", calls=[{"path": "app.GetDocumentCount"}, {"path": "app.NoSuchMember"}])
        assert batch["failed_at"] == 1 and len(batch["results"]) == 1
        await c.call("sw_api", path="app.GetUserPreferenceToggle", args=[0], keep_as="toggle")
        await c.call("sw_api", path="app.ActiveDoc", keep_as="nodoc")  # nothing open: None is not kept
        refs = await c.call("sw_api_refs")
        assert refs == {"refs": {"toggle": "bool"}, "active_document": None}, refs

    run(tmp_path, with_api, "--allow-raw-api")


def test_simulation_cantilever(tmp_path: Path):
    """10 x 10 x 100 mm AISI 1020 cantilever: beam theory gives 30 MPa and 0.075 mm under 0.1 MPa (100 N) on
    the top face, and a first bending mode of about 813 Hz."""

    async def body(c: Session):
        await c.call("new_document", kind="part")
        try:
            await c.call("start_sketch", on="plane:Right")
            await c.call("sketch", coords="model", entities=[{"type": "rectangle", "corner1": [0, 0, -5], "corner2": [0, 10, 5]}])
            await c.call("finish_sketch")
            bar = await c.call("extrude", depth=100)
            assert bar["volume_mm3"] == pytest.approx(10000, abs=0.5)
            box = await c.call("bounding_box")
            assert box["size"] == pytest.approx([100, 10, 10])
            x0 = round(box["min"][0], 3)
            await c.call("set_material", name="AISI 1020")
            await c.call("save_document", path="cantilever.sldprt")
            fixed = f"face@{x0},5,0"
            top = f"face@{x0 + 50},10,0"
            res = await c.s.call_tool("simulate", {"study_type": "static", "fixtures": [{"faces": [fixed]}],
                                                    "loads": [{"type": "force", "faces": [top], "value": 100}]}, read_timeout_seconds=1800)
            text = " ".join(x.text for x in res.content if getattr(x, "type", "") == "text")
            if res.is_error and "NOT_AVAILABLE" in text:
                pytest.skip(text)
            assert not res.is_error, text
            import json

            st = json.loads(text)
            assert 25 <= st["von_mises_mpa"]["max"] <= 40
            assert st["displacement_mm"]["max"] == pytest.approx(0.075, rel=0.1)
            assert st["applied"]["loads"][0]["pressure_mpa"] == pytest.approx(0.1, rel=1e-3)
            assert st.get("factor_of_safety", 0) > 1

            fr = await c.call("simulate", study_type="frequency", fixtures=[{"faces": [fixed]}], modes=3)
            assert fr["frequencies_hz"] and fr["frequencies_hz"][0] == pytest.approx(813, rel=0.06)
            listed = await c.call("sim_list")
            assert {s["study"] for s in listed["studies"]} >= {st["study"], fr["study"]}
            plot, images = await c.call("sim_plot", study=st["study"], quantity="stress")
            assert images
            await c.call("sim_delete", study=fr["study"])
        finally:
            await c.call("close_document")
            left = await c.call("dialog_list")
            for d in left["dialogs"]:  # "save Simulation data?" after closing
                await c.call("dialog_respond", dialog=d["id"], button="No")

    run(tmp_path, body)
