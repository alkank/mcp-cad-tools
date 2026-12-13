# Contributing

```powershell
git clone https://github.com/alkank/mcp-cad-tools; cd mcp-cad-tools
uv sync
uv run ruff check src tests
uv run pytest tests/test_units.py tests/test_shapes.py tests/test_compat.py   # no SOLIDWORKS needed
uv run pytest -m integration                                                   # needs SOLIDWORKS
```

Rules that keep the server working on SOLIDWORKS 2024 to 2027:

- Every API member that is not in all four versions must be behind `compat.has(...)` (with a fallback) or
  `compat.require(...)` (with a clear NOT_SUPPORTED error). `tests/test_compat.py` fails otherwise.
  `src/solidworks_mcp_tr/data/api_matrix.json` lists what differs; rebuild it with
  `powershell -File tools/build_api_matrix.ps1` when a new SOLIDWORKS version is added.
- Do not assume Y-up: read plane normals (`orientation.describe`) instead of hard-coding "Top is XZ".
- Lengths are millimetres and angles degrees at the tool boundary; the SOLIDWORKS API uses metres and radians.
- Integration tests create, save and close only their own documents.
- Tool descriptions and error messages are in English; the README is bilingual (Turkish and English).
