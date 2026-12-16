# <img src="assets/mcp-cad-tools-icon.png" width="36" alt=""> mcp-cad-tools

![mcp-cad-tools: Connect AI agents to SOLIDWORKS for 3D parts, assemblies, and drawings](assets/mcp-cad-tools-banner.webp)

[![CI](https://github.com/alkank/mcp-cad-tools/actions/workflows/ci.yml/badge.svg)](https://github.com/alkank/mcp-cad-tools/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/)
[![SOLIDWORKS](https://img.shields.io/badge/SOLIDWORKS-2024%20%7C%202025%20%7C%202026%20%7C%202027-E2231A)](https://www.solidworks.com/product/solidworks-design)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-server-6E56CF)
[![Agent skills](https://img.shields.io/badge/agent%20skills-4-orange)](skills/)
[![Reliability Rating](https://sonarcloud.io/api/project_badges/measure?project=alkank_mcp-cad-tools&metric=reliability_rating)](https://sonarcloud.io/summary/new_code?id=alkank_mcp-cad-tools)

**MCP server for SOLIDWORKS 2024, 2025, 2026 and 2027.** It lets an AI agent in Claude Code, Claude Desktop, Codex, Cursor, VS Code or any MCP client build parts, assemblies, drawings and analyses in SOLIDWORKS.

Built and maintained by [@alkank](https://github.com/alkank), an experienced CAD/CAE/CAM mechanical engineer.

Python package and command: `solidworks-mcp-tr` · MCP connection name: `mcp-solidworks`

**English** · [Türkçe](README.tr.md)

---

## What it does

The agent works in millimetres and degrees; the server calls the SOLIDWORKS COM API on one thread, early bound to the running version's own type library. There are 121 tools and one prompt (`design`): sketches, features, sheet metal, weldments, surfaces, assemblies and mates, drawings and GD&T, materials, release, STEP/PDF/DXF export and SOLIDWORKS Simulation.

It combines the best of three open-source servers (details in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)): the code base of [0xFFD/solidworks-mcp](https://github.com/0xFFD/solidworks-mcp) (MIT), the safety and Simulation ideas of [soheil-mp/solidworks-mcp](https://github.com/soheil-mp/solidworks-mcp), and the opt-in raw API idea of [rdolan5/solidworks-mcp-2](https://github.com/rdolan5/solidworks-mcp-2).

## From drawing to 3D and back

The [optional CAD skills](skills/) let an agent work in both directions. Copy the skill folders you need into `.agents/skills/` for Codex or `.claude/skills/` for Claude Code after [installing the server](#install).

- **[2D drawing to 3D part](skills/cad-drawing-to-3d/SKILL.md)** — Rebuild a dimensioned drawing as an editable parametric part. If a missing dimension changes the shape, the agent asks you for it.
- **[3D model to 2D drawing](skills/cad-3d-to-drawing/SKILL.md)** — Create a drawing linked to a part or assembly, add views and dimensions, and export a PDF or DXF.

In this SOLIDWORKS 2027 example, the server built a mounting bracket, checked its geometry and generated a four-view drawing. It found all five dimension values in the exported PDF. Select either image to see the details.

| 3D part | Drawing and PDF check |
| --- | --- |
| [![Mounting bracket with two counterbores and two tapped holes](assets/bracket-model.png)](assets/bracket-model.png) | [![Four drawing views with the five checked dimensions](assets/bracket-drawing.png)](assets/bracket-drawing.png) |

[See a separate pin and hole tolerance calculation](assets/tolerance-stack.png).

## New in this server

- **SOLIDWORKS 2024 to 2027.** An API matrix reflected from the four versions' interop assemblies (`data/api_matrix.json`, 12,740 members) tells which member exists where. Where the API differs a fallback is used: STEP AP242 is published with `PublishSTEP242File` before 2026, and the all-over GD&T modifier falls back to all-over-this-side before 2027. A member added in a newer version gives a clear `NOT_SUPPORTED` message on an older one. `tests/test_compat.py` fails on any version-dependent call without a guard.
- **Y-up and Z-up parts.** Since SOLIDWORKS 2025 a part can be created Z-up, and the default template of some 2027 installations is Z-up. The server reads the orientation from the default planes and reports it in `sw_info`, `new_document` and `start_sketch`; `new_document(up_axis="y" | "z")` finds a template with that orientation.
- **The engineer's documents are protected.** Documents the user opened are not changed until the agent calls `activate_document(name, allow_edit=true)` (`PROTECTED` otherwise). Files are copied to `<workspace>\backups` before they are overwritten.
- **Time limits and dialogs.** Calls that run long or hang on a dialog return `TIMEOUT` / `BUSY` and name the blocking dialog. `dialog_list` and `dialog_respond` work while SOLIDWORKS is busy.
- **SOLIDWORKS Simulation.** `simulate` sets up, meshes and solves static (von Mises stress, displacement, factor of safety against yield), frequency, buckling and steady-state thermal studies and returns the key results; `sim_plot` (result picture, HTML report), `sim_list`, `sim_delete`. Needs the Simulation add-in and licence.
- **Any UI language and unit system.** Feature, folder, mate, sheet, view and configuration names follow the SOLIDWORKS UI language; the server maps English default names (`Sketch1`, `D1@Boss-Extrude1`, `Sheet1`, `Default`) to the localized ones by feature type, and falls back to the English template and table folders. Tool inputs and results are always mm and degrees, whether the document shows MMGS, MKS (SI), CGS or IPS; `new_document` keeps the template's unit system. Drawings take the model's units, except that metre and centimetre models get millimetre drawings (ISO 129-1): in metres SOLIDWORKS rounds hole callouts to 0.00.
- **CAD skills** (`skills/`): `cad-model-review` (read-only review), `cad-drawing-to-3d` (parametric part from a drawing), `cad-3d-to-drawing` (associative drawing, PDF/DXF) and `cad-assembly` (assembly, mates, interference, BOM). Copy them to `.claude/skills/` for Claude Code or `.agents/skills/` for Codex; see `skills/README.md`.
- **Pack and Go** (`doc_pack`) and opt-in **raw API access** (`sw_api`, `sw_api_batch`, `sw_api_refs`, registered only with `--allow-raw-api`).
- **Checked outputs.** Every export and save checks that the file was really written in this call: SOLIDWORKS can report success and write nothing, and an older file at the same path would then pass for the result (`STALE` error). Results carry the size and SHA-256. A drawing exported to PDF is read back (`pdf_check`): one page per sheet, and every visible dimension's value found in the PDF text, with the missing ones listed.
- **Discovery mode** (`--tool-mode discovery`): the client sees three tools, `find_tools`, `describe_tool` and `call_tool`, instead of all 121. The tool list shrinks from about 41,000 tokens to about 500; every tool still runs through `call_tool` with the same checks and audit.

## Install

Use Windows 10 or 11 with Python 3.10 or newer and a licensed copy of SOLIDWORKS 2024–2027 on the same machine. The commands below also require `uv` and Git.

```powershell
uv tool install git+https://github.com/alkank/mcp-cad-tools
solidworks-mcp-tr doctor
solidworks-mcp-tr install
```

`doctor` lists the installed SOLIDWORKS versions and their support status, the template, the Simulation add-in and the workspace (`--check-templates` also reports the template's up axis). `install` registers the server as `mcp-solidworks` with every MCP client it finds (`--client`, `--dry-run`, `uninstall`). `solidworks-mcp-tr config` prints snippets for manual configuration, e.g. for Claude Code:

```powershell
claude mcp add --scope user mcp-solidworks -- solidworks-mcp-tr serve
```

The [settings table in the Turkish README](README.tr.md#ayarlar) lists the flags and their `SOLIDWORKS_MCP_TR_*` environment variables.

## Tools

All lengths are millimetres and all angles degrees, in both directions.

| Area | Tools |
|---|---|
| Design knowledge | `design_guide` |
| Session and files | `sw_info`, `new_document` (with `up_axis`), `open_document`, `import_file`, `activate_document` (with `allow_edit`), `save_document`, `export`, `close_document`, `document_settings`, `doc_pack` |
| Dialogs | `dialog_list`, `dialog_respond` |
| Sketching | `start_sketch`, `edit_sketch`, `sketch`, `list_sketch`, `modify_sketch`, `finish_sketch` |
| Features | `extrude`, `revolve`, `sweep`, `helix`, `loft`, `fillet`, `chamfer`, `shell`, `draft`, `hole`, `cosmetic_thread`, `linear_pattern`, `circular_pattern`, `driven_pattern`, `mirror`, `ref_plane`, `ref_axis` |
| Multibody and surfaces | `list_bodies`, `combine`, `move_body`, `split_body`, `delete_body`, `delete_faces`, `move_faces`, `knit_surfaces`, `thicken`, `fill_surface`, `trim_surface`, `mould_split`, `surface` |
| Weldments | `structural_member`, `trim_members`, `end_cap`, `gusset`, `cut_list`, `member_check` |
| Sheet metal | `sheet_metal_base`, `gauge_table`, `edge_flange`, `miter_flange`, `jog`, `hem`, `forming_tool`, `create_forming_tool`, `sketched_bend`, `closed_corner`, `convert_to_sheet_metal`, `flat_pattern` |
| Model tree and edits | `list_features`, `dimensions`, `set_dimensions`, `edit_feature`, `configurations`, `configuration_table`, `equations`, `feature_action`, `undo`, `rebuild` |
| Geometry and checks | `list_faces`, `list_edges`, `measure`, `mass_properties`, `bounding_box`, `check_geometry`, `tolerance_stack`, `screenshot` |
| Simulation | `simulate`, `sim_plot`, `sim_list`, `sim_delete` |
| Engineering data | `list_materials`, `set_material`, `custom_properties`, `release` |
| GD&T | `add_datum`, `add_datum_target`, `add_geometric_tolerance`, `dimxpert`, `annotation_views`, `add_surface_finish`, `add_note` |
| Drawings | `create_drawing`, `drawing_views`, `section_view`, `detail_view`, `projected_view`, `auxiliary_view`, `broken_view`, `breakout_section`, `add_view`, `sheets`, `drawing_dimension`, `view_dimensions`, `drawing_table` |
| Assemblies | `insert_component`, `list_components`, `add_mate`, `exploded_view`, `subassembly`, `motion_study`, `interference_check`, `bom` |
| Raw API (opt-in) | `sw_api`, `sw_api_batch`, `sw_api_refs` |

121 tools and one prompt (`design`) are registered by default (three more with `--allow-raw-api`; only three gateway tools with `--tool-mode discovery`, or `SOLIDWORKS_MCP_TR_TOOL_MODE=discovery`). Tools carry MCP annotations (`readOnlyHint`, `destructiveHint`) so clients can approve reads automatically.

## Version support

| SOLIDWORKS | Major | Status |
|---|---|---|
| 2027 | 35 | Supported, tested live (35.0.0.5115) |
| 2026 | 34 | Supported; API checked against the 2026 interop assemblies |
| 2025 | 33 | Supported; AP242 via `PublishSTEP242File` (no custom properties in the file) |
| 2024 | 32 | Supported; no Z-up parts in this version |

Newer versions are expected to work (the server keeps everything the newest known version has) and are reported as untested.

**Capability levels.** `api_matrix.json` also gives every tool a level per version: `verified` when a live integration test that passed on that version runs the tool (at least once, not every option), `pilot` when the API is there but no live test has run it. Today all 124 tools are verified on 2027 and all are pilot on 2024-2026. `sw_info` reports the counts for the running version, and in discovery mode `find_tools` and `describe_tool` show each tool's levels. `tools/build_capabilities.py` rebuilds the levels from the tests and the recorded runs; a unit test fails when they are out of date or claim a run that is not recorded.

## Limitations

- Only SOLIDWORKS 2027 was available for live testing; 2024 to 2026 are covered by the API matrix and static tests. Reports from those versions are welcome.
- Simulation works on parts and is linear; forces act normal to faces, spread evenly by area. Assemblies need their contacts set up in SOLIDWORKS.
- STEP AP242 needs the SOLIDWORKS MBD licence; without it `export(step_ap="auto")` falls back to AP214 and says so.
- No CAM, no macros or VBA, no PDM. Windows only, one SOLIDWORKS session at a time.
- The modelling limitations of the upstream code base apply (feature recognition of imports, Excel design tables, advanced mates and so on).
- Results are proposals for an engineer to review before release.

## Development

```powershell
git clone https://github.com/alkank/mcp-cad-tools; cd mcp-cad-tools
uv sync
uv run ruff check src tests
uv run pytest tests/test_units.py tests/test_shapes.py tests/test_compat.py
uv run pytest -m integration        # needs SOLIDWORKS; creates, saves and closes only its own documents
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the version-compatibility rules and [SECURITY.md](SECURITY.md) for the security model.

## License

MIT. Based on 0xFFD/solidworks-mcp (MIT). SOLIDWORKS is a registered trademark of Dassault Systèmes SolidWorks Corporation; this project is not affiliated with or endorsed by Dassault Systèmes.

## Acknowledgements

This repository was built with the help of Claude Code and Codex.
