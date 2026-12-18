"""Makalede raporlama önerileri (APA 7). Her analizin çıktısının sonuna eklenir."""
from __future__ import annotations

GENERAL = [
    "APA 7: istatistik simgelerini italik yazın (t, F, p, M, SD, r); 1'den büyük olamayan değerlerde (p, r, α, β) baştaki sıfırı yazmayın: p = .034.",
    "p değerlerini tam verin (p = .021); yalnızca .001'den küçükse p < .001 yazın. Etki büyüklüğünü ve mümkünse %95 güven aralığını ekleyin.",
]

R = {
    "frequencies": {
        "say": ["Kategorik değişkenler için n ve yüzde verin: “Katılımcıların %52.5'i kadındır (n = 126).”",
                "Demografik değişkenleri tek bir “Katılımcı Özellikleri” tablosunda (Tablo 1) birleştirin.",
                "Yüzdeleri bir ondalıkla yazın; kayıp veri varsa tablo notunda belirtin."],
        "table": "Değişken | Kategori | n | %",
    },
    "descriptives": {
        "say": ["Ortalama ve standart sapmayı iki ondalıkla verin: (M = 68.30, SD = 13.64).",
                "Çarpıklık ve basıklık ±1.5 (Tabachnick ve Fidell, 2013) ya da ±2 (George ve Mallery, 2010) aralığındaysa normallik varsayımının karşılandığını kaynakla belirtin.",
                "Bu tabloyu çoğu zaman korelasyon tablosuyla birleştirebilirsiniz."],
        "table": "Değişken | N | M | SD | Min–Maks | Çarpıklık | Basıklık",
    },
    "explore": {
        "say": ["Grup başına n < 50 ise Shapiro-Wilk, daha büyükse Kolmogorov-Smirnov raporlayın: W(88) = 0.98, p = .210.",
                "Normallik sonucuna göre parametrik ya da parametrik olmayan test seçiminizi Yöntem bölümünde gerekçelendirin.",
                "Q-Q grafiklerini ek (Appendix) olarak verebilirsiniz; ana metinde genellikle gerekmez."],
        "table": "Değişken | Grup | n | Çarpıklık | Basıklık | Shapiro-Wilk W | p",
    },
    "crosstabs": {
        "say": ["χ²(sd, N = 240) = 4.21, p = .040, Cramér's V = .13 biçiminde yazın.",
                "Beklenen değeri 5'in altında olan hücreler %20'yi aşıyorsa Fisher'in kesin testini kullandığınızı belirtin.",
                "Tabloda hücre sayılarını ve satır ya da sütun yüzdelerini verin; χ² sonucunu tablo notuna yazın."],
        "table": "Satır kategorisi | Sütun kategorileri n (%) | χ² | p | V",
    },
    "ttest_one": {
        "say": ["t(sd) = değer, p = …, d = … biçiminde yazın; örneklem ortalamasını ve SD'yi de verin.",
                "Test değerinin neden seçildiğini (ör. ölçeğin orta noktası 3) açıklayın."],
        "table": "Değişken | M | SD | Test değeri | t | sd | p | d",
    },
    "ttest_ind": {
        "say": ["Her grubun n, M ve SD değerlerini verin; ardından: t(238) = 0.71, p = .479, d = 0.09, %95 GA [-2.22, 4.72].",
                "Levene testi anlamlıysa Welch düzeltmeli satırı kullanın ve ondalıklı serbestlik derecesini yazın: t(229.88) = …",
                "Cohen d yorumu: 0.20 küçük, 0.50 orta, 0.80 büyük (Cohen, 1988)."],
        "table": "Değişken | Grup 1 M (SD) | Grup 2 M (SD) | t | sd | p | Cohen d",
    },
    "ttest_paired": {
        "say": ["Ön ve son ölçüm ortalamalarını verin: t(233) = -10.52, p < .001, dz = 0.69.",
                "Ölçümler arasındaki korelasyonu da raporlamanız önerilir; etki büyüklüğünün dz olduğunu belirtin."],
        "table": "Ölçüm | M | SD | Fark M | t | sd | p | dz",
    },
    "anova": {
        "say": ["F(2, 237) = 8.33, p < .001, η² = .07 biçiminde yazın; grup ortalamalarını ve SD'leri tabloda verin.",
                "Post hoc testin adını yazın ve hangi grupların farklılaştığını ortalamalarla belirtin: “C grubu (M = 73.71) A grubundan (M = 65.43) daha yüksek puan almıştır (p < .001).”",
                "Varyanslar homojen değilse (Levene p < .05) Welch F(sd1, sd2) ve Games-Howell sonuçlarını raporlayın.",
                "η² yorumu: .01 küçük, .06 orta, .14 büyük."],
        "table": "Grup | n | M | SD  (altına F, p, η² tablo notu; post hoc farklar üst simgeyle)",
    },
    "mann_whitney": {
        "say": ["Ortancaları ve sıra ortalamalarını verin: U = 6750.5, z = -1.02, p = .308, r = .07.",
                "Parametrik olmayan test seçimini normallik testi sonucuyla gerekçelendirin. r = |z|/√N: .10 küçük, .30 orta, .50 büyük."],
        "table": "Grup | n | Ortanca | Sıra ort. | U | z | p | r",
    },
    "wilcoxon": {
        "say": ["Ortancaları verin: z = -9.21, p < .001, r = .60.",
                "z değerinin hangi sıralara (pozitif/negatif) dayandığını belirtmek gerekmez; farkın yönünü ortancalarla açıklayın."],
        "table": "Ölçüm | Ortanca | Negatif / Pozitif sıra n | z | p | r",
    },
    "kruskal": {
        "say": ["H(2) = 14.10, p < .001, η²H = .05 biçiminde yazın; grupların ortancalarını verin.",
                "Anlamlı sonuçta Dunn-Bonferroni ikili karşılaştırmalarını ve düzeltilmiş p değerlerini raporlayın."],
        "table": "Grup | n | Ortanca | Sıra ort. | H | sd | p",
    },
    "friedman": {
        "say": ["χ²F(2, N = 236) = 5.30, p = .071, Kendall W = .01 biçiminde yazın.",
                "Anlamlıysa ikili karşılaştırmalarda Bonferroni düzeltmeli Wilcoxon testlerini kullanın."],
        "table": "Ölçüm | Ortanca | Sıra ort. | χ² | sd | p | W",
    },
    "chisq_gof": {
        "say": ["χ²(sd, N = …) = …, p = … biçiminde yazın; gözlenen ve beklenen oranları verin.",
                "Beklenen oranların kaynağını (eşit dağılım, nüfus verisi vb.) belirtin."],
        "table": "Kategori | Gözlenen n | Beklenen n",
    },
    "correlations": {
        "say": ["r(sd) = .45, p < .001 biçiminde yazın (sd = N − 2).",
                "Birden çok değişken için alt üçgen korelasyon matrisi verin; aynı tabloya M ve SD sütunlarını, köşegene Cronbach α'yı ekleyebilirsiniz.",
                "r yorumu: .10 küçük, .30 orta, .50 büyük (Cohen, 1988). Spearman kullandıysanız rs simgesini yazın."],
        "table": "Değişken | M | SD | 1 | 2 | 3 …  (** p < .01, * p < .05 tablo notunda)",
    },
    "regression": {
        "say": ["Modelin genel sonucu: F(3, 230) = 95.12, p < .001, R² = .55, düzeltilmiş R² = .55.",
                "Her yordayıcı için B, SH, β, t, p ve B'nin %95 güven aralığını tabloda verin.",
                "Varsayım kontrollerini belirtin: VIF < 5 (en fazla 10), Durbin-Watson 1.5–2.5 arası, artıkların normalliği.",
                "Kategorik yordayıcılarda referans kategoriyi tablo notunda yazın."],
        "table": "Yordayıcı | B | SH | β | t | p | %95 GA [Alt, Üst]",
    },
    "logistic": {
        "say": ["Model: χ²(2) = 120.4, p < .001, Nagelkerke R² = .54; doğru sınıflandırma %82.5.",
                "Her yordayıcı için B, SH, Wald, p, OR = Exp(B) ve OR'nin %95 GA'sını verin; yorumu OR üzerinden yapın: “Ön testteki 1 puanlık artış geçme olasılığını 1.12 kat artırmaktadır.”",
                "Hosmer-Lemeshow p > .05 ise model uyumunun yeterli olduğunu belirtin."],
        "table": "Yordayıcı | B | SH | Wald | p | OR | %95 GA (OR)",
    },
    "reliability": {
        "say": ["Cronbach α'yı iki ondalıkla ve baştaki sıfır olmadan yazın: α = .87.",
                ".70 ve üzeri kabul edilebilir kabul edilir; her alt boyut için ayrı α verin.",
                "Maddelerin silinmesi α'yı belirgin biçimde artırıyorsa bunu tartışın. Birçok dergi McDonald ω'yı da istemektedir."],
        "table": "Ölçek / Alt boyut | Madde sayısı | α | Madde-toplam r aralığı",
    },
    "factor": {
        "say": ["KMO (≥ .60) ve Bartlett testini, kullandığınız çıkarma yöntemini ve döndürmeyi raporlayın.",
                "Faktör sayısına nasıl karar verdiğinizi belirtin (özdeğer > 1, yamaç grafiği, paralel analiz).",
                "Tabloda madde yüklerini (|yük| < .30 gizlenmiş), ortak varyansları ve her faktörün açıkladığı varyans yüzdesini verin.",
                "Not: Temel bileşenler veri indirgemedir; gizil yapı keşfi için asıl eksen ya da ML çıkarımı önerilir."],
        "table": "Madde | Faktör 1 | Faktör 2 | … | h²  (altında özdeğer ve açıklanan varyans %)",
    },
    "power": {
        "say": ["Yöntem bölümünde testi, etki büyüklüğünü, α'yı, gücü ve hesaplanan N'yi verin; aracın G*Power 3.1 yöntemiyle hesapladığını belirtin.",
                "Etki büyüklüğünün dayanağını mutlaka açıklayın: önceki bir çalışma, meta-analiz ya da Cohen'in (1988) ölçütleri.",
                "Örneklem kaybı beklentisi için (ör. %10–20) hedef örneklemi artırdığınızı yazın."],
        "table": "",
    },
}
for _c in ("chart_histogram", "chart_box", "chart_scatter", "chart_bar"):
    R[_c] = {"say": ["Şekle numara ve başlık verin (Şekil 1. …); eksen etiketlerini ve birimleri yazın.",
                     "Hata çubukları varsa neyi gösterdiğini (%95 GA, SH) şekil notunda belirtin.",
                     "Dergiye göndermeden önce grafiği yüksek çözünürlüklü kaydedin; renk yerine desen/gri ton tercih eden dergileri kontrol edin."],
             "table": ""}


def block(pid: str, example: str | None) -> dict | None:
    spec = R.get(pid)
    if not spec:
        return None
    items = list(spec["say"])
    if not pid.startswith("chart_"):
        items += GENERAL
    return {"type": "report", "title": "Makalede nasıl raporlanır?", "items": items,
            "table": spec.get("table") or "", "example": example or ""}
