# İÜC Yönetmelik Asistanı

İstanbul Üniversitesi-Cerrahpaşa **Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği** hakkındaki öğrenci sorularını, yönetmeliğe dayanarak ve **madde numarası vererek** yanıtlayan, LLM tabanlı bir web uygulaması.

Prompt Engineering dersi dönem projesidir.

**Canlı uygulama:** https://yonetmelikasistani-g53noevgdypmxktvoa5g2h.streamlit.app/

## Problem

Öğrenciler devamsızlık sınırı, bütünleme hakkı, kayıt dondurma, azami süre ve mezuniyet ortalaması gibi konularda yönetmeliği okumak yerine arkadaşlarına ya da sosyal medyaya soruyor ve çoğu zaman yanlış bilgi alıyor.

Genel amaçlı sohbet modelleri de bu sorulara başka üniversitelerin kurallarıyla, kaynak göstermeden ve uydurarak cevap verebiliyor.

Bu asistan:

- Yalnızca İÜC yönetmeliğine dayanıyor.
- Dayandığı maddeyi ve maddeden bir alıntıyı gösteriyor.
- Yönetmelikte olmayan bir soruda tahmin yürütmek yerine bulamadığını söylüyor.

## Kullanılan prompt engineering teknikleri

| Teknik | Nerede |
|---|---|
| Zero-shot | `prompts/v1_zero_shot.md` (karşılaştırma için temel sürüm) |
| Rol verme (role prompting) | v2 ve v3 cevap promptları: "Öğrenci İşleri danışmanı" |
| RAG (getirmeyle zenginleştirme) | v2 ve v3: BM25 ile ilgili maddeler bağlam olarak verilir |
| Few-shot | `prompts/v3_cevap.md`: 3 örnek, biri cevapsız soru |
| Yapılandırılmış çıktı (JSON şeması) | v3: model çıktısı JSON şemasıyla zorlanır |
| Prompt zincirleme (chaining) | v3: sınıflandır → getir → cevapla → doğrula |
| Sorgu yeniden yazma | `prompts/v3_siniflandirici.md`: "büt" → "bütünleme sınavı" |
| Öz-doğrulama (self-verification) | `prompts/v3_dogrulayici.md` |

## Mimari

```
Soru ─► [1] Sınıflandırıcı (kapsam içi mi? + arama sorgusu)
            │ kapsam dışı ─► "Yönetmelikte bulamadım"
            ▼
        [2] BM25 getirme (en ilgili k madde)
            ▼
        [3] Cevap (rol + few-shot + JSON şeması)
            ▼
        [4] Doğrulayıcı (cevap maddelerce destekleniyor mu?)
            ▼
        Cevap + madde no + alıntı
```

## Klasör yapısı

```
app.py                  Streamlit arayüzü
asistan/
  ingest.py             Yönetmeliği maddelere böler → data/chunks.json
  retriever.py          BM25 getirme
  llm.py                Gemini istemcisi (+ anahtarsız deneme için sahte model)
  pipeline.py           v1, v2, v3 akışları
  textnorm.py           Türkçe küçük harf, normalleştirme, kök kısaltma
prompts/                Tüm promptlar (sürüm sürüm)
data/yonetmelik.txt     Yönetmelik metni
data/chunks.json        Maddelere bölünmüş metin
eval/questions.csv      50 test sorusu (40 cevaplı, 10 yönetmelikte olmayan)
eval/run_eval.py        Sürümleri karşılaştıran test betiği
results/                Test çıktıları (CSV, Markdown tablo, grafik)
tests/                  Anahtarsız birim testleri
RAPOR.md                Proje raporu
```

## Kurulum

Python 3.10 veya üstü gerekir.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### API anahtarı

1. [Google AI Studio](https://aistudio.google.com/apikey) üzerinden ücretsiz bir Gemini API anahtarı oluşturun.
2. `.env.example` dosyasını `.env` adıyla kopyalayın ve anahtarı `GEMINI_API_KEY=` satırına yazın.

`.env` dosyası `.gitignore` içinde olduğu için GitHub'a yüklenmez.

Varsayılan model `gemini-3.5-flash-lite`. Başka bir model için `.env` içinde `GEMINI_MODEL` değerini değiştirin.

Ücretsiz katmanın dakika ve gün başına istek sınırları vardır. Güncel sınırları AI Studio'da kontrol edin. Sınıra takılırsanız `LLM_MIN_INTERVAL` değerini büyütün ya da testleri `--limit` ile parça parça çalıştırın.

## Çalıştırma

```bash
streamlit run app.py
```

Kenar çubuğundan prompt sürümünü (v1, v2, v3) ve getirilecek madde sayısını seçebilirsiniz. Her cevabın altında getirilen maddeler, zincirin ara adımları ve ham JSON çıktısı açılır kutularda görünür.

API anahtarı olmadan arayüzü denemek için:

```bash
LLM_PROVIDER=fake streamlit run app.py
```

Sahte model gerçek cevap üretmez, yalnızca akışın çalıştığını gösterir.

## Web sitesi olarak yayımlama (Streamlit Community Cloud)

1. Projeyi GitHub'a yükleyin (`.env` yüklenmez).
2. [share.streamlit.io](https://share.streamlit.io) adresinde GitHub hesabıyla giriş yapıp **Create app** deyin; depoyu ve `app.py` dosyasını seçin.
3. **Advanced settings → Secrets** alanına şunu yazın:

```toml
GEMINI_API_KEY = "anahtarınız"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

4. **Deploy** deyin. Verilen bağlantıyı açan herkes asistanı anahtar girmeden kullanabilir.

## Testler

```bash
# Anahtar gerektirmeyen birim testleri
python -m pytest -q

# Yalnızca getirme başarısı (anahtar gerekmez)
python -m eval.run_eval --sadece-getirme

# Önce birkaç soruyla deneme
python -m eval.run_eval --surumler v3 --limit 5

# Tam karşılaştırma (v1, v2, v3 × 50 soru)
python -m eval.run_eval --surumler v1 v2 v3

# LLM hakemli doğruluk da hesapla
python -m eval.run_eval --surumler v1 v2 v3 --hakem

# Kayıtlı sonuçları model çağırmadan güncel ölçütlerle yeniden puanla
python -m eval.run_eval --yeniden-puanla results/20261220_0120_ayrinti.csv
```

Bir tam karşılaştırma yaklaşık 250 model çağrısı yapar: v1 ve v2 soru başına 1, v3 soru başına 3 çağrı. Günlük sınır yetmezse sürümleri ayrı günlerde çalıştırın.

Çıktılar `results/` klasörüne yazılır:

- `<tarih>_ayrinti.csv`: her soru için cevap, maddeler ve ölçütler
- `<tarih>_ozet.csv` ve `<tarih>_ozet.md`: sürüm bazında özet tablo
- `<tarih>_grafik.png`: sürümleri karşılaştıran grafik
- `son_ozet.csv`: arayüzdeki "Test sonuçları" sekmesinin okuduğu dosya

### Ölçütler

| Ölçüt | Anlamı |
|---|---|
| cevap_dogrulugu | Cevaplı sorularda beklenen anahtar ifadelerin cevapta geçme oranı |
| madde_dogrulugu | Atıf yapılan maddelerden en az birinin beklenen madde olma oranı |
| getirme_basarisi | Beklenen maddenin getirilen k madde arasında olma oranı |
| dogru_red_orani | Yönetmelikte olmayan sorularda "bulamadım" deme oranı |
| json_gecerlilik | Çıktının doğrudan geçerli JSON olma oranı |
| hakem_dogrulugu | (isteğe bağlı) LLM hakemin cevabı doğru bulma oranı |

## Prompt optimizasyonu (v4)

`prompts/v4_*.md` dosyaları v3'ün test hatalarına göre hazırlandı. Neyin neden değiştiği her dosyanın başındaki açıklamada ve RAPOR.md'nin 7. bölümünde yazıyor. Karşılaştırmak için:

```bash
python -m eval.run_eval --surumler v3 v4
```

Yeni bir optimizasyon turu için aynı yöntem kullanılabilir:

1. `results/<tarih>_ayrinti.csv` dosyasında v3'ün yanlış yaptığı soruları bulun.
2. Hatanın nedenini yazın: yanlış madde mi getirildi, model maddeyi mi yanlış okudu, gereksiz yere mi reddetti?
3. Değiştirmek istediğiniz promptu yeni bir sürüm önekiyle kopyalayın, örneğin `prompts/v5_siniflandirici.md`. Kopyalanmayan adımlar otomatik olarak v3 promptunu kullanır (v4'ünkini değil), bu yüzden v4'ten başlıyorsanız üç dosyayı da kopyalayın.
4. Değişikliği yapın ve karşılaştırın:

```bash
python -m eval.run_eval --surumler v4 v5
```

5. Önceki ve sonraki sonuçları RAPOR.md'deki optimizasyon bölümüne yazın.

Yeni sürüm dosyaları oluşturulunca arayüzün sürüm listesinde de görünür.

## Yönetmeliği resmî PDF'ten yeniden almak

`data/yonetmelik.txt`, yönetmeliğin İÜC sitesindeki PDF'inden (Rev.00) elle aktarılmıştır. Resmî PDF'i indirip metni yeniden oluşturmak için:

```bash
python -m asistan.ingest yonetmelik.pdf
```

Bu komut `data/chunks.json` dosyasını yeniden üretir.

## Sınırlılıklar

- Asistan resmî görüş vermez. Önemli kararlarda Öğrenci İşleri'ne danışılmalıdır.
- Yalnızca bu yönetmeliği kapsar. Fakülteye özel yönergeler, burs ve yurt kuralları kapsam dışıdır.
- Yönetmeliğin sonradan değiştirilmiş maddeleri eklenmemiş olabilir.
