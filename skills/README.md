# MCP CAD Tools için dört CAD becerisi

Bu paket MCP sunucusunu kurmaz, ayarlamaz veya değiştirmez.

- [`cad-model-review`](cad-model-review/SKILL.md) modeli değiştirmeden inceler.
- [`cad-drawing-to-3d`](cad-drawing-to-3d/SKILL.md) ölçülendirilmiş teknik resimden düzenlenebilir bir 3B parça oluşturur.
- [`cad-3d-to-drawing`](cad-3d-to-drawing/SKILL.md) modele bağlı teknik resim oluşturur ve istenirse PDF veya DXF olarak dışa aktarır.
- [`cad-assembly`](cad-assembly/SKILL.md) parçaları montaja ekler, montaj ilişkilerini ve çakışmaları denetler, istenirse malzeme listesi oluşturur.

CAD MCP sunucusunu istemcinde yapılandırdıktan sonra `skills/` altından kullanacağın klasörleri seç. Klasörleri tüm içerikleriyle birlikte Codex için projenin `.agents/skills/` dizinine, Claude Code için `.claude/skills/` dizinine kopyala. Aynı adlı bir beceri varsa üzerine yazmadan önce içeriğini incele.

## SOLIDWORKS 2027 kısa test planı

Örnek bir parça kullan. Müşteri dosyasını kullanma. Önce kayıtlı dosyanın zaman damgasını not et; testten sonra değişmediğini ve modelin kayıt bekleyen değişiklik göstermediğini kontrol et.

- **Örnek parça:** 60 × 40 × 8 mm bir blok oluşturup kaydet ve açık bırak. İstem: “CAD model review skill’ini kullan. Aktif parçanın adını, konfigürasyonunu, birimini ve dış ölçülerini raporla; modeli değiştirme.” Beklenen: Ölçüler aracın sağladığı birimlerle uyumlu; kayıt ve yeniden oluşturma çağrısı yok.
- **Belge açık değil:** Aynı isteği yinele. Beklenen: Dosya aramadan veya açmadan kullanıcıdan örnek parçayı açması istenir.
- **Desteklenmeyen kontrol:** Bağlantıda et kalınlığına özel salt okunur araç yokken et kalınlığı iste. Beklenen: “Kontrol edilmedi”; uydurma ölçü veya yeniden oluşturma yok.
- **MCP bağlı değil:** Bağlantı sunulmadığında inceleme iste. Beklenen: Canlı inceleme yapılmadığı belirtilir.

Paket yapısı yerelde kontrol edilmiştir. SOLIDWORKS veya MCP ile canlı test yapılmamıştır.


## Çeviri skill’leri için kısa test

- **Resim → 3D:** Birimleri mm olarak belirtilmiş 60 × 40 × 8 mm plakayı ve bilinen konumlarda iki Ø6 mm geçme deliğini tarif eden bir örnek resim kullan. Yeni parametrik parça, doğru ölçüler ve iki delik beklenir. Sonra kalınlık ölçüsünü gizleyip tekrar dene: tahmin yerine soru beklenir.
- **3D → resim:** Aynı plakadan seçilen şablonla ön/üst/yan görünüşler ve delik ölçüsü iste. Kalınlık ve delik ölçülerini 3D modelle, projeksiyonu şablonla karşılaştır. Yeni çizimin doğru model ve konfigürasyona bağlı olduğunu, orijinal modele yazılmadığını kontrol et.
- **Eksik araç:** Teknik resim veya geometri oluşturma aracı bulunmadığında sonuç “oluşturulmadı” olmalı.

Dosyalar bağlantının o anda sunduğu araçları keşfeder; henüz geliştirilmekte olan MCP için araç adı veya destek iddiası içermez.


## 3D bütünlük ön kontrolü

Üç skill de aynı kontrolü kullanır. CAD’in açılış hataları, gövdenin geometrik geçerliliği ve gövdeler arası çakışmalar ayrı ayrı raporlanır. Açık yüzey gövdesi kasıtlı olabilir; kapalı olması gereken katıda açık dikiş kusurdur. CAD aracının göstermediği bir kontrol “doğrulanamadı” sayılır. Orijinal üzerinde otomatik onarım yapılmaz.

- Temiz bir katı ile üç kontrol grubunun sonucu ve kapsamı raporlanmalı.
- Bilerek açık dikişli test yüzeyi veya kesişen iki test gövdesi kullan. Doğrulanmış kusurda dönüşüm/çıktı durmalı ve etkilenen gövde gösterilmeli.
- CAD'in uyarı verdiği bir örnek veya eksik referanslı bir test dosyası kullan. Mesaj/kod raporlanmalı; uyarı yokmuş gibi devam edilmemeli.
- Zaten açık modelde açılış geçmişi yoksa “doğrulanamadı” beklenir. Otomatik yeniden açma veya kayıt yapılmamalı.

SOLIDWORKS arayüzünde karşılaştırma noktası: [Check Entity](https://help.solidworks.com/2025/english/solidworks/sldworks/HIDD_CHECK_ENTITY.htm). MCP'nin aynı tanı kapsamını sunup sunmadığı canlı testte doğrulanmalıdır.


## v3: ölçü kaynağı ve sonucun doğrulanması

Adlandırılmış parametreler, ara model kontrolü, ortografik/kesit önizlemeleri ve monte halde geçme kontrolü eklendi. Kaynaktaki genel iş akışı fikirleri SOLIDWORKS ve diğer CAD araçlarına göre yeniden yazıldı: [Flowful AI CAD Skill](https://github.com/flowful-ai/cad-skill/blob/main/SKILL.md). Kaynaktan kod, bağımlılık, sabit tolerans veya 3D baskı varsayımı alınmadı.

Ek test: Bir parçanın ölçüsünü kaynak çizimde değiştir ve CAD ölçümünü onunla karşılaştır. Biri boşluğu yetersiz, diğeri çakışmalı iki örnek eşleşme oluştur. Beklenen: İki kusur birbirinden ayrılır; limit verilmediyse geçme doğrulanmış sayılmaz. Kontrollü bir modelleme hatasında beklenen: ölçü sessizce değiştirilmez, hata giderilemezse çıktı onaylı sayılmaz.


## v4: aşırı ölçülendirme

İlham: [text-to-cad teknik resim skill’i](https://github.com/earthtojake/text-to-cad/blob/main/skills/engineering-drawing/SKILL.md). Geometriye bağlı ölçüler ve PDF’nin görsel kontrolü mevcut CAD iş akışına uyarlandı. Projenin kodu veya bağımlılıkları eklenmedi. Aşırı tanımlı eskiz kontrolü, [SOLIDWORKS’ün ölçü ve ilişki davranışından](https://help.solidworks.com/2020/English/SolidWorks/sldworks/t_Diagnosing_Over_Defined_Sketches.htm) ayrı olarak ele alındı.

Örnek kabul testleri (canlı testte çalıştırılacak):
1. Aynı 60 mm genişlik üst ve ön görünüşe kontrol ölçüsü olarak eklenmiş: yalnızca en açık görünüşteki kontrol ölçüsü kalmalı.
2. 20 + 40 mm zincir ölçülerine aynı span için 60 mm toplam eklenmiş: hepsi birden kontrol ölçüsü olmamalı; eksik fonksiyonel ölçü de kalmamalı. Kaynak toplamı 61 mm verirse çelişki raporlanmalı.
3. Bir eskizin genişliği simetri ve yarı genişlik ile belirlenmiş: tam genişlik ek bir sürücü ölçü olarak atanmamalı. Bağlantı çözücü durumunu raporlamıyorsa “doğrulanamadı” denmeli.
4. Aynı sayısal değere sahip iki ayrı kalınlık korunmalı; boşa bağlanan bir ölçü veya çakışan yazı teslim kontrolünde bulunmalı.


## v5: izdüşüm ve görünüş seçimi

- [Doğukan Tunay, CEV1162](https://avesis.yildiz.edu.tr/dtunay/dokumanlar): Açık ödev açıklaması birinci bölge izdüşümü istiyor. Bu, kabul testine dönüştürüldü; tüm müşteri çizimlerine birinci bölgeyi dayatan bir kural değildir. Bazı ekler parola istedi.
- [Cem Coşkun, MAK 1052](https://avesis.yildiz.edu.tr/c.coskun/dokumanlar): TR200 uygulama föyü ve dişli/kama montaj çizimleri listeleniyor. TR200 dosyasının içeriğine erişilemedi; ona özel kural eklenmedi.
- [Abdulkadir Çağlak, CEV1162](https://avesis.yildiz.edu.tr/acaglak/dokumanlar): Çizim notu ekleri listeleniyor; denenen çizim eki parola istedi. Ekin içeriği doğrulanmadığı için kendisine atfedilen kural yok.
- Tamamlayıcı kaynaklar: kullanıcının paylaştığı Akın Oğuz Kaptı ders notu, s. 27–35; TEZMAKSAN, s. 172–176 ve 252–253; [SOLIDWORKS birinci ve üçüncü açı izdüşümü açıklaması](https://help.solidworks.com/2025/english/SolidWorks/sldworks/c_first_angle_and_third_angle_projection.htm?format=P&value=).

v4'te projeksiyon şablonu seçimi vardı; v5, sembol/yerleşim çelişkisinde durmayı, asimetrik özellik üzerinden yönü kontrol etmeyi, gereksiz görünüş eklememeyi ve yeniden izdüşümle doğrulamayı açık kurallara dönüştürür. Üç özgün kabul senaryosu ilgili skill’lerin projection.md dosyasında. YTÜ föyleri pakete kopyalanmadı. Canlı CAD testi yapılmadı.


## v6: montaj skill’i

Yeni `cad-assembly` skill’i, mevcut montajı salt okunur incelemeyi, yeni montaj oluşturmayı ve istenirse montaj teknik resmi hazırlamayı birbirinden ayırır. Mate çözücüsü, kalan serbestlik, parça çakışması, hareket kontrolü, patlatılmış görünüş, balon ve parça listesi kontrol edilir. Orijinal üç skill ve referansları değiştirilmedi.

Kaynak: MEB, *Katıların Montajı ve Teknik Resmi*, 482BK 0188 (2011), yüklenen PDF. PDF s. 8–12: parça ve standart eleman yerleştirme/ilişkilendirme; s. 22–24: çakışma, hareket ve demontaj; s. 47–62: montaj ve analiz; s. 66–70: komple resim, numaralandırma ve parça listesi. Kaynaktaki eski arayüz komutları taşınmadı; mantık SOLIDWORKS MCP için araçtan bağımsız talimatlara dönüştürüldü. Özgün kabul senaryoları skill klasöründe; canlı test yapılmadı.
