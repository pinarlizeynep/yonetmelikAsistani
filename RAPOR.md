# İÜC Yönetmelik Asistanı – Proje Raporu

**Ders:** Prompt Engineering
**Öğrenci:** Zeynep Pınarlı
**Tarih:** Aralık 2026

> Bu bir taslaktır. `[...]` ile işaretli yerler test sonuçları alındıktan sonra doldurulacaktır.

## 1. Problem ve motivasyon

Üniversite öğrencileri devamsızlık sınırı, bütünleme hakkı, not ortalaması, kayıt dondurma ve azami süre gibi kuralları çoğu zaman yönetmeliği okumadan, arkadaşlarından ya da sosyal medyadan öğreniyor. Bu da yanlış bilgiye ve kaçırılan haklara yol açıyor. Yönetmelik uzun ve hukuki bir dille yazıldığı için aranan kuralı bulmak zor.

Genel amaçlı sohbet modelleri bu soruları yanıtlayabiliyor gibi görünse de:

- İÜC'ye özel kuralı bilmiyor, başka üniversitelerin ya da genel YÖK uygulamalarının oranlarını veriyor.
- Kaynak göstermiyor, bu yüzden cevabın doğruluğu kontrol edilemiyor.
- Bilmediği bir soruda da kendinden emin bir cevap uyduruyor.

**Amaç:** İÜC Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği'ne dayanan, her cevapta madde numarası ve alıntı veren, yönetmelikte olmayan sorularda "bulamadım" diyen bir asistan geliştirmek.

## 2. Veri

- **Kaynak:** İstanbul Üniversitesi-Cerrahpaşa Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği (Resmî Gazete 20.08.2018, sayı 30515), üniversitenin sitesindeki Rev.00 PDF'i.
- Metin 43 madde ve 1 geçici maddeye bölündü. Her parça madde numarası, başlık ve bölüm bilgisi taşır.
- Madde, yönetmelikte anlam bakımından kendi içinde bütün olduğu için doğal parça birimi olarak seçildi.

## 3. Model ve araçlar

| Bileşen | Seçim | Gerekçe |
|---|---|---|
| Dil modeli | Google Gemini (`gemini-3.5-flash-lite`) | Ücretsiz katman, Türkçe başarısı, JSON şeması desteği |
| Getirme | BM25 (`rank_bm25`) | Yönetmelik küçük (44 parça); anahtar kelime tabanlı arama yeterli, açıklanabilir ve ücretsiz |
| Arayüz | Streamlit | Hızlı geliştirme, sohbet bileşenleri |
| Dil | Python | |

Türkçe için ek işlemler yapıldı: "I/ı" ve "İ/i" dönüşümü doğru küçük harfe çevrilir ve kelimelerin ilk 5 harfi kök olarak kullanılır. Böylece "devamsızlık", "devam" ve "devamı" aynı köke düşer.

## 4. Prompt tasarımı ve teknikler

Üç sürüm geliştirildi. Her sürüm bir öncekine teknik ekleyerek ilerler, böylece her tekniğin etkisi ölçülebilir.

### v1 – Zero-shot (temel sürüm)

Modele yalnızca soru verilir, yönetmelik verilmez. Amaç modelin kendi bilgisiyle ne kadar doğru cevap verdiğini görmek ve diğer sürümler için bir başlangıç noktası oluşturmaktır.

### v2 – RAG + rol verme

- Model "İÜC Öğrenci İşleri'nde çalışan deneyimli danışman" rolüne yerleştirilir.
- BM25 ile en ilgili 4 madde bağlam olarak verilir.
- Kurallar: yalnızca verilen maddelere dayan, madde numarası ver, cevap yoksa söyle.
- JSON çıktısı yalnızca prompt metniyle istenir.

### v3 – Prompt zinciri

v3 dört adımdan oluşur:

1. **Sınıflandırıcı** (`v3_siniflandirici.md`): Sorunun yönetmelik kapsamında olup olmadığına karar verir. Kapsam dışıysa (yemekhane, yurt, burs) zincir burada durur ve model çağrısı boşa harcanmaz. Kapsam içindeyse öğrencinin günlük dilini yönetmelik terimlerine çeviren bir arama sorgusu yazar: "büt" → "bütünleme sınavı", "final" → "yarıyıl sonu sınavı", "dondurmak" → "kayıt dondurma".
2. **Getirme:** Özgün soru ve yeniden yazılmış sorgu birlikte BM25'e verilir.
3. **Cevap** (`v3_cevap.md`): Rol, 8 kural ve 3 few-shot örnek. Örneklerden biri bilerek cevapsız seçildi, böylece model reddetmeyi örnekten de öğrenir. Çıktı, API'nin JSON şeması desteğiyle zorlanır (yapılandırılmış çıktı).
4. **Doğrulayıcı** (`v3_dogrulayici.md`): Ayrı bir "denetçi" promptu, taslak cevaptaki her sayının ve kuralın maddelerde yazıp yazmadığını kontrol eder. Destek yoksa cevabı düzeltir ya da reddeder.

Kodda ayrıca bir koruma vardır: model, getirilmeyen bir madde numarasına atıf yaparsa bu atıf silinir.

### Kullanılan teknikler özeti

| Teknik | v1 | v2 | v3 |
|---|---|---|---|
| Zero-shot | ✓ | | |
| Rol verme | | ✓ | ✓ |
| RAG | | ✓ | ✓ |
| Few-shot | | | ✓ |
| Yapılandırılmış çıktı (JSON şeması) | | | ✓ |
| Prompt zincirleme | | | ✓ |
| Sorgu yeniden yazma | | | ✓ |
| Öz-doğrulama | | | ✓ |

## 5. Test tasarımı

`eval/questions.csv` dosyasında 50 soru var:

- **40 cevaplı soru:** Devam, sınavlar, not sistemi, bütünleme, AGNO, itiraz, azami süre, kayıt dondurma, mezuniyet, onur belgesi, muafiyet ve değişim programları gibi konulardan. Sorular öğrencinin soracağı gibi günlük dille yazıldı. Her soru için beklenen madde, beklenen cevap ve cevapta geçmesi gereken anahtar ifadeler belirlendi.
- **10 cevapsız soru:** Yemekhane, yurt, KYK bursu, servis, kütüphane, kulüp, Erasmus dil puanı, mezuniyet töreni, staj ve otopark. Bunlar yönetmelikte yer almaz; doğru davranış "bulamadım" demektir.

**Ölçütler:**

| Ölçüt | Nasıl hesaplanır |
|---|---|
| Cevap doğruluğu | Beklenen anahtar ifadelerin (ör. "%70", "1,80") cevapta geçmesi |
| Madde doğruluğu | Atıf yapılan maddelerden en az birinin beklenen madde olması |
| Getirme başarısı | Beklenen maddenin getirilen 4 madde arasında olması |
| Doğru red oranı | Cevapsız sorularda "bulamadım" denmesi |
| JSON geçerliliği | Çıktının doğrudan geçerli JSON olması |
| Hakem doğruluğu (isteğe bağlı) | Ayrı bir LLM çağrısının cevabı beklenen cevapla karşılaştırması |

## 6. Sonuçlar

### 6.1 Getirme (model çağrısı olmadan)

Öğrenci sorusu hiç değiştirilmeden BM25'e verildiğinde, beklenen maddenin ilk k sonuç içinde bulunma oranı:

| k | Başarı |
|---|---|
| 1 | 31/40 = 0,78 |
| 3 | 37/40 = 0,93 |
| 4 | 37/40 = 0,93 |
| 5 | 37/40 = 0,93 |

Ham soruyla getirilemeyen 3 soru, günlük dil ile yönetmelik dili arasındaki farktan kaynaklanıyor:

- "Laboratuvar ve uygulamalara devam şartı nedir?" (beklenen Madde 19)
- "Finalden en az kaç almam lazım?" (beklenen Madde 21)
- "Vizeye girmezsem finale girebilir miyim?" (beklenen Madde 25)

v3'teki sorgu yeniden yazma adımı tam olarak bu sorunu çözmek için eklendi.

### 6.2 Sürüm karşılaştırması

`python -m eval.run_eval --surumler v1 v2 v3` çıktısı (`results/..._ozet.md`):

| Sürüm | Cevap doğruluğu | Madde doğruluğu | Getirme | Doğru red | JSON | Ort. süre (sn) | Ort. çağrı |
|---|---|---|---|---|---|---|---|
| v1 | [...] | [...] | – | [...] | [...] | [...] | 1 |
| v2 | [...] | [...] | [...] | [...] | [...] | [...] | 1 |
| v3 | [...] | [...] | [...] | [...] | [...] | [...] | ≤3 |

![Sürüm karşılaştırması](results/[tarih]_grafik.png)

**Yorum:** [...]

Beklentiler:

- v1'in madde numaralarını ve İÜC'ye özel oranları büyük ölçüde yanlış vermesi.
- v2'nin doğruluğu artırması, ama yönetmelikte olmayan sorularda bazen bağlamdaki ilgisiz maddeden cevap uydurması.
- v3'ün sınıflandırıcı sayesinde red oranını, sorgu yeniden yazma sayesinde getirme başarısını, şema sayesinde JSON geçerliliğini artırması. Bunun bedeli soru başına daha fazla çağrı ve daha uzun süredir.

### 6.3 Örnek hatalar

[v3'ün yanlış yaptığı 2-3 soruyu `results/..._ayrinti.csv` dosyasından seçip buraya yazın: soru, beklenen, modelin cevabı, hatanın nedeni.]

## 7. Prompt optimizasyonu (v3 → v4)

[v3'ün hatalarına bakarak yapılan değişiklikler. Örnek bir kayıt biçimi:]

| # | Gözlenen hata | Neden | Prompttaki değişiklik | Etkisi |
|---|---|---|---|---|
| 1 | [...] | [...] | [...] | [...] |
| 2 | [...] | [...] | [...] | [...] |

`python -m eval.run_eval --surumler v3 v4` sonucu:

| Sürüm | Cevap doğruluğu | Madde doğruluğu | Doğru red | JSON |
|---|---|---|---|---|
| v3 | [...] | [...] | [...] | [...] |
| v4 | [...] | [...] | [...] | [...] |

## 8. Uygulama

Streamlit arayüzü:

- Sohbet kutusu ve örnek soru düğmeleri.
- Her cevapta dayanak madde numarası ve maddeden alıntı.
- Açılır kutularda getirilen maddelerin tam metni, zincirin ara adımları ve ham JSON çıktısı.
- Kenar çubuğunda sürüm seçimi (v1, v2, v3 ve varsa v4) ve getirilecek madde sayısı.
- "Test sonuçları" sekmesinde son değerlendirmenin tablosu ve grafiği.

[Ekran görüntüleri]

## 9. Sınırlılıklar ve gelecek çalışmalar

- Yönetmelik metni PDF'in Rev.00 sürümünden elle aktarıldı. Sonradan yapılan değişiklikler eklenmemiş olabilir.
- Anahtar ifade tabanlı doğruluk ölçütü katıdır: doğru ama farklı kelimelerle verilmiş bir cevap yanlış sayılabilir. Bu yüzden isteğe bağlı LLM hakem ölçütü eklendi.
- Yalnızca tek bir yönetmelik kapsanıyor. Fakülte yönergeleri, burs ve yurt kuralları eklenebilir.
- BM25 eş anlamlıları yakalayamıyor. Gömme (embedding) tabanlı ya da karma getirme denenebilir.
- Asistan resmî görüş vermez. Önemli kararlarda Öğrenci İşleri'ne danışılmalıdır.

## 10. Kaynaklar

- İstanbul Üniversitesi-Cerrahpaşa Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği, Resmî Gazete, 20.08.2018, sayı 30515.
- Google Gemini API belgeleri: yapılandırılmış çıktı (structured output).
- Robertson, S. ve Zaragoza, H. (2009). The Probabilistic Relevance Framework: BM25 and Beyond.
- Lewis, P. vd. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.
