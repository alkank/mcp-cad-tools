"""The server must work whatever language SOLIDWORKS runs in: feature, folder, mate, sheet and view names follow
the UI language, while agents (and the tool descriptions) use the English defaults. Runs without SOLIDWORKS."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from solidworks_mcp_tr import geometry as g

SRC = Path(__file__).resolve().parents[1] / "src" / "solidworks_mcp_tr"


class Feat:
    def __init__(self, name: str, type_name: str):
        self.Name, self._t = name, type_name

    def GetTypeName2(self) -> str:
        return self._t


# the same part in three UI languages: (English, Turkish, Spanish, German) names and the feature type
TREE = [
    ("Front Plane", "Ön Düzlem", "Alzado", "Vorne", "RefPlane"),
    ("Origin", "Orijin", "Origen", "Ursprung", "OriginProfileFeature"),
    ("Sketch1", "Eskiz1", "Croquis1", "Skizze1", "ProfileFeature"),
    ("Boss-Extrude1", "Ekstrüzyon1", "Extruir-Saliente1", "Linear austragen1", "Extrusion"),
    ("Sketch2", "Eskiz2", "Croquis2", "Skizze2", "ProfileFeature"),
    ("Cut-Extrude1", "Ekstrüzyon Kesme1", "Cortar-Extruir1", "Linear austragen-Schnitt1", "ICE"),
    ("Plane1", "Düzlem1", "Plano1", "Ebene1", "RefPlane"),
    ("3DSketch1", "3BEskiz1", "Croquis3D1", "3D-Skizze1", "3DProfileFeature"),
    ("Sweep1", "Süpürme1", "Barrer1", "Austragung1", "Sweep"),
    ("Fillet1", "Radyus1", "Redondeo1", "Verrundung1", "Fillet"),
    ("Surface-Extrude1", "Yüzey-Ekstrüzyon1", "Superficie-Extruir1", "Oberfläche-Linear austragen1", "ExtruRefSurface"),
    ("Mates", "Montaj İlişkileri", "Relaciones de posición", "Verknüpfungen", "MateGroup"),
    ("Concentric1", "Eş Merkezli1", "Concéntrica1", "Konzentrisch1", "MateConcentric"),
    ("Screw1", "Vida1", "Tornillo1", "Schraube1", "MateScrew"),
]


@pytest.fixture(params=[1, 2, 3], ids=["turkish", "spanish", "german"])
def lang(request, monkeypatch):
    col = request.param
    feats = [Feat(row[col], row[4]) for row in TREE]
    monkeypatch.setattr(g, "all_features", lambda doc: iter(feats))
    monkeypatch.setattr(g, "iter_features", lambda doc: iter(feats))
    monkeypatch.setattr(g, "_feature_by_exact_name", lambda doc, name: next((f for f in feats if f.Name == name), None))
    return col


@pytest.mark.parametrize("english", ["Sketch1", "Sketch2", "Boss-Extrude1", "Cut-Extrude1", "Plane1", "3DSketch1",
                                     "Sweep1", "Fillet1", "Surface-Extrude1", "Mates", "Concentric1", "Screw1"])
def test_english_default_names_resolve_in_any_language(lang, english):
    want = next(row[lang] for row in TREE if row[0] == english)
    f = g.feature_by_name(None, english)
    assert f is not None and f.Name == want


def test_localized_names_still_resolve_directly(lang):
    for row in TREE:
        assert g.feature_by_name(None, row[lang]).Name == row[lang]


def test_unknown_or_ambiguous_names_do_not_guess(lang):
    assert g.feature_by_name(None, "Sketch9") is None
    assert g.feature_by_name(None, "Loft1") is None


class Doc:
    def __init__(self, params: set[str]):
        self.params = params

    def Parameter(self, name: str):
        return object() if name in self.params else None


def test_dimension_names_map_to_the_ui_language(lang):
    sk = next(row[lang] for row in TREE if row[0] == "Sketch1")
    ex = next(row[lang] for row in TREE if row[0] == "Boss-Extrude1")
    doc = Doc({f"D1@{sk}", f"D1@{ex}"})
    assert g.local_dimension_name(doc, "D1@Sketch1") == f"D1@{sk}"
    assert g.local_dimension_name(doc, "D1@Sketch1@Part1") == f"D1@{sk}"  # the document part is localized too
    assert g.local_dimension_name(doc, "D1@Boss-Extrude1") == f"D1@{ex}"
    assert g.local_dimension_name(doc, "D7@Sketch1") == "D7@Sketch1"  # unknown: left for the caller's error


@pytest.mark.parametrize("sheets", [["Çalışma Sayfası1", "Flat"], ["Hoja1", "Hoja2"], ["Blatt1", "Blatt2"]])
def test_sheet_name_fallback(sheets):
    # the rule in tools_drawing.sheets(action='activate')
    m = re.fullmatch(r"sheet(\d+)", "Sheet1", re.I)
    assert [x for x in sheets if re.fullmatch(rf".*\D{m.group(1)}", x)] == [sheets[0]]


# English default names that must never be the only way the server finds something in a document
_ENGLISH_LITERAL = re.compile(r"^(Front|Top|Right) Plane$|^Point1@Origin$|^Sheet\d+$|^(Sketch|Plane|Axis|Boss-Extrude|"
                              r"Cut-Extrude)\d+$|@(Part|Assem)\d|^Mates$|^Annotations$")
_LOOKUPS = {"SelectByID2", "FeatureByName", "Parameter", "ActivateSheet", "GetOpenDocumentByName", "Sheet"}


def test_server_never_looks_up_english_default_names():
    """A lookup by an English default name works only on an English SOLIDWORKS. Allowed only as the last fallback
    after a language-independent attempt, marked on the line with 'any-language fallback' or in _select_origin."""
    bad = []
    for path in sorted(SRC.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for node in ast.walk(ast.parse(text)):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _LOOKUPS):
                continue
            for arg in node.args[:1]:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and _ENGLISH_LITERAL.search(arg.value):
                    line = lines[node.lineno - 1]
                    if "any-language fallback" not in line:
                        bad.append(f"{path.name}:{node.lineno}: {line.strip()}")
    assert not bad, "English default names used for lookups:\n" + "\n".join(bad)


def test_language_folders_fall_back_to_english():
    from solidworks_mcp_tr.com import with_english_fallback

    tr = r"C:\ProgramData\SolidWorks\SOLIDWORKS 2027\lang\turkish\sheetformat"
    assert with_english_fallback([tr]) == [Path(tr), Path(r"C:\ProgramData\SolidWorks\SOLIDWORKS 2027\lang\english\sheetformat")]
    en = r"C:\ProgramData\SolidWorks\SOLIDWORKS 2027\lang\english\sheetformat"
    assert with_english_fallback([en, r"D:\formats"]) == [Path(en), Path(r"D:\formats")]


# ---------------------------------------------------------------------------------------------- unit systems
@pytest.mark.parametrize(("text", "unit", "mm"), [
    ("306.21", 0, 306.21), ("0,30621", 2, 306.21), ("30.621", 1, 306.21), ("12.06", 3, 306.324),
    ("1'-0.5\"", 5, 317.5), ("2'", 5, 609.6), ("", 0, None),
])
def test_cut_list_lengths_in_any_unit_system(text, unit, mm):
    from solidworks_mcp_tr.tools_weldment import _length_mm

    assert _length_mm(text, unit) == (pytest.approx(mm) if mm is not None else None)


@pytest.mark.parametrize(("text", "unit", "deg"), [
    ("45", 0, 45.0), ("45°30'", 1, 45.5), ("45°30'36\"", 2, 45.51), ("0.7853982", 3, 45.0), ("-10°30'", 1, -10.5),
])
def test_cut_list_angles_in_any_unit_system(text, unit, deg):
    from solidworks_mcp_tr.tools_weldment import _angle_deg

    assert _angle_deg(text, unit) == pytest.approx(deg, abs=1e-4)
