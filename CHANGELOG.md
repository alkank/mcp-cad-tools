# Changelog

## 0.1.0 - 2026-12-13

First release of solidworks-mcp-tr, built on the code base of 0xFFD/solidworks-mcp (MIT) with ideas from
soheil-mp/solidworks-mcp and rdolan5/solidworks-mcp-2 (see THIRD-PARTY-NOTICES.md).

- SOLIDWORKS 2024, 2025, 2026 and 2027 support: an API matrix built from the four versions' interop assemblies,
  fallbacks where the API differs (STEP AP242 publishing before 2026, the all-over GD&T modifier before 2027), clear
  NOT_SUPPORTED errors, and a static test that fails on any unguarded version-dependent call.
- Y-up and Z-up parts: orientation detection from the default planes, `new_document(up_axis=...)` with automatic
  template selection, `--up-axis`, orientation in `sw_info`, `new_document` and `start_sketch`.
- Any SOLIDWORKS UI language (English default names map to localized feature, folder, mate, sheet, view and
  configuration names) and any document unit system (MMGS, MKS, CGS, IPS); results stay in mm and degrees. Drawings of MKS
  and CGS models are shown in mm (ISO 129-1), since SOLIDWORKS rounds hole callouts to 2 decimals of the length unit.
- Protection of the engineer's own documents (`activate_document(allow_edit=true)` to unlock), automatic backups
  before files are overwritten.
- Per-call time limits with TIMEOUT and BUSY answers that name a blocking dialog; `dialog_list` and `dialog_respond`.
- SOLIDWORKS Simulation: `simulate` (static, frequency, buckling, steady thermal), `sim_plot`, `sim_list`, `sim_delete`.
- Pack and Go: `doc_pack`.
- Four agent skills in `skills/`: CAD model review, drawing to 3D, 3D to drawing and assembly.
- Checked outputs: exports and saves fail with `STALE` when the file was not rewritten in the call, and return its
  SHA-256; drawing PDFs are read back (`pdf_check`: pages per sheet, every visible dimension found in the text).
- Capability levels per tool and version in `api_matrix.json`: `verified` (run by a passing live test on that version)
  or `pilot`; shown by `sw_info`, `find_tools` and `describe_tool`, built by `tools/build_capabilities.py`.
- Discovery mode (`--tool-mode discovery`): three gateway tools (`find_tools`, `describe_tool`, `call_tool`) in place
  of the full list, about 80 times less context; every tool runs through `call_tool` with the same checks.
- Opt-in raw API access: `sw_api`, `sw_api_batch`, `sw_api_refs` with `--allow-raw-api`.
- `doctor` lists installed SOLIDWORKS versions and their support status.
