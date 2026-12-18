/* Analiz iletişim kutusu tanımları, menüler ve test seçim rehberi. */
"use strict";

const NUM = "numeric";

/* slot: {key, label, multi, accept: "numeric"|"any"}
   option: {key, label, type: "check"|"select"|"text"|"number", def, choices:[[val,label]], wide} */
const DIALOGS = {
  frequencies: {
    title: "Frekanslar",
    help: "Her değişkenin değerlerinin kaç kez görüldüğünü ve yüzdelerini gösterir. Kategorik (nominal/sıralı) veriler için idealdir.",
    slots: [{ key: "vars", label: "Değişken(ler)", multi: true, accept: "any" }],
    options: [
      { key: "stats", label: "İstatistikler tablosu (ortalama, ortanca, mod…)", type: "check", def: true, wide: true },
      { key: "chart", label: "Grafik", type: "select", def: "none", choices: [["none", "Yok"], ["bar", "Çubuk grafik"], ["pie", "Pasta grafik"], ["histogram", "Histogram (normal eğrili)"]] },
    ],
  },
  descriptives: {
    title: "Betimleyiciler",
    help: "Sayısal değişkenler için N, en küçük, en büyük, ortalama, standart sapma, çarpıklık ve basıklık verir.",
    slots: [{ key: "vars", label: "Değişken(ler)", multi: true, accept: NUM }],
    options: [
      { key: "shape", label: "Çarpıklık ve basıklık", type: "check", def: true },
      { key: "save_z", label: "Standartlaştırılmış değerleri (Z) değişken olarak kaydet", type: "check", def: false },
    ],
  },
  explore: {
    title: "Keşfet",
    help: "Ayrıntılı betimsel istatistikler, normallik testleri (Kolmogorov-Smirnov, Shapiro-Wilk) ve kutu grafikleri. Parametrik test öncesi varsayım kontrolü için kullanın.",
    slots: [
      { key: "vars", label: "Bağımlı Liste", multi: true, accept: NUM },
      { key: "factor", label: "Faktör Listesi (isteğe bağlı)", multi: false, accept: "any" },
    ],
    options: [
      { key: "boxplot", label: "Kutu grafiği", type: "check", def: true },
      { key: "qq", label: "Normal Q-Q grafiği", type: "check", def: true },
      { key: "histogram", label: "Histogram", type: "check", def: false },
    ],
  },
  crosstabs: {
    title: "Çapraz Tablolar",
    help: "İki kategorik değişken arasındaki ilişkiyi inceler. Ki-kare bağımsızlık testi, Fisher kesin testi ve Cramer V hesaplanır.",
    slots: [
      { key: "row", label: "Satır(lar)", multi: false, accept: "any" },
      { key: "col", label: "Sütun(lar)", multi: false, accept: "any" },
    ],
    options: [
      { key: "chi2", label: "Ki-kare ve ilişki ölçüleri", type: "check", def: true },
      { key: "expected", label: "Beklenen sayılar", type: "check", def: false },
      { key: "row_pct", label: "Satır yüzdeleri", type: "check", def: true },
      { key: "col_pct", label: "Sütun yüzdeleri", type: "check", def: false },
      { key: "total_pct", label: "Toplam yüzdeleri", type: "check", def: false },
      { key: "resid", label: "Düzeltilmiş standart artıklar", type: "check", def: false },
      { key: "chart", label: "Kümelenmiş çubuk grafik", type: "check", def: false },
    ],
  },
  ttest_one: {
    title: "Tek Örneklem t Testi",
    help: "Bir değişkenin ortalamasının belirli bir test değerinden (ör. ölçek orta noktası 3) farklı olup olmadığını test eder.",
    slots: [{ key: "vars", label: "Test Değişken(ler)i", multi: true, accept: NUM }],
    options: [{ key: "test_value", label: "Test değeri", type: "number", def: 0 }],
  },
  ttest_ind: {
    title: "Bağımsız Örneklemler t Testi",
    help: "İki bağımsız grubun (ör. kadın/erkek) ortalamalarını karşılaştırır. Levene testi ile varyans eşitliği kontrol edilir; Cohen d etki büyüklüğü verilir.",
    slots: [
      { key: "vars", label: "Test Değişken(ler)i", multi: true, accept: NUM },
      { key: "group", label: "Gruplama Değişkeni", multi: false, accept: "any" },
    ],
    options: [
      { key: "group1", label: "Grup 1 değeri", type: "text", def: "", placeholder: "boşsa otomatik" },
      { key: "group2", label: "Grup 2 değeri", type: "text", def: "", placeholder: "boşsa otomatik" },
    ],
  },
  ttest_paired: {
    title: "Eşleştirilmiş Örneklemler t Testi",
    help: "Aynı kişilerden iki ölçümün (ör. ön test – son test) ortalamalarını karşılaştırır. 1. listedeki her değişken 2. listedeki aynı sıradaki değişkenle eşleşir.",
    slots: [
      { key: "vars1", label: "Değişken 1 (ör. ön test)", multi: true, accept: NUM },
      { key: "vars2", label: "Değişken 2 (ör. son test)", multi: true, accept: NUM },
    ],
    options: [],
  },
  anova: {
    title: "Tek Yönlü ANOVA",
    help: "Üç veya daha fazla bağımsız grubun ortalamalarını karşılaştırır. Fark varsa hangi gruplar arasında olduğunu post hoc testler gösterir.",
    slots: [
      { key: "vars", label: "Bağımlı Liste", multi: true, accept: NUM },
      { key: "factor", label: "Faktör", multi: false, accept: "any" },
    ],
    options: [
      { key: "descriptives", label: "Betimsel istatistikler", type: "check", def: true },
      { key: "homogeneity", label: "Varyans homojenliği (Levene)", type: "check", def: true },
      { key: "welch", label: "Welch ve Brown-Forsythe testleri", type: "check", def: true },
      { key: "means_plot", label: "Ortalamalar grafiği", type: "check", def: false },
      { key: "posthoc", label: "Post hoc", type: "select", def: "tukey", choices: [["none", "Yok"], ["tukey", "Tukey HSD"], ["bonferroni", "Bonferroni"], ["games_howell", "Games-Howell (varyanslar eşit değilse)"]] },
    ],
  },
  correlations: {
    title: "İki Değişkenli Korelasyonlar",
    help: "Sayısal değişkenler arasındaki doğrusal ilişkinin yönünü ve gücünü ölçer. Normal dağılmayan veya sıralı veriler için Spearman kullanın.",
    slots: [{ key: "vars", label: "Değişkenler (en az 2)", multi: true, accept: NUM }],
    options: [
      { key: "method", label: "Katsayı", type: "select", def: "pearson", choices: [["pearson", "Pearson"], ["spearman", "Spearman"], ["kendall", "Kendall tau-b"]] },
      { key: "flag", label: "Anlamlı korelasyonları işaretle (*)", type: "check", def: true },
      { key: "matrix_plot", label: "Saçılım matrisi grafiği", type: "check", def: false },
    ],
  },
  regression: {
    title: "Doğrusal Regresyon",
    help: "Bir sayısal bağımlı değişkeni bir veya daha fazla bağımsız değişkenle yordar. Metin/nominal yordayıcılar otomatik olarak kukla değişkene çevrilir.",
    slots: [
      { key: "dep", label: "Bağımlı", multi: false, accept: NUM },
      { key: "indeps", label: "Bağımsız(lar)", multi: true, accept: "any" },
    ],
    options: [
      { key: "collinearity", label: "Eşdoğrusallık tanılaması (VIF)", type: "check", def: true },
      { key: "durbin", label: "Durbin-Watson", type: "check", def: true },
      { key: "plots", label: "Artık grafikleri", type: "check", def: true },
      { key: "save_pred", label: "Tahmin ve artıkları kaydet", type: "check", def: false },
    ],
  },
  logistic: {
    title: "İkili Lojistik Regresyon",
    help: "İki kategorili bir sonucu (ör. geçti/kaldı) yordar. Odds oranları (Exp(B)), sınıflandırma tablosu ve Hosmer-Lemeshow uyum testi verir.",
    slots: [
      { key: "dep", label: "Bağımlı (2 kategorili)", multi: false, accept: "any" },
      { key: "indeps", label: "Ortak Değişkenler", multi: true, accept: "any" },
    ],
    options: [{ key: "cutoff", label: "Sınıflandırma kesme değeri", type: "number", def: 0.5 }],
  },
  mann_whitney: {
    title: "Mann-Whitney U Testi",
    help: "Bağımsız örneklemler t testinin parametrik olmayan karşılığı. Normal dağılım varsayımı sağlanmadığında iki bağımsız grubu karşılaştırır.",
    slots: [
      { key: "vars", label: "Test Değişken(ler)i", multi: true, accept: NUM },
      { key: "group", label: "Gruplama Değişkeni", multi: false, accept: "any" },
    ],
    options: [
      { key: "group1", label: "Grup 1 değeri", type: "text", def: "", placeholder: "boşsa otomatik" },
      { key: "group2", label: "Grup 2 değeri", type: "text", def: "", placeholder: "boşsa otomatik" },
    ],
  },
  wilcoxon: {
    title: "Wilcoxon İşaretli Sıralar Testi",
    help: "Eşleştirilmiş t testinin parametrik olmayan karşılığı. Aynı kişilerden alınan iki ölçümü karşılaştırır.",
    slots: [
      { key: "vars1", label: "Değişken 1", multi: true, accept: NUM },
      { key: "vars2", label: "Değişken 2", multi: true, accept: NUM },
    ],
    options: [],
  },
  kruskal: {
    title: "Kruskal-Wallis H Testi",
    help: "Tek yönlü ANOVA'nın parametrik olmayan karşılığı. Anlamlı sonuçta Dunn ikili karşılaştırmaları (Bonferroni) verilir.",
    slots: [
      { key: "vars", label: "Test Değişken(ler)i", multi: true, accept: NUM },
      { key: "group", label: "Gruplama Değişkeni", multi: false, accept: "any" },
    ],
    options: [{ key: "pairwise", label: "İkili karşılaştırmalar (Dunn)", type: "check", def: true }],
  },
  friedman: {
    title: "Friedman Testi",
    help: "Aynı kişilerden alınan üç veya daha fazla ölçümü karşılaştırır (tekrarlı ölçümler ANOVA'sının parametrik olmayan karşılığı).",
    slots: [{ key: "vars", label: "Test Değişkenleri (en az 3)", multi: true, accept: NUM }],
    options: [],
  },
  chisq_gof: {
    title: "Ki-Kare Uyum İyiliği Testi",
    help: "Bir kategorik değişkenin gözlenen dağılımının beklenen dağılıma (varsayılan: eşit) uyup uymadığını test eder.",
    slots: [{ key: "vars", label: "Test Değişken(ler)i", multi: true, accept: "any" }],
    options: [{ key: "expected", label: "Beklenen oranlar (boşluklu, ör. 50 30 20)", type: "text", def: "", wide: true, placeholder: "boş = tüm kategoriler eşit" }],
  },
  reliability: {
    title: "Güvenilirlik Analizi",
    help: "Ölçek maddelerinin iç tutarlılığını Cronbach alfa ile ölçer. Madde silinirse alfa ve madde-toplam korelasyonlarını verir.",
    slots: [{ key: "vars", label: "Maddeler", multi: true, accept: NUM }],
    options: [{ key: "item_stats", label: "Madde istatistikleri", type: "check", def: true }],
  },
  factor: {
    title: "Faktör Analizi (Temel Bileşenler)",
    help: "Değişkenleri ortak boyutlara indirger. KMO ve Bartlett testleri, açıklanan varyans, Varimax döndürmeli yük matrisi ve yamaç grafiği verir.",
    slots: [{ key: "vars", label: "Değişkenler", multi: true, accept: NUM }],
    options: [
      { key: "n_factors", label: "Faktör sayısı (0 = özdeğer > 1)", type: "number", def: 0 },
      { key: "rotation", label: "Döndürme", type: "select", def: "varimax", choices: [["varimax", "Varimax"], ["none", "Yok"]] },
      { key: "suppress", label: "Küçük yükleri gizle (<)", type: "number", def: 0.3 },
      { key: "sort", label: "Büyüklüğe göre sırala", type: "check", def: true },
      { key: "scree", label: "Yamaç birikinti grafiği", type: "check", def: true },
    ],
  },
  chart_histogram: {
    title: "Histogram",
    help: "Sayısal bir değişkenin dağılımını gösterir.",
    slots: [{ key: "var", label: "Değişken", multi: false, accept: NUM }],
    options: [{ key: "normal", label: "Normal eğriyi göster", type: "check", def: true }],
  },
  chart_box: {
    title: "Kutu Grafiği",
    help: "Ortanca, çeyrekler ve aykırı değerleri gösterir. Gruplama değişkeni seçerseniz ilk değişken gruplara göre çizilir.",
    slots: [
      { key: "vars", label: "Değişken(ler)", multi: true, accept: NUM },
      { key: "group", label: "Kategori ekseni (isteğe bağlı)", multi: false, accept: "any" },
    ],
    options: [],
  },
  chart_scatter: {
    title: "Saçılım Grafiği",
    help: "İki sayısal değişken arasındaki ilişkiyi gösterir.",
    slots: [
      { key: "y", label: "Y ekseni", multi: false, accept: NUM },
      { key: "x", label: "X ekseni", multi: false, accept: NUM },
      { key: "group", label: "İşaretleri ayır (isteğe bağlı)", multi: false, accept: "any" },
    ],
    options: [{ key: "fit", label: "Doğrusal uyum çizgisi", type: "check", def: true }],
  },
  chart_bar: {
    title: "Çubuk Grafik",
    help: "Kategorilerin sayısını veya her kategoride bir değişkenin ortalamasını gösterir.",
    slots: [
      { key: "category", label: "Kategori ekseni", multi: false, accept: "any" },
      { key: "value", label: "Ortalaması alınacak değişken (isteğe bağlı)", multi: false, accept: NUM },
    ],
    options: [{ key: "errorbars", label: "%95 GA hata çubukları", type: "check", def: true }],
  },
};

const MENUS = [
  ["Dosya", [
    ["Yeni (boş veri)", "blank"],
    ["Aç…", "open", "Ctrl+O"],
    ["Örnek veriyi yükle", "sample"],
    "-",
    ["Kaydet (.sav)", "save-sav", "Ctrl+S"],
    ["Dışa aktar", [["CSV (.csv)", "save-csv"], ["Excel (.xlsx)", "save-xlsx"]]],
    "-",
    ["Çıktıyı HTML olarak kaydet", "export-html"],
    ["Çıktıyı yazdır / PDF", "print"],
  ]],
  ["Düzenle", [
    ["Vaka ekle", "add-case"],
    ["Seçili hücreye vaka ekle", "insert-case"],
    ["Seçili vakayı sil", "del-case"],
    "-",
    ["Değişken ekle", "add-var"],
    ["Seçili değişkeni sil", "del-var"],
  ]],
  ["Görünüm", [
    ["Değer etiketleri", "toggle-labels"],
    ["Kenar çubuğu", "toggle-sidebar", "Ctrl+\\"],
    ["Tema", [["☀︎ Açık", "theme-light"], ["☾ Koyu", "theme-dark"], ["Sistemle aynı", "theme-system"]]],
    "-",
    ["Veri görünümü", "tab:data"],
    ["Değişken görünümü", "tab:vars"],
    ["Çıktı", "tab:output"],
  ]],
  ["Veri", [
    ["Vakaları sırala…", "sort"],
    ["Vaka seç (filtre)…", "filter"],
    ["Filtreyi kaldır", "clear-filter"],
    "-",
    ["Değişken özellikleri", "tab:vars"],
  ]],
  ["Dönüştür", [
    ["Değişken hesapla…", "compute"],
    ["Farklı değişkene yeniden kodla…", "recode-new"],
    ["Aynı değişkene yeniden kodla…", "recode-same"],
    "-",
    ["Z puanları oluştur…", "dlg:descriptives:z"],
  ]],
  ["Analiz", [
    ["Betimsel İstatistikler", [["Frekanslar…", "dlg:frequencies"], ["Betimleyiciler…", "dlg:descriptives"], ["Keşfet (normallik)…", "dlg:explore"], ["Çapraz Tablolar (Ki-kare)…", "dlg:crosstabs"]]],
    ["Ortalamaları Karşılaştır", [["Tek Örneklem t Testi…", "dlg:ttest_one"], ["Bağımsız Örneklemler t Testi…", "dlg:ttest_ind"], ["Eşleştirilmiş Örneklemler t Testi…", "dlg:ttest_paired"], ["Tek Yönlü ANOVA…", "dlg:anova"]]],
    ["Korelasyon", [["İki Değişkenli…", "dlg:correlations"]]],
    ["Regresyon", [["Doğrusal…", "dlg:regression"], ["İkili Lojistik…", "dlg:logistic"]]],
    ["Parametrik Olmayan Testler", [["Ki-Kare Uyum İyiliği…", "dlg:chisq_gof"], ["Mann-Whitney U (2 bağımsız)…", "dlg:mann_whitney"], ["Wilcoxon (2 ilişkili)…", "dlg:wilcoxon"], ["Kruskal-Wallis H (k bağımsız)…", "dlg:kruskal"], ["Friedman (k ilişkili)…", "dlg:friedman"]]],
    ["Ölçek", [["Güvenilirlik Analizi (Cronbach α)…", "dlg:reliability"]]],
    ["Boyut İndirgeme", [["Faktör Analizi…", "dlg:factor"]]],
    "-",
    ["Güç Analizi (G*Power)…", "power"],
  ]],
  ["Grafikler", [
    ["Histogram…", "dlg:chart_histogram"],
    ["Kutu Grafiği…", "dlg:chart_box"],
    ["Saçılım Grafiği…", "dlg:chart_scatter"],
    ["Çubuk Grafik…", "dlg:chart_bar"],
  ]],
  ["Yardım", [
    ["Test seçim rehberi", "wizard"],
    ["Güç analizi / örneklem büyüklüğü", "power"],
    ["İfade yazımı (Hesapla / Filtre)", "help-expr"],
    ["Hakkında", "about"],
  ]],
];

/* Test seçim rehberi: karar ağacı */
const WIZARD = {
  q: "Ne yapmak istiyorsunuz?",
  a: [
    { t: "Veriyi özetlemek / tanımak", s: "Ortalama, yüzde, dağılım", go: { q: "Değişkenleriniz ne tür?", a: [
      { t: "Kategorik (cinsiyet, grup…)", r: ["frequencies", "Frekans ve yüzde tabloları kullanın."] },
      { t: "Sayısal (puan, yaş…)", r: ["descriptives", "Betimleyiciler; normallik için Keşfet'i de çalıştırın."] },
      { t: "Normal dağılıma uygun mu?", r: ["explore", "Keşfet: Shapiro-Wilk ve Kolmogorov-Smirnov testleri, Q-Q grafiği."] },
    ] } },
    { t: "Grupları karşılaştırmak", s: "Ortalamalar / sıralar arasında fark var mı?", go: { q: "Kaç grup ya da ölçüm var?", a: [
      { t: "Bir grup, bilinen bir değerle", r: ["ttest_one", "Tek örneklem t testi."] },
      { t: "İki grup", go: { q: "Gruplar bağımsız mı (farklı kişiler) yoksa ilişkili mi (aynı kişiler)?", a: [
        { t: "Bağımsız (ör. kadın/erkek)", go: { q: "Bağımlı değişken normal dağılıyor mu (veya her grupta n ≥ 30)?", a: [
          { t: "Evet", r: ["ttest_ind", "Bağımsız örneklemler t testi."] },
          { t: "Hayır / sıralı veri", r: ["mann_whitney", "Mann-Whitney U testi."] },
        ] } },
        { t: "İlişkili (ör. ön test / son test)", go: { q: "Farklar normal dağılıyor mu?", a: [
          { t: "Evet", r: ["ttest_paired", "Eşleştirilmiş örneklemler t testi."] },
          { t: "Hayır / sıralı veri", r: ["wilcoxon", "Wilcoxon işaretli sıralar testi."] },
        ] } },
      ] } },
      { t: "Üç veya daha fazla grup", go: { q: "Gruplar bağımsız mı ilişkili mi?", a: [
        { t: "Bağımsız", go: { q: "Normal dağılım varsayımı sağlanıyor mu?", a: [
          { t: "Evet", r: ["anova", "Tek yönlü ANOVA (+ Tukey; varyanslar eşit değilse Welch + Games-Howell)."] },
          { t: "Hayır / sıralı veri", r: ["kruskal", "Kruskal-Wallis H testi."] },
        ] } },
        { t: "İlişkili (tekrarlı ölçüm)", r: ["friedman", "Friedman testi."] },
      ] } },
    ] } },
    { t: "İki değişken arasındaki ilişkiyi incelemek", s: "Korelasyon, ki-kare", go: { q: "Değişkenler ne tür?", a: [
      { t: "İkisi de kategorik", r: ["crosstabs", "Çapraz tablo ve ki-kare bağımsızlık testi."] },
      { t: "İkisi de sayısal, normal dağılıyor", r: ["correlations", "Pearson korelasyonu."] },
      { t: "Sıralı veya normal dağılmıyor", r: ["correlations", "Spearman korelasyonu (iletişim kutusunda seçin)."] },
    ] } },
    { t: "Bir sonucu yordamak / tahmin etmek", s: "Regresyon", go: { q: "Sonuç (bağımlı) değişken ne tür?", a: [
      { t: "Sayısal (puan, gelir…)", r: ["regression", "Doğrusal regresyon."] },
      { t: "İki kategorili (evet/hayır)", r: ["logistic", "İkili lojistik regresyon."] },
    ] } },
    { t: "Bir ölçeği değerlendirmek", s: "Güvenirlik, yapı geçerliği", go: { q: "Neyi incelemek istiyorsunuz?", a: [
      { t: "İç tutarlılık (güvenirlik)", r: ["reliability", "Cronbach alfa güvenilirlik analizi."] },
      { t: "Alt boyutlar (yapı)", r: ["factor", "Açımlayıcı faktör analizi (temel bileşenler, Varimax)."] },
    ] } },
  ],
};

/* Office tarzı şerit: sekme → grup → düğme. big: büyük düğme; diğerleri üçerli sütunlarda küçük düğme. */
const RIBBON = [
  { tab: "Giriş", groups: [
    { name: "Dosya", items: [
      { l: "Aç", i: "📂", c: "open", big: true, t: "Veri dosyası aç (Ctrl+O)" },
      { l: "Son dosyalar", i: "🕘", c: "menu:recent", big: true, t: "Son açılan dosyalar · açılışta otomatik açma" },
      { l: "Kaydet", i: "💾", c: "save-sav", big: true, t: "SPSS .sav olarak kaydet (Ctrl+S)" },
      { l: "Örnek veri", i: "🎓", c: "sample" }, { l: "Boş tablo", i: "✏️", c: "blank" }, { l: "Dışa aktar", i: "⇪", c: "menu:export" },
    ] },
    { name: "Düzenle", items: [
      { l: "Vaka ekle", i: "＋", c: "add-case" }, { l: "Araya vaka", i: "↧", c: "insert-case" }, { l: "Vaka sil", i: "－", c: "del-case" },
      { l: "Değişken ekle", i: "⊞", c: "add-var" }, { l: "Değişken sil", i: "⊟", c: "del-var" },
      { l: "Form", i: "🧾", c: "tab:form", big: true, t: "Veriyi vaka vaka form ile girin" },
      { l: "Etiketler", i: "🏷", c: "toggle-labels", big: true, t: "Kodlar yerine değer etiketlerini göster" },
    ] },
    { name: "Hızlı analiz", items: [
      { l: "Frekans", i: "📊", c: "dlg:frequencies", big: true }, { l: "Betimsel", i: "📋", c: "dlg:descriptives", big: true },
      { l: "t Testi", i: "⚖️", c: "dlg:ttest_ind", big: true }, { l: "ANOVA", i: "📶", c: "dlg:anova", big: true },
      { l: "Korelasyon", i: "🔗", c: "dlg:correlations", big: true }, { l: "Regresyon", i: "📈", c: "dlg:regression", big: true },
      { l: "Ki-kare", i: "✳️", c: "dlg:crosstabs", big: true },
    ] },
    { name: "Yardım", items: [
      { l: "Test seçim rehberi", i: "🧭", c: "wizard", big: true, t: "Hangi testi kullanmalıyım?" },
    ] },
  ] },
  { tab: "Veri", groups: [
    { name: "Vakalar", items: [
      { l: "Sırala", i: "↕", c: "sort", big: true, t: "Vakaları sırala" },
      { l: "Vaka seç", i: "⏚", c: "filter", big: true, t: "Filtre: koşulu sağlayan vakalarla analiz" },
      { l: "Form ile giriş", i: "🧾", c: "tab:form", big: true, t: "Veriyi vaka vaka form ile girin" },
      { l: "Filtreyi kaldır", i: "✕", c: "clear-filter" },
    ] },
    { name: "Değişkenler", items: [
      { l: "Değişken özellikleri", i: "🧬", c: "tab:vars", big: true },
      { l: "Değişken ekle", i: "⊞", c: "add-var" }, { l: "Değişken sil", i: "⊟", c: "del-var" },
    ] },
    { name: "Sıra", items: [
      { l: "Sola taşı", i: "◀", c: "var-up", t: "Seçili değişkeni bir sola (yukarı) taşı" },
      { l: "Sağa taşı", i: "▶", c: "var-down", t: "Seçili değişkeni bir sağa (aşağı) taşı" },
      { l: "Ada göre", i: "A→Z", c: "var-sort-az", t: "Değişkenleri ada göre sırala" },
    ] },
    { name: "Sütunlar", items: [
      { l: "Sığdır", i: "↔", c: "fit-cols", big: true, t: "Tüm sütunları içeriğe göre genişlet" },
      { l: "Varsayılan", i: "▥", c: "reset-cols", big: true, t: "Sütun genişliklerini sıfırla" },
    ] },
    { name: "Kod", items: [{ l: "Python ile işle", i: "🐍", c: "tab:python", big: true, t: "Veriyi Python (pandas) ile dönüştürün" },
      { l: "Paketler", i: "📦", c: "tab:packages", big: true, t: "Python paketlerini kur / sürüm değiştir" }] },
  ] },
  { tab: "Dönüştür", groups: [
    { name: "Hesapla", items: [
      { l: "Değişken hesapla", i: "ƒ", c: "compute", big: true, t: "MEAN, SUM, LN… ile yeni değişken" },
      { l: "Z puanları", i: "Z", c: "dlg:descriptives:z", big: true },
    ] },
    { name: "Yeniden kodla", items: [
      { l: "Farklı değişkene", i: "⇄", c: "recode-new", big: true }, { l: "Aynı değişkene", i: "↻", c: "recode-same", big: true },
    ] },
    { name: "Yardım", items: [{ l: "İfade yazımı", i: "❓", c: "help-expr", big: true }] },
  ] },
  { tab: "Analiz", groups: [
    { name: "Betimsel", items: [
      { l: "Frekanslar", i: "📊", c: "dlg:frequencies" }, { l: "Betimleyiciler", i: "📋", c: "dlg:descriptives" }, { l: "Keşfet", i: "🔍", c: "dlg:explore" },
      { l: "Çapraz tablo", i: "✳️", c: "dlg:crosstabs", big: true, t: "Ki-kare, Fisher, Cramér V" },
    ] },
    { name: "Ortalamaları karşılaştır", items: [
      { l: "Bağımsız t", i: "⚖️", c: "dlg:ttest_ind", big: true }, { l: "ANOVA", i: "📶", c: "dlg:anova", big: true },
      { l: "Tek örneklem t", i: "①", c: "dlg:ttest_one" }, { l: "Eşleştirilmiş t", i: "⇆", c: "dlg:ttest_paired" },
    ] },
    { name: "İlişki ve model", items: [
      { l: "Korelasyon", i: "🔗", c: "dlg:correlations", big: true }, { l: "Doğrusal regresyon", i: "📈", c: "dlg:regression", big: true },
      { l: "Lojistik regresyon", i: "∫", c: "dlg:logistic", big: true },
    ] },
    { name: "Parametrik olmayan", items: [
      { l: "Mann-Whitney U", i: "≶", c: "dlg:mann_whitney" }, { l: "Wilcoxon", i: "±", c: "dlg:wilcoxon" }, { l: "Kruskal-Wallis", i: "H", c: "dlg:kruskal" },
      { l: "Friedman", i: "χ", c: "dlg:friedman" }, { l: "Ki-kare uyum", i: "χ²", c: "dlg:chisq_gof" },
    ] },
    { name: "Ölçek", items: [
      { l: "Güvenirlik", i: "α", c: "dlg:reliability", big: true, t: "Cronbach α" }, { l: "Faktör analizi", i: "⊿", c: "dlg:factor", big: true },
    ] },
    { name: "Güç", items: [{ l: "Güç analizi", i: "⚡", c: "power", big: true, t: "G*Power: gereken örneklem büyüklüğü" }] },
  ] },
  { tab: "Grafikler", groups: [
    { name: "Grafik oluştur", items: [
      { l: "Histogram", i: "▥", c: "dlg:chart_histogram", big: true }, { l: "Kutu grafiği", i: "⊡", c: "dlg:chart_box", big: true },
      { l: "Saçılım", i: "⁘", c: "dlg:chart_scatter", big: true }, { l: "Çubuk grafik", i: "📊", c: "dlg:chart_bar", big: true },
    ] },
    { name: "Kod ile", items: [{ l: "matplotlib", i: "🐍", c: "tab:python", big: true, t: "Python konsolunda özel grafik çizin" }] },
  ] },
  { tab: "Makale", groups: [
    { name: "Yöntem bölümü", items: [
      { l: "Yöntem metni", i: "📑", c: "methods", big: true, t: "Bu oturumdaki analizler için Yöntem/Veri Analizi paragrafı, paket sürümleri ve kaynakça" },
      { l: "Yazılım sürümleri", i: "🏷", c: "versions", big: true },
    ] },
    { name: "Planlama", items: [{ l: "Güç analizi", i: "⚡", c: "power", big: true }] },
    { name: "Çıktı", items: [
      { l: "HTML olarak kaydet", i: "⬇", c: "export-html", big: true, t: "Word ile açılabilir" }, { l: "Yazdır / PDF", i: "🖨", c: "print", big: true },
      { l: "Çıktıya git", i: "📄", c: "tab:output" }, { l: "Çıktıyı temizle", i: "🗑", c: "clear-output" },
    ] },
  ] },
  { tab: "Görünüm", groups: [
    { name: "Sayfalar", items: [
      { l: "Veri", i: "▦", c: "tab:data", big: true }, { l: "Değişkenler", i: "≡", c: "tab:vars", big: true }, { l: "Form", i: "🧾", c: "tab:form", big: true },
      { l: "Çıktı", i: "📄", c: "tab:output", big: true }, { l: "Python", i: "🐍", c: "tab:python", big: true }, { l: "Paketler", i: "📦", c: "tab:packages", big: true, t: "Python paket yöneticisi" },
    ] },
    { name: "Tema", items: [{ l: "Açık", i: "☀︎", c: "theme-light" }, { l: "Koyu", i: "☾", c: "theme-dark" }, { l: "Sistem", i: "◐", c: "theme-system" }] },
    { name: "Pencere", items: [
      { l: "Kenar çubuğu", i: "◧", c: "toggle-sidebar", big: true, t: "Ctrl+\\" }, { l: "Şeridi daralt", i: "⌃", c: "toggle-ribbon", big: true, t: "Ctrl+F1" },
    ] },
  ] },
];
const EXPORT_MENU = [["CSV (.csv)", "save-csv"], ["Excel (.xlsx)", "save-xlsx"], ["SPSS (.sav)", "save-sav"]];

/* Python konsolu: hazır örnekler */
const PY_SNIPPETS = [
  ["Veriye ilk bakış", `# df: açık veri seti (pandas DataFrame)\ndf.head()\n`],
  ["Betimsel istatistikler", `df.describe().T.round(2)\n`],
  ["Grup ortalamaları", `df.groupby("grup")[["sinav1", "sinav2"]].agg(["mean", "std", "count"]).round(2)\n`],
  ["Değer etiketlerini uygula", `# meta: değişken etiketleri ve değer etiketleri\netiket = meta["cinsiyet"]["value_labels"]\ndf["cinsiyet"].map(etiket).value_counts()\n`],
  ["t testi (scipy)", `kad = df.loc[df.cinsiyet == 1, "sinav1"].dropna()\nerk = df.loc[df.cinsiyet == 2, "sinav1"].dropna()\nstats.ttest_ind(kad, erk, equal_var=False)  # Welch\n`],
  ["Regresyon (formül ile)", `model = smf.ols("sinav2 ~ sinav1 + calisma_saati + C(grup)", data=df).fit()\nmodel.summary()\n`],
  ["İki yönlü ANOVA", `model = smf.ols("sinav2 ~ C(grup) * C(cinsiyet)", data=df).fit()\nsm.stats.anova_lm(model, typ=2).round(3)\n`],
  ["Karma model (tekrarlı ölçüm)", `uzun = df.melt(id_vars=["ogrenci_id", "grup"], value_vars=["sinav1", "sinav2"],\n              var_name="zaman", value_name="puan")\nmodel = smf.mixedlm("puan ~ zaman * C(grup)", uzun, groups=uzun["ogrenci_id"]).fit()\nmodel.summary()\n`],
  ["Korelasyon ısı haritası", `kor = df[["sinav1", "sinav2", "calisma_saati", "yas"]].corr()\nfig, ax = plt.subplots(figsize=(5, 4))\nim = ax.imshow(kor, cmap="RdBu_r", vmin=-1, vmax=1)\nax.set_xticks(range(len(kor)), kor.columns, rotation=45, ha="right")\nax.set_yticks(range(len(kor)), kor.columns)\nfor i in range(len(kor)):\n    for j in range(len(kor)):\n        ax.text(j, i, f"{kor.iat[i, j]:.2f}", ha="center", va="center", fontsize=9)\nfig.colorbar(im)\nplt.tight_layout()\n`],
  ["Yeni değişken oluştur ve veriye aktar", `df["fark"] = df["sinav2"] - df["sinav1"]\ndf["fark"].describe()\n# Sağ üstteki "df → Veri seti" düğmesiyle uygulamaya aktarın\n`],
];
