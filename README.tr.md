# mcp-cad-tools

[![CI](https://github.com/alkank/mcp-cad-tools/actions/workflows/ci.yml/badge.svg)](https://github.com/alkank/mcp-cad-tools/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![SOLIDWORKS](https://img.shields.io/badge/SOLIDWORKS-2024%20%7C%202025%20%7C%202026%20%7C%202027-E2231A)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-server-6E56CF)
[![Agent skills](https://img.shields.io/badge/agent%20skills-4-orange)](skills/)
![UI languages](https://img.shields.io/badge/UI%20languages-any-blue)
![Units](https://img.shields.io/badge/units-MMGS%20%7C%20MKS%20%7C%20CGS%20%7C%20IPS-lightgrey)

**SOLIDWORKS 2024, 2025, 2026 ve 2027 için MCP sunucusu.** Claude Code, Claude Desktop, Codex, Cursor, VS Code ve diğer MCP istemcilerindeki bir yapay zekâ ajanının SOLIDWORKS'te parça, montaj, teknik resim ve analiz yapmasını sağlar.

Python paketi ve komut: `solidworks-mcp-tr` · MCP bağlantı adı: `mcp-solidworks`

[English](README.md) · **Türkçe**

---

## Ne yapar?

Ajan, milimetre ve derece ile konuşur; sunucu SOLIDWORKS COM API'sini tek bir iş parçacığında, sürümün kendi tip kütüphanesiyle (erken bağlama) çağırır. 121 araç ve bir istem (`design`) vardır: eskiz, unsur, sac metal, kaynaklı konstrüksiyon, yüzeyler, montaj ve mate'ler, teknik resim ve GD&T, malzeme, revizyon/yayın, STEP/PDF/DXF dışa aktarımı ve SOLIDWORKS Simulation.

Bu proje üç açık kaynak sunucunun en iyi yanlarını birleştirir (ayrıntılar [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)):

| Kaynak | Alınan |
|---|---|
| [0xFFD/solidworks-mcp](https://github.com/0xFFD/solidworks-mcp) (MIT) | Kod tabanı: 114 araç, mm/derece arayüzü, yol kısıtlaması, salt-okunur kip, ihracat kontrol işareti, hash zincirli denetim kaydı, istemci kurulumu |
| [soheil-mp/solidworks-mcp](https://github.com/soheil-mp/solidworks-mcp) | Fikirler: kullanıcının belgelerini koruma ve yedekleme, zaman aşımı ve diyalog yönetimi, Simulation, Pack and Go |
| [rdolan5/solidworks-mcp-2](https://github.com/rdolan5/solidworks-mcp-2) | Fikirler: isteğe bağlı ham COM API aracı (toplu çağrı, kalıcı referanslar), kayıt defterinden sürüm keşfi |

## Bu sürümde yeni olanlar

- **2024–2027 uyumluluğu.** Dört sürümün interop derlemelerinden çıkarılmış bir API matrisi (`data/api_matrix.json`, 12 740 üye) hangi üyenin hangi sürümde olduğunu bilir. Farklı olan yerlerde yedek yol kullanılır: STEP AP242 2026 öncesinde `PublishSTEP242File` ile yayımlanır, GD&T "tüm çevre" işareti 2027 öncesinde "bu taraf tüm çevre" ile çizilir. Yeni sürümde eklenmiş bir üyeye eski sürümde erişilirse anlaşılır bir `NOT_SUPPORTED` mesajı döner. `tests/test_compat.py`, korumasız sürüme bağlı her çağrıda başarısız olur.
- **Y-up ve Z-up parçalar.** SOLIDWORKS 2025'ten itibaren parçalar Z ekseni yukarı olacak şekilde oluşturulabiliyor; bazı 2027 kurulumlarında varsayılan şablon Z-up. Sunucu yönelimi varsayılan düzlemlerin geometrisinden okur ve `sw_info`, `new_document`, `start_sketch` sonuçlarında bildirir. `new_document(up_axis="y" | "z")` istenen yönelimde bir şablonu kendisi bulur.
- **Kullanıcının belgeleri korunur.** Mühendisin kendi açtığı belgeler, ajan `activate_document(ad, allow_edit=true)` çağırana kadar değiştirilmez (`PROTECTED`). Üzerine yazılacak dosyalar önce `<workspace>\backups` klasörüne kopyalanır.
- **Zaman aşımı ve diyaloglar.** Uzun süren veya bir diyalogda takılan çağrılar `TIMEOUT` / `BUSY` ile döner ve engelleyen diyaloğu adıyla söyler. `dialog_list` ve `dialog_respond`, SOLIDWORKS meşgulken bile çalışır.
- **SOLIDWORKS Simulation.** `simulate` statik (von Mises gerilmesi, yer değiştirme, akmaya göre emniyet katsayısı), frekans, burkulma ve sürekli rejim ısıl analizleri kurar, ağ örer, çözer ve sonuçları döndürür. `sim_plot` sonuç görüntüsü ve HTML raporu, `sim_list`, `sim_delete`. Simulation eklentisi ve lisansı gerekir.
- **Her arayüz dili ve birim sistemi.** Özellik, klasör, montaj ilişkisi, sayfa, görünüş ve konfigürasyon adları SOLIDWORKS'ün arayüz diline göre değişir; sunucu İngilizce varsayılan adları (`Sketch1`, `D1@Boss-Extrude1`, `Sheet1`, `Default`) özellik türünden yerel adlara çevirir, şablon ve tablo klasörlerinde İngilizce yedeğe düşer. Araç girdileri ve sonuçları her zaman mm ve derecedir; belge MMGS, MKS (SI), CGS veya IPS olabilir. `new_document` şablonun birim sistemini korur. Teknik resimler modelin birimini alır; yalnız metre ve santimetre modellerin teknik resimleri mm olur (ISO 129-1), çünkü SOLIDWORKS metrede delik açıklamalarını 0,00'a yuvarlar.
- **CAD skill'leri** (`skills/`): `cad-model-review` (salt okunur inceleme), `cad-drawing-to-3d` (teknik resimden parametrik parça), `cad-3d-to-drawing` (modele bağlı teknik resim, PDF/DXF) ve `cad-assembly` (montaj, ilişkiler, çakışma, BOM). Claude Code için `.claude/skills/`, Codex için `.agents/skills/` altına kopyalanır; ayrıntılar `skills/README.md`.
- **Pack and Go** (`doc_pack`) ve isteğe bağlı **ham API erişimi** (`sw_api`, `sw_api_batch`, `sw_api_refs`; yalnızca `--allow-raw-api` ile kaydedilir).

## Kurulum

Gereksinimler: Windows 10/11, lisanslı SOLIDWORKS 2024–2027, Python 3.10+. Sunucu SOLIDWORKS ile aynı makinede çalışır.

```powershell
uv tool install git+https://github.com/alkank/mcp-cad-tools
solidworks-mcp-tr doctor
solidworks-mcp-tr install
```

`doctor` kurulu SOLIDWORKS sürümlerini ve destek durumlarını, şablonu, Simulation eklentisini ve çalışma klasörünü denetler (`--check-templates` şablonun yönelimini de söyler). `install` bulduğu her MCP istemcisini `mcp-solidworks` adıyla yapılandırır; `--client`, `--dry-run` ve `uninstall` desteklenir. `solidworks-mcp-tr config` el ile yapılandırma için örnekler yazdırır.

## Ayarlar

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

## Bilinen sınırlar

- Canlı olarak yalnızca SOLIDWORKS 2027 (35.0) üzerinde test edildi. 2024–2026 uyumluluğu API matrisi ve statik testlerle güvence altında; bu sürümlerden gelen raporlar memnuniyetle karşılanır.
- Simulation araçları parçalarda çalışır, doğrusal analizdir; kuvvetler yüzeylere normal ve alana göre eşit dağıtılır. Montajlarda temas tanımı SOLIDWORKS'te yapılmalıdır.
- CAM ve makro/VBA çalıştırma kasıtlı olarak yoktur.
- Diğer sınırlar için [İngilizce README'deki "Limitations" listesine](README.md#limitations) bakın.
