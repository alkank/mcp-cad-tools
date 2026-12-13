# mcp-cad-tools

Python paketi ve komut: `solidworks-mcp-tr` · MCP bağlantı adı: `mcp-solidworks`

Python package and command: `solidworks-mcp-tr` · MCP connection name: `mcp-solidworks`

**SOLIDWORKS 2024, 2025, 2026 ve 2027 için MCP sunucusu.** Claude Code, Claude Desktop, Codex, Cursor, VS Code ve diğer MCP istemcilerindeki bir yapay zekâ ajanının SOLIDWORKS'te parça, montaj, teknik resim ve analiz yapmasını sağlar.

**MCP server for SOLIDWORKS 2024, 2025, 2026 and 2027.** It lets an AI agent in Claude Code, Claude Desktop, Codex, Cursor, VS Code or any MCP client build parts, assemblies, drawings and analyses in SOLIDWORKS.

[Türkçe](#türkçe) · [English](#english)

---

## Türkçe

### Ne yapar?

Ajan, milimetre ve derece ile konuşur; sunucu SOLIDWORKS COM API'sini tek bir iş parçacığında, sürümün kendi tip kütüphanesiyle (erken bağlama) çağırır. 121 araç ve bir istem (`design`) vardır: eskiz, unsur, sac metal, kaynaklı konstrüksiyon, yüzeyler, montaj ve mate'ler, teknik resim ve GD&T, malzeme, revizyon/yayın, STEP/PDF/DXF dışa aktarımı ve SOLIDWORKS Simulation.

Bu proje üç açık kaynak sunucunun en iyi yanlarını birleştirir (ayrıntılar [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)):

| Kaynak | Alınan |
|---|---|
| [0xFFD/solidworks-mcp](https://github.com/0xFFD/solidworks-mcp) (MIT) | Kod tabanı: 114 araç, mm/derece arayüzü, yol kısıtlaması, salt-okunur kip, ihracat kontrol işareti, hash zincirli denetim kaydı, istemci kurulumu |
| [soheil-mp/solidworks-mcp](https://github.com/soheil-mp/solidworks-mcp) | Fikirler: kullanıcının belgelerini koruma ve yedekleme, zaman aşımı ve diyalog yönetimi, Simulation, Pack and Go |
| [rdolan5/solidworks-mcp-2](https://github.com/rdolan5/solidworks-mcp-2) | Fikirler: isteğe bağlı ham COM API aracı (toplu çağrı, kalıcı referanslar), kayıt defterinden sürüm keşfi |

### Bu sürümde yeni olanlar

- **2024–2027 uyumluluğu.** Dört sürümün interop derlemelerinden çıkarılmış bir API matrisi (`data/api_matrix.json`, 12 740 üye) hangi üyenin hangi sürümde olduğunu bilir. Farklı olan yerlerde yedek yol kullanılır: STEP AP242 2026 öncesinde `PublishSTEP242File` ile yayımlanır, GD&T "tüm çevre" işareti 2027 öncesinde "bu taraf tüm çevre" ile çizilir. Yeni sürümde eklenmiş bir üyeye eski sürümde erişilirse anlaşılır bir `NOT_SUPPORTED` mesajı döner. `tests/test_compat.py`, korumasız sürüme bağlı her çağrıda başarısız olur.
- **Y-up ve Z-up parçalar.** SOLIDWORKS 2025'ten itibaren parçalar Z ekseni yukarı olacak şekilde oluşturulabiliyor; bazı 2027 kurulumlarında varsayılan şablon Z-up. Sunucu yönelimi varsayılan düzlemlerin geometrisinden okur ve `sw_info`, `new_document`, `start_sketch` sonuçlarında bildirir. `new_document(up_axis="y" | "z")` istenen yönelimde bir şablonu kendisi bulur.
- **Kullanıcının belgeleri korunur.** Mühendisin kendi açtığı belgeler, ajan `activate_document(ad, allow_edit=true)` çağırana kadar değiştirilmez (`PROTECTED`). Üzerine yazılacak dosyalar önce `<workspace>\backups` klasörüne kopyalanır.
- **Zaman aşımı ve diyaloglar.** Uzun süren veya bir diyalogda takılan çağrılar `TIMEOUT` / `BUSY` ile döner ve engelleyen diyaloğu adıyla söyler. `dialog_list` ve `dialog_respond`, SOLIDWORKS meşgulken bile çalışır.
- **SOLIDWORKS Simulation.** `simulate` statik (von Mises gerilmesi, yer değiştirme, akmaya göre emniyet katsayısı), frekans, burkulma ve sürekli rejim ısıl analizleri kurar, ağ örer, çözer ve sonuçları döndürür. `sim_plot` sonuç görüntüsü ve HTML raporu, `sim_list`, `sim_delete`. Simulation eklentisi ve lisansı gerekir.
- **Her arayüz dili ve birim sistemi.** Özellik, klasör, montaj ilişkisi, sayfa, görünüş ve konfigürasyon adları SOLIDWORKS'ün arayüz diline göre değişir; sunucu İngilizce varsayılan adları (`Sketch1`, `D1@Boss-Extrude1`, `Sheet1`, `Default`) özellik türünden yerel adlara çevirir, şablon ve tablo klasörlerinde İngilizce yedeğe düşer. Araç girdileri ve sonuçları her zaman mm ve derecedir; belge MMGS, MKS (SI), CGS veya IPS olabilir. `new_document` şablonun birim sistemini korur.
- **CAD skill'leri** (`skills/`): `cad-model-review` (salt okunur inceleme), `cad-drawing-to-3d` (teknik resimden parametrik parça), `cad-3d-to-drawing` (modele bağlı teknik resim, PDF/DXF) ve `cad-assembly` (montaj, ilişkiler, çakışma, BOM). Claude Code için `.claude/skills/`, Codex için `.agents/skills/` altına kopyalanır; ayrıntılar `skills/README.md`.
- **Pack and Go** (`doc_pack`) ve isteğe bağlı **ham API erişimi** (`sw_api`, `sw_api_batch`, `sw_api_refs`; yalnızca `--allow-raw-api` ile kaydedilir).

### Kurulum

Gereksinimler: Windows 10/11, lisanslı SOLIDWORKS 2024–2027, Python 3.10+. Sunucu SOLIDWORKS ile aynı makinede çalışır.

```powershell
uv tool install git+https://github.com/alkank/mcp-cad-tools
solidworks-mcp-tr doctor
solidworks-mcp-tr install
```

`doctor` kurulu SOLIDWORKS sürümlerini ve destek durumlarını, şablonu, Simulation eklentisini ve çalışma klasörünü denetler (`--check-templates` şablonun yönelimini de söyler). `install` bulduğu her MCP istemcisini `mcp-solidworks` adıyla yapılandırır; `--client`, `--dry-run` ve `uninstall` desteklenir. `solidworks-mcp-tr config` el ile yapılandırma için örnekler yazdırır.

### Ayarlar

| Bayrak | Ortam değişkeni | Varsayılan |
|---|---|---|
| `--workspace DIR` | `SOLIDWORKS_MCP_TR_WORKSPACE` | `%USERPROFILE%\solidworks-mcp-tr` |
| `--root DIR` (tekrarlanabilir) | `SOLIDWORKS_MCP_TR_ROOTS` (`;` ile) | yok |
| `--read-only` | `SOLIDWORKS_MCP_TR_READ_ONLY=1` | kapalı |
| `--require-marking` | `SOLIDWORKS_MCP_TR_REQUIRE_MARKING=1` | kapalı |
| `--marking-property NAME` | `SOLIDWORKS_MCP_TR_MARKING_PROPERTY` | `ExportControl` |
| `--audit-log FILE` / `--no-audit` | `SOLIDWORKS_MCP_TR_AUDIT_LOG` / `..._NO_AUDIT=1` | `<workspace>\audit\audit.jsonl` |
| `--no-launch` | `SOLIDWORKS_MCP_TR_NO_LAUNCH=1` | gerekirse SOLIDWORKS'ü başlatır |
| `--up-axis template\|y\|z` | `SOLIDWORKS_MCP_TR_UP_AXIS` | `template` |
| `--timeout SECONDS` | `SOLIDWORKS_MCP_TR_TIMEOUT` | `120` (Simulation araçları 3600) |
| `--allow-user-document-edits` | `SOLIDWORKS_MCP_TR_ALLOW_USER_DOCUMENT_EDITS=1` | kullanıcı belgeleri korunur |
| `--no-backups` | `SOLIDWORKS_MCP_TR_NO_BACKUPS=1` | yedekleme açık |
| `--allow-raw-api` | `SOLIDWORKS_MCP_TR_ALLOW_RAW_API=1` | kapalı |

### Bilinen sınırlar

- Canlı olarak yalnızca SOLIDWORKS 2027 (35.0) üzerinde test edildi. 2024–2026 uyumluluğu API matrisi ve statik testlerle güvence altında; bu sürümlerden gelen raporlar memnuniyetle karşılanır.
- Simulation araçları parçalarda çalışır, doğrusal analizdir; kuvvetler yüzeylere normal ve alana göre eşit dağıtılır. Montajlarda temas tanımı SOLIDWORKS'te yapılmalıdır.
- CAM ve makro/VBA çalıştırma kasıtlı olarak yoktur.
- Diğer sınırlar için İngilizce bölümdeki "Limitations" listesine bakın.

---

## English

### What it does

The agent works in millimetres and degrees; the server calls the SOLIDWORKS COM API on one thread, early bound to the running version's own type library. There are 121 tools and one prompt (`design`): sketches, features, sheet metal, weldments, surfaces, assemblies and mates, drawings and GD&T, materials, release, STEP/PDF/DXF export and SOLIDWORKS Simulation.

It combines the best of three open-source servers (details in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)): the code base of [0xFFD/solidworks-mcp](https://github.com/0xFFD/solidworks-mcp) (MIT), the safety and Simulation ideas of [soheil-mp/solidworks-mcp](https://github.com/soheil-mp/solidworks-mcp), and the opt-in raw API idea of [rdolan5/solidworks-mcp-2](https://github.com/rdolan5/solidworks-mcp-2).

### New in this server

- **SOLIDWORKS 2024 to 2027.** An API matrix reflected from the four versions' interop assemblies (`data/api_matrix.json`, 12,740 members) tells which member exists where. Where the API differs a fallback is used: STEP AP242 is published with `PublishSTEP242File` before 2026, and the all-over GD&T modifier falls back to all-over-this-side before 2027. A member added in a newer version gives a clear `NOT_SUPPORTED` message on an older one. `tests/test_compat.py` fails on any version-dependent call without a guard.
- **Y-up and Z-up parts.** Since SOLIDWORKS 2025 a part can be created Z-up, and the default template of some 2027 installations is Z-up. The server reads the orientation from the default planes and reports it in `sw_info`, `new_document` and `start_sketch`; `new_document(up_axis="y" | "z")` finds a template with that orientation.
- **The engineer's documents are protected.** Documents the user opened are not changed until the agent calls `activate_document(name, allow_edit=true)` (`PROTECTED` otherwise). Files are copied to `<workspace>\backups` before they are overwritten.
- **Time limits and dialogs.** Calls that run long or hang on a dialog return `TIMEOUT` / `BUSY` and name the blocking dialog. `dialog_list` and `dialog_respond` work while SOLIDWORKS is busy.
- **SOLIDWORKS Simulation.** `simulate` sets up, meshes and solves static (von Mises stress, displacement, factor of safety against yield), frequency, buckling and steady-state thermal studies and returns the key results; `sim_plot` (result picture, HTML report), `sim_list`, `sim_delete`. Needs the Simulation add-in and licence.
- **Any UI language and unit system.** Feature, folder, mate, sheet, view and configuration names follow the SOLIDWORKS UI language; the server maps English default names (`Sketch1`, `D1@Boss-Extrude1`, `Sheet1`, `Default`) to the localized ones by feature type, and falls back to the English template and table folders. Tool inputs and results are always mm and degrees, whether the document shows MMGS, MKS (SI), CGS or IPS; `new_document` keeps the template's unit system.
- **CAD skills** (`skills/`): `cad-model-review` (read-only review), `cad-drawing-to-3d` (parametric part from a drawing), `cad-3d-to-drawing` (associative drawing, PDF/DXF) and `cad-assembly` (assembly, mates, interference, BOM). Copy them to `.claude/skills/` for Claude Code or `.agents/skills/` for Codex; see `skills/README.md`.
- **Pack and Go** (`doc_pack`) and opt-in **raw API access** (`sw_api`, `sw_api_batch`, `sw_api_refs`, registered only with `--allow-raw-api`).

### Install

Requirements: Windows 10 or 11, a licensed SOLIDWORKS 2024 to 2027, Python 3.10 or newer, on the same machine.

```powershell
uv tool install git+https://github.com/alkank/mcp-cad-tools
solidworks-mcp-tr doctor
solidworks-mcp-tr install
```

`doctor` lists the installed SOLIDWORKS versions and their support status, the template, the Simulation add-in and the workspace (`--check-templates` also reports the template's up axis). `install` registers the server as `mcp-solidworks` with every MCP client it finds (`--client`, `--dry-run`, `uninstall`). `solidworks-mcp-tr config` prints snippets for manual configuration, e.g. for Claude Code:

```powershell
claude mcp add --scope user mcp-solidworks -- solidworks-mcp-tr serve
```

The settings table is in the Turkish section above (flags and `SOLIDWORKS_MCP_TR_*` environment variables).

### Tools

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

121 tools and one prompt (`design`) are registered by default (three more with `--allow-raw-api`). Tools carry MCP annotations (`readOnlyHint`, `destructiveHint`) so clients can approve reads automatically.

### Version support

| SOLIDWORKS | Major | Status |
|---|---|---|
| 2027 | 35 | Supported, tested live (35.0.0.5115) |
| 2026 | 34 | Supported; API checked against the 2026 interop assemblies |
| 2025 | 33 | Supported; AP242 via `PublishSTEP242File` (no custom properties in the file) |
| 2024 | 32 | Supported; no Z-up parts in this version |

Newer versions are expected to work (the server keeps everything the newest known version has) and are reported as untested.

### Limitations

- Only SOLIDWORKS 2027 was available for live testing; 2024 to 2026 are covered by the API matrix and static tests. Reports from those versions are welcome.
- Simulation works on parts and is linear; forces act normal to faces, spread evenly by area. Assemblies need their contacts set up in SOLIDWORKS.
- STEP AP242 needs the SOLIDWORKS MBD licence; without it `export(step_ap="auto")` falls back to AP214 and says so.
- No CAM, no macros or VBA, no PDM. Windows only, one SOLIDWORKS session at a time.
- The modelling limitations of the upstream code base apply (feature recognition of imports, Excel design tables, advanced mates and so on).
- Results are proposals for an engineer to review before release.

### Development

```powershell
git clone https://github.com/alkank/mcp-cad-tools; cd mcp-cad-tools
uv sync
uv run ruff check src tests
uv run pytest tests/test_units.py tests/test_shapes.py tests/test_compat.py
uv run pytest -m integration        # needs SOLIDWORKS; creates, saves and closes only its own documents
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the version-compatibility rules and [SECURITY.md](SECURITY.md) for the security model.

### License

MIT. Based on 0xFFD/solidworks-mcp (MIT). SOLIDWORKS is a registered trademark of Dassault Systèmes SolidWorks Corporation; this project is not affiliated with or endorsed by Dassault Systèmes.
