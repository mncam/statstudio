# StatStudio

SPSS'in temel özelliklerini sade, Türkçe bir arayüzle sunan, **Windows ve macOS'ta** çalışan masaüstü istatistik uygulaması.

- **Kabuk:** Rust + [Tauri 2](https://tauri.app) (küçük, hızlı, yerel pencere)
- **Hesaplama motoru:** Python — pandas, SciPy, statsmodels, pyreadstat, matplotlib
- **Arayüz:** HTML/CSS/JS (çerçevesiz), Tauri WebView içinde

```
ui/ (arayüz) ──invoke("engine_call")──▶ Rust (src-tauri) ──stdin/stdout JSON──▶ Python (engine/)
```

Rust, Python motorunu ayrı bir süreç olarak başlatır, çökerse yeniden başlatır ve uygulama kapanınca sonlandırır.
Dağıtımda motor PyInstaller ile bir klasöre derlenip uygulamanın kaynaklarına gömülür; **son kullanıcının Python kurmasına gerek yoktur.**

## Özellikler

| SPSS menüsü | StatStudio |
|---|---|
| **Veri Görünümü** | Elle veri girişi, Excel'den kopyala-yapıştır, satır/sütun ekle-sil, değer etiketlerini göster, filtrelenmiş vakaları üstü çizili gösterme |
| **Değişken Görünümü** | Ad, tür, ondalık, etiket, değer etiketleri (hazır Likert/Evet-Hayır şablonları), kullanıcı tanımlı kayıp değerler, ölçek türü |
| **Dosya** | SPSS `.sav/.zsav/.por`, Excel `.xlsx`, CSV (`;` ve ondalık virgül otomatik), Stata `.dta` aç; `.sav`, `.xlsx`, `.csv` kaydet — etiketler korunur |
| **Veri** | Vakaları sırala, Vaka seç (filtre) |
| **Dönüştür** | Değişken hesapla (MEAN, SUM, SD, LN…), aynı/farklı değişkene yeniden kodla (`thru`, `lowest`, `highest`, `else`), Z puanları |
| **Betimsel** | Frekanslar, Betimleyiciler, Keşfet (Shapiro-Wilk, K-S/Lilliefors, Q-Q, kutu grafiği), Çapraz tablolar (χ², Fisher, Cramer V) |
| **Ortalamaları karşılaştır** | Tek örneklem / bağımsız (Levene + Welch) / eşleştirilmiş t testleri, Cohen d; Tek yönlü ANOVA (Welch, Brown-Forsythe, η², ω², Tukey, Bonferroni, Games-Howell) |
| **Korelasyon** | Pearson, Spearman, Kendall tau-b; saçılım matrisi |
| **Regresyon** | Doğrusal (β, VIF, Durbin-Watson, artık grafikleri, kukla kodlama), İkili lojistik (Exp(B), Nagelkerke, Hosmer-Lemeshow, sınıflandırma tablosu) |
| **Parametrik olmayan** | Ki-kare uyum iyiliği, Mann-Whitney U, Wilcoxon, Kruskal-Wallis (+ Dunn), Friedman (+ Kendall W) |
| **Ölçek / Boyut indirgeme** | Cronbach α (madde silinirse α), Faktör analizi (KMO, Bartlett, Varimax, scree) |
| **Grafikler** | Histogram, kutu, saçılım, çubuk |
| **Çıktı Görüntüleyici** | SPSS tarzı tablolar, gezgin, tabloyu **APA 7 biçiminde** (Times New Roman, yalnız yatay çizgiler) Word'e kopyala, HTML'ye aktar, yazdır/PDF |
| **Makalede raporlama** | Her analizin sonunda: APA 7 yazım önerileri, önerilen tablo sütunları ve verinizden üretilmiş, simgeleri italik, kopyalanabilir sonuç cümlesi |
| **Güç Analizi (G*Power)** | A priori / post hoc / duyarlılık; t testleri, ANOVA, çoklu regresyon, korelasyon, χ²; güç eğrisi ve Yöntem bölümü cümlesi. Sonuçlar G*Power 3.1 ile birebir aynıdır (testlerde doğrulanır) |
| **Python konsolu (RStudio tarzı)** | Betik düzenleyici (renklendirme, Ctrl+Enter ile satır/seçim çalıştırma), konsol, Ortam/Geçmiş/Paketler ve Grafikler/Yardım panelleri; `df`, `meta`, `pd`, `np`, `stats`, `sm`, `smf`, `plt` hazır; `df` değişikliklerini tek tuşla veri setine aktarma |
| **Yöntem metni** | Makale → Yöntem metni: bu oturumdaki analizler için Yöntem/Veri Analizi paragrafları, motorun gerçek Python ve paket sürümleri (pandas, NumPy, SciPy, statsmodels, matplotlib, pyreadstat) ve APA 7 kaynakça; her analizin çıktısında ayrıca kendi yöntem paragrafı |
| **Veri görünümü** | Sütun genişliği başlık kenarından sürüklenir (çift tık: içeriğe sığdır; genişlikler .sav dosyasına kaydedilir); sütunlar başlıktan, değişkenler Değişkenler sayfasında ⋮⋮ tutamacından sürüklenerek yeniden sıralanır |
| **Form ile veri girişi** | Her vaka ayrı bir form: değer etiketli değişkenler tıklanabilir seçenekler (↑/↓ ile de seçilir), sayı biçimi anında denetlenir, kayıp ve etiketsiz değerler işaretlenir. Enter sonraki alan, son alanda yeni vaka; PgUp/PgDn vakalar arasında. Veri tablosunda satır numarasına çift tıklamak o vakayı formda açar |
| **Son dosyalar** | Dosya → Son dosyalar ve karşılama ekranındaki liste; "Açılışta son dosyayı otomatik aç" seçeneği (masaüstünde dosya diskten güncel hâliyle okunur) |
| **Python paket yöneticisi** | PyPI'dan paket kurma, sürüm listesi ve sürüm değiştirme, .whl dosyasından kurma, kaldırma / varsayılana dönme. Paketler kullanıcı klasörüne kurulur ve uygulamayla gelen sürümlerin önüne geçer; motor veriyi kaybetmeden yeniden başlatılır. Kurulan bir paket motoru bozarsa uygulama güvenli kipte açılır |
| **Arayüz** | Office tarzı şerit (Giriş, Veri, Dönüştür, Analiz, Grafikler, Makale, Görünüm; Ctrl+F1 ile daraltma), Notion tarzı kenar çubuğu ve sayfa düzeni, açık / koyu / sistem teması, uygulamaya özel başlık çubuğu (macOS'ta trafik ışıklarıyla bütünleşik, Windows'ta özel pencere düğmeleri) |

Kullanıcı dostu eklemeler:
- **🧭 Test Seçim Rehberi:** Birkaç soruyla hangi analizin uygun olduğunu önerir ve iletişim kutusunu açar.
- **💡 Sonuç yorumu:** Her analizin altında APA tarzı, Türkçe bir özet cümlesi.
- Her iletişim kutusunda testin ne işe yaradığını anlatan kısa açıklama; seçimler hatırlanır.
- Sürükle-bırak ile dosya açma; değişkenleri listeler arasında çift tıklama veya sürükleme ile taşıma.

## Geliştirme

### 1. Python motoru (her yerde)

```bash
python -m venv .venv
```
```bash
.venv/bin/pip install -r engine/requirements.txt pytest      # Windows: .venv\Scripts\pip
```
```bash
.venv/bin/python -m pytest -q engine/tests
```

### 2. Rust olmadan tarayıcıda deneme

```bash
.venv/bin/python engine/dev_server.py
```
Ardından http://127.0.0.1:8765 adresini açın. Arayüz, Tauri yoksa otomatik olarak bu sunucuyu kullanır.

### 3. Masaüstü uygulaması (Tauri)

Gerekenler: [Rust](https://rustup.rs), Node.js 18+, Windows'ta WebView2 (Windows 10/11'de hazır gelir) ve
MSVC Build Tools; macOS'ta Xcode Command Line Tools.

```bash
npm install
```
```bash
npm run dev
```
Geliştirme modunda Rust, `.venv` içindeki Python'u (yoksa sistem `python3`/`python`) kullanarak `engine/main.py`'yi çalıştırır.
Başka bir yorumlayıcı için `STATSTUDIO_PYTHON` ortam değişkenini ayarlayın.

### 4. Dağıtım paketi (.dmg / .msi / .exe / .deb / .rpm / .AppImage)

```bash
.venv/bin/pip install pyinstaller
```
```bash
.venv/bin/python scripts/build_engine.py
```
```bash
npm run build
```
Çıktılar `src-tauri/target/release/bundle/` altında oluşur. Her platform kendi paketini kendisi derler
(macOS'ta .dmg, Windows'ta .msi/.exe, Linux'ta .deb/.rpm/.AppImage). Hepsini birden almak için `.github/workflows/build.yml` iş akışını
GitHub Actions'ta çalıştırın: `v*` etiketi itildiğinde Windows, macOS Apple Silicon, macOS Intel ve Linux paketlerini üretir.

> İmzasız macOS uygulamasını ilk açışta Finder'da sağ tık → **Aç** deyin. Kurumsal dağıtım için Apple Developer
> imzası ve noterlemesi, Windows için kod imzalama sertifikası önerilir.

## Proje yapısı

```
engine/                 Python istatistik motoru
  main.py               Tauri köprüsü (satır başına bir JSON istek/yanıt)
  dev_server.py         Tarayıcıda geliştirme için HTTP sunucusu
  statengine/
    dataset.py          Veri + değişken bilgileri (etiket, kayıp, ölçek), filtre
    expr.py             Hesapla/Filtre ifadeleri için güvenli değerlendirici
    fileio.py           .sav/.xlsx/.csv/.dta okuma-yazma, örnek veri
    transform.py        Hesapla, yeniden kodla, sırala
    procs_basic.py      Frekanslar, betimleyiciler, keşfet, çapraz tablolar
    procs_compare.py    t testleri, ANOVA, parametrik olmayan testler
    procs_model.py      Korelasyon, regresyon, güvenilirlik, faktör, grafikler
    api.py              Komut dağıtıcısı
  tests/                pytest (sonuçlar SciPy/statsmodels ile karşılaştırılır)
src-tauri/              Rust kabuğu (süreç yönetimi, kaydet iletişim kutusu)
ui/                     Arayüz (index.html, styles.css, dialogs.js, app.js)
scripts/build_engine.py Motoru PyInstaller ile src-tauri/engine-dist/ altına derler
```

## Yeni analiz eklemek

1. `engine/statengine/procs_*.py` içinde `@proc("kimlik", "Başlık")` ile bir fonksiyon yazın; `out.table(...)`,
   `out.figure(...)`, `out.interpret(...)` ile çıktı üretin.
2. `ui/dialogs.js` içindeki `DIALOGS` nesnesine aynı kimlikle değişken yuvalarını ve seçenekleri tanımlayın,
   `MENUS` içine menü öğesini ekleyin.
3. `engine/tests/test_engine.py` içindeki `ALL` sözlüğüne örnek girdi ekleyin.

## Windows paketi

Python motoru PyInstaller ile derlendiği için Windows paketi **Windows üzerinde** üretilmelidir (macOS'tan çapraz derlenemez). İki yol:

1. **GitHub Actions (önerilen):** Projeyi bir GitHub deposuna koyun, *Actions → Masaüstü derlemesi → Run workflow* (platform: `windows`). Yaklaşık 15 dakikada `StatStudio_0.1.0_x64-setup.exe` (NSIS, Türkçe kurulum) ve `.msi` "Artifacts" altında indirilebilir. `v0.1.0` gibi bir etiket itilirse paketler GitHub Release'e de eklenir.
2. **Bir Windows bilgisayarında:** `powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1` (gerekenler betiğin başında).

Kurulum yönetici izni istemez (kullanıcı klasörüne kurulur); WebView2 yoksa kurucu kendisi indirir. Paket imzasız olduğu için ilk açılışta SmartScreen "Yine de çalıştır" sorabilir.

## Linux paketi

Linux paketi de **Linux üzerinde** derlenir (WebKitGTK ve PyInstaller nedeniyle). İki yol:

1. **GitHub Actions:** *Run workflow* → platform `linux` (Ubuntu 22.04 üzerinde derlenir; daha yeni dağıtımlarda da çalışır).
2. **Bir Linux bilgisayarında:** `bash scripts/build_linux.sh` (gerekli sistem paketleri betiğin başında yazılı).

Çıktılar:

| Dosya | Kime |
|---|---|
| `StatStudio_0.1.0_amd64.deb` | Ubuntu, Debian, Mint, Pop!_OS — `sudo apt install ./StatStudio_0.1.0_amd64.deb` |
| `StatStudio-0.1.0-1.x86_64.rpm` | Fedora, RHEL, openSUSE — `sudo dnf install ./StatStudio-0.1.0-1.x86_64.rpm` |
| `StatStudio_0.1.0_amd64.AppImage` | Kurulumsuz, her dağıtım — `chmod +x` ile çalıştırılabilir yapıp çift tıklayın |

Kullanıcı paketleri Linux'ta `~/.local/share/StatStudio/python-packages/` altına kurulur.

## iPad / tarayıcı sürümü (PWA)

App Store, geliştirici hesabı ya da 7 günde bir yeniden imzalama gerektirmeyen yol: StatStudio bir **web uygulaması** olarak
iPad'de ana ekrana eklenir ve tam ekran açılır. Python motoru [Pyodide](https://pyodide.org) ile **iPad'in kendi içinde**
çalışır; veriler hiçbir sunucuya gönderilmez. İlk açılışta istatistik paketleri indirilir (~40 MB), sonra internetsiz çalışır.

**Yayınlama (bir kez):**

1. Projeyi bir GitHub deposuna koyun. *Settings → Pages → Source*: **GitHub Actions**.
2. *Actions → iPad / tarayıcı sürümü → Run workflow*. Birkaç dakikada `https://<kullanıcı>.github.io/<depo>/` adresinde yayında olur
   (sonraki her `main` güncellemesinde kendiliğinden yenilenir).
   Alternatif: `python scripts/build_pwa.py` ile `dist-pwa/` klasörünü üretip Cloudflare Pages / Netlify gibi herhangi bir
   statik HTTPS barındırmaya yükleyin.

**iPad'e kurma:** Safari'de adresi açın → Paylaş düğmesi → **Ana Ekrana Ekle**. Uygulama simgesinden açın; ilk açılışta motor
hazırlanırken internete bağlı olun.

**Masaüstü sürümünden farkları:**

| | Masaüstü | iPad / tarayıcı |
|---|---|---|
| Analizler, grafikler, Python konsolu, form, raporlama | ✔ | ✔ (aynı motor kodu) |
| .sav okuma/yazma | pyreadstat | StatStudio'nun yerleşik saf Python okuyucu/yazıcısı (`savfile.py`) |
| .dta | pyreadstat | pandas; .por açılamaz |
| Paket sürümü değiştirme | Tüm paketler (pip) | Yalnızca saf Python paketleri (micropip); pandas/SciPy/statsmodels Pyodide sürümünde sabit |
| Kaydetme | Kaydet penceresi | Paylaşım sayfası → **Dosyalara Kaydet** |
| Hız | Yerel | Daha yavaş; çok büyük verilerde (yüz binlerce satır) Safari'nin bellek sınırına takılabilir |

Yerelde deneme: `python scripts/build_pwa.py && python -m http.server 8766 -d dist-pwa` → http://localhost:8766
