# İÜC Yönetmelik Asistanı – Proje Raporu

**Ders:** Prompt Engineering
**Öğrenci:** Zeynep Pınarlı
**Tarih:** Aralık 2026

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

Tüm sürümler aynı model (`gemini-3.5-flash-lite`), aynı 50 soru ve k=4 ile çalıştırıldı. 150 çalıştırmanın hiçbiri hata vermedi.
Ham çıktılar: `results/20261220_0120_ayrinti.csv`. Yeniden puanlanmış özet: `results/20261220_0120_yeniden_ozet.md`.

| Sürüm | Cevap doğruluğu | Madde doğruluğu | Getirme | Doğru red | JSON | Ort. süre (sn) | Ort. çağrı |
|---|---|---|---|---|---|---|---|
| v1 – zero-shot | 0,45 (18/40) | 0,08 (3/40) | – | 1,00 (10/10) | 1,00 | 4,97 | 1,00 |
| v2 – RAG + rol | 0,90 (36/40) | 0,88 (35/40) | 0,93 | 1,00 (10/10) | 1,00 | 5,10 | 1,00 |
| v3 – zincir | 0,88 (35/40) | 0,90 (36/40) | 0,97* | 1,00 (10/10) | 1,00 | 12,75 | 2,56 |

\* v3'te sınıflandırıcının reddettiği 2 soruda getirme yapılmadığı için getirme başarısı 38 soru üzerinden hesaplandı.

![Sürüm karşılaştırması](results/20261220_0120_yeniden_grafik.png)

**Ölçüm düzeltmesi.** İlk çalıştırmada cevap doğruluğu v1 0,425, v2 0,825, v3 0,80 çıktı. Hatalı cevapları tek tek incelediğimde bazı doğru cevapların yanlış sayıldığını gördüm. "%70'ine" ve "1,80'in" gibi Türkçe ek almış sayılar, metin normalleştirilirken "70ine" ve "1.80in" hâline geliyordu ve sayı eşleştirmesi kelime sınırı beklediği için bunları kaçırıyordu. Eşleştirme kuralı "sayıdan sonra başka bir rakam gelmesin" olarak düzeltildi ve kayıtlı cevaplar model yeniden çağrılmadan yeniden puanlandı (`python -m eval.run_eval --yeniden-puanla ...`). Bu düzeltme için birim testi de eklendi. Yukarıdaki tablo düzeltilmiş değerleri gösteriyor.

**Yorum:**

- **En büyük kazanç RAG'den geliyor.** Yönetmelik verilmeyen v1, soruların yarısından azını doğru yanıtladı ve madde numarasını neredeyse hiç doğru veremedi (3/40). Örneğin sınamalı öğrenci sınırını 1,80 yerine 2,00 olarak, başka bir madde numarasıyla verdi. İlgili maddeleri bağlam olarak veren v2'de cevap doğruluğu 0,45'ten 0,90'a, madde doğruluğu 0,08'den 0,88'e çıktı.
- **v3 zinciri getirmeyi ve atfı iyileştirdi, cevap doğruluğunu iyileştirmedi.** Sorgu yeniden yazma, ham soruyla bulunamayan maddeleri buldurdu (getirme 0,93 → 0,97, madde doğruluğu 0,88 → 0,90). Ancak sınıflandırıcı kapsam içi iki soruyu yanlışlıkla reddetti, bu yüzden cevap doğruluğu v2'nin biraz altında kaldı (35/40 ve 36/40).
- **Yönetmelikte olmayan sorularda üç sürüm de 10/10 doğru red verdi.** v1 bile yemekhane ya da kütüphane sorusunda yönetmelikte bilgi olmadığını söyledi. Bu modelde red davranışı v1'den itibaren güçlü, bu yüzden v3'ün sınıflandırıcısının asıl katkısı kapsam dışı sorularda model çağrısı sayısını azaltmak oldu (ortalama 2,56 çağrı).
- **Bedel süre.** v3 soru başına yaklaşık 2,5 kat daha fazla model çağrısı yapıyor ve 2,5 kat daha yavaş (12,75 sn).
- JSON geçerliliği bu modelde tüm sürümlerde 1,00 çıktı. Yapılandırılmış çıktının (JSON şeması) etkisi bu ölçütte görünmüyor.

### 6.3 v3'ün hataları

Düzeltilmiş puanlamaya göre v3'ün yanlış ya da eksik yanıtladığı 5 soru:

| Soru | Beklenen | v3'ün yaptığı | Neden |
|---|---|---|---|
| S15 – Sınamalı öğrenci burs başvurusu yapabilir mi? | Madde 23: aday gösterilemez | "Yönetmelikte bulamadım" | Sınıflandırıcı "burs" kelimesi yüzünden soruyu kapsam dışı saydı |
| S23 – Sınavda kopya çeken öğrenci ne alır? | Madde 24: sıfır | "Yönetmelikte bulamadım" | Sınıflandırıcı kopyayı kapsam dışı saydı |
| S10 – Finalden en az kaç almam lazım? | Madde 21: en az 40 | Finalin nota katkı oranını (%50-70, Madde 20) verdi | Madde 21 getirildiği hâlde konusu benzer başka maddeyle cevap verdi |
| S20 – Büte kimler girebilir? | Madde 24: FF, DD, DC alanlar | "Başarısız ya da koşullu başarılı olanlar" dedi, harf notlarını yazmadı | Listedeki ayrıntıları atladı |
| S02 – Laboratuvar ve uygulamalara devam şartı nedir? | Madde 19: %80 | Klinik derslerle ilgili başka bir kuralı verdi | Madde 19 getirilmedi; yönetmelikte "laboratuvar" kelimesi geçmiyor, "uygulama çalışması" geçiyor |

Ayrıca S14'te cevap doğru olsa da cümlenin içine anlamsız, Türkçe olmayan bir kelime karıştı ("sayıl fabricación"). Doğrulayıcı bunu yakalamadı.

## 7. Prompt optimizasyonu (v3 → v4)

v4, v3 ile aynı zinciri kullanır. Yalnızca üç prompt değiştirildi (`prompts/v4_*.md`). Her değişiklik bir gözlenen hataya dayanıyor:

| # | Gözlenen hata | Prompttaki değişiklik | Dosya |
|---|---|---|---|
| 1 | Kapsam içi sorular reddedildi (S15, S23) | Kapsam listesine sınav kuralları/kopya ve sınamalı öğrencinin hakları eklendi. "Soru kapsam içi bir konuya dokunuyorsa başka bir konuyla birlikte geçse de kapsam içi say; emin değilsen kapsam içi say" kuralı eklendi. | `v4_siniflandirici.md` |
| 2 | Günlük ifade getirmeyi kaçırdı (S02) | Terim eşlemesine "laboratuvar/uygulama dersi → uygulama çalışması devam zorunluluğu", "vize → ara sınav", "geçmek için kaç → başarı notunun hesaplanması, en az", "kopya → kopya girişimi" eklendi. | `v4_siniflandirici.md` |
| 3 | Konusu benzer ama soruyu karşılamayan maddeden cevap (S10) | "Önce sorunun neyi sorduğunu belirle (oran mı, en düşük not mu, süre mi); bu değeri doğrudan veren cümleye dayan" kuralı eklendi. | `v4_cevap.md` |
| 4 | Listedeki ayrıntılar atlandı (S20) | "Kimler/nelerdir sorularında sayılan bütün grupları, harf notlarını ve şartları yaz" kuralı eklendi; "maddeler" alanına dayanılan bütün maddeler yazılsın. | `v4_cevap.md` |
| 5 | Doğrulayıcı yanlış odaklı cevabı ve bozuk kelimeyi kaçırdı (S10, S14) | Doğrulayıcıya "cevap sorulan değeri mi veriyor", "listede eksik var mı" ve "anlamsız/yabancı kelime var mı" kontrolleri eklendi. | `v4_dogrulayici.md` |

`python -m eval.run_eval --surumler v3 v4` sonucu (aynı model, aynı 50 soru, hatasız; `results/20261220_1136_*`):

| Sürüm | Cevap doğruluğu | Madde doğruluğu | Getirme | Doğru red | JSON | Ort. süre (sn) | Ort. çağrı |
|---|---|---|---|---|---|---|---|
| v3 | 0,925 (37/40) | 0,925 (37/40) | 0,97 | 1,00 (10/10) | 1,00 | 13,13 | 2,54 |
| v4 | 0,975 (39/40) | 0,950 (38/40) | 0,98 | 1,00 (10/10) | 1,00 | 14,88 | 2,66 |

![v3 ve v4 karşılaştırması](results/20261220_1136_grafik.png)

**Yorum:**

- **v4, hedeflediği hatalardan üçünü düzeltti.** Laboratuvara devam (S02), sınamalı öğrencinin bursu (S15) ve kopyanın cezası (S23) sorularında v3 bu çalıştırmada da "yönetmelikte bulamadım" dedi. v4 üçünü de doğru madde ve doğru cevapla yanıtladı. S02'de terim eşlemesi sayesinde Madde 19 getirildi, S15 ve S23'te sınıflandırıcı soruları artık kapsam içi saydı.
- **S10'da cevap düzeldi ama atıf yanlış kaldı.** v4 "en az 40" cevabını doğru verdi, ancak dayanak olarak Madde 21 yerine Madde 20'yi gösterdi. Cevap kuralı işe yaradı, madde numarası seçimi işe yaramadı.
- **S28'de geriye gidiş oldu.** v3 "vizeye girmemek finale girmeye engel değil" diye doğru cevap verdi. v4'te "vize → ara sınav yarıyıl içi sınav" eşlemesi arama sorgusunu değiştirdi, Madde 25 getirilen 4 madde arasına girmedi ve model mazeret sınavı ile devam şartını anlattı. Bir hatayı düzeltmek için eklenen eşleme, başka bir soruyu bozdu.
- **Bedel küçük.** v4 soru başına yaklaşık 1,7 saniye daha yavaş. "Emin değilsen kapsam içi say" kuralı nedeniyle bir kapsam dışı soru daha cevap adımına geçti (ortalama çağrı 2,54 → 2,66), ama yine doğru şekilde reddedildi.
- **Aynı sürüm iki çalıştırmada farklı sonuç verdi.** v3, ilk çalıştırmada 35/40, bu çalıştırmada 37/40 doğru cevap verdi. Örneğin S10'u ilk seferde yanlış, ikincisinde doğru yanıtladı. Model sıcaklık 0'da çalışsa da çıktılar tam olarak tekrarlanmıyor. Bu yüzden v3 ile v4'ü aynı çalıştırmada karşılaştırdım; 1-2 soruluk farkları tek başına kesin kanıt saymamak gerekir.

**Sonraki adım (v5 için):** S28'deki geriye gidişi gidermek için "vize" eşlemesine "ara sınav" yanında "sınavlara katılma" ifadesi eklenebilir ya da getirilen madde sayısı (k) 4'ten 5'e çıkarılabilir. S10'daki atıf hatası için cevap promptuna "alıntıyı hangi maddeden aldıysan o maddenin numarasını yaz" kuralı eklenebilir.

**Aşırı uyum (overfitting) riski.** v4'teki değişiklikler aynı 50 soruda gözlenen hatalara bakılarak yapıldı ve aynı sorularla ölçüldü. Bu nedenle v4'ün bu sorulardaki artışı, yeni sorulardaki başarıyı olduğundan iyi gösterebilir. Değişiklikleri tek tek sorulara değil hata türlerine yönelik ve genel kurallar olarak yazmaya çalıştım (ör. "kopya" sorusunun cevabını prompta yazmadım). Daha güvenilir bir ölçüm için v4'ü hiç görmediği yeni sorularla da denemek gerekir.

## 8. Uygulama

Streamlit arayüzü:

- Sohbet kutusu ve örnek soru düğmeleri.
- Her cevapta dayanak madde numarası ve maddeden alıntı.
- Açılır kutularda getirilen maddelerin tam metni, zincirin ara adımları ve ham JSON çıktısı.
- Kenar çubuğunda sürüm seçimi (v1, v2, v3 ve varsa v4) ve getirilecek madde sayısı.
- "Test sonuçları" sekmesinde son değerlendirmenin tablosu ve grafiği.

Uygulama Streamlit Community Cloud'da yayında: https://yonetmelikasistani-g53noevgdypmxktvoa5g2h.streamlit.app/

Ekran görüntüleri (telefondan, `gemini-3.5-flash-lite` ile):

| Ana sayfa | Örnek cevap (v3) | Sürüm seçimi |
|---|---|---|
| ![Ana sayfa](docs/ekran/01_ana_sayfa.png) | ![Örnek cevap](docs/ekran/02_cevap.png) | ![Sürüm seçimi](docs/ekran/03_surum_secimi.png) |

- **Ana sayfa:** Sekmeler (Soru sor, Test sonuçları, Hakkında), örnek soru düğmeleri ve soru kutusu.
- **Örnek cevap:** "Bütünlemeye kimler girebilir?" sorusuna v3 zincirinin cevabı. Cevabın altında dayanak maddeler (24 ve 26), maddeden alıntı, güven düzeyi, model çağrısı sayısı ve süre görünüyor. Alıntıda FF, DD ve DC harf notları geçiyor, ancak v3'ün cevap cümlesi bunları yazmıyor. Bu, 6.3'te anlatılan "listedeki ayrıntıları atlama" hatasının bir örneği.
- **Sürüm seçimi:** Kenar çubuğunda v1'den v4'e kadar prompt sürümleri seçilebiliyor; böylece aynı soru farklı sürümlerle denenip karşılaştırılabiliyor.

## 9. Sınırlılıklar ve gelecek çalışmalar

- Yönetmelik metni PDF'in Rev.00 sürümünden elle aktarıldı. Sonradan yapılan değişiklikler eklenmemiş olabilir.
- Anahtar ifade tabanlı doğruluk ölçütü katıdır: doğru ama farklı kelimelerle verilmiş bir cevap yanlış sayılabilir (6.2'deki ölçüm düzeltmesi buna bir örnek). Bu yüzden isteğe bağlı LLM hakem ölçütü eklendi.
- 50 soruluk test kümesi küçük; sürümler arasındaki 1-2 soruluk farklar anlamlı olmayabilir.
- Yalnızca tek bir yönetmelik kapsanıyor. Fakülte yönergeleri, burs ve yurt kuralları eklenebilir.
- BM25 eş anlamlıları yakalayamıyor. Gömme (embedding) tabanlı ya da karma getirme denenebilir.
- Asistan resmî görüş vermez. Önemli kararlarda Öğrenci İşleri'ne danışılmalıdır.

## 10. Kaynaklar

- İstanbul Üniversitesi-Cerrahpaşa Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği, Resmî Gazete, 20.08.2018, sayı 30515.
- Google Gemini API belgeleri: yapılandırılmış çıktı (structured output).
- Robertson, S. ve Zaragoza, H. (2009). The Probabilistic Relevance Framework: BM25 and Beyond.
- Lewis, P. vd. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.
