"""Türkçe metin normalizasyonu ve basit kök bulma (getirme ve değerlendirme için)."""
import re

STOPWORDS = {
    "ve", "veya", "ile", "bir", "bu", "şu", "o", "da", "de", "mi", "mı", "mu", "mü",
    "ne", "nedir", "nasıl", "kaç", "için", "gibi", "olan", "olarak", "ise", "ki",
    "en", "her", "hangi", "var", "yok", "mı?", "ben", "benim", "bana", "eğer",
    "ama", "ancak", "çok", "daha", "sonra", "önce", "kadar", "göre", "olur", "olursa",
}

_TOKEN_RE = re.compile(r"[a-zçğıöşüâîû0-9]+(?:[.,][0-9]+)?")


def tr_lower(text: str) -> str:
    """Türkçe büyük/küçük harf kurallarına uygun küçültme (I→ı, İ→i)."""
    return text.replace("I", "ı").replace("İ", "i").lower()


def normalize(text: str) -> str:
    """Karşılaştırma için: küçült, şapkaları kaldır, ondalık virgülü noktaya çevir, boşlukları sadeleştir."""
    t = tr_lower(text)
    t = t.replace("â", "a").replace("î", "i").replace("û", "u")
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    t = t.replace("%", " % ")
    t = re.sub(r"[’'`´]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def tokenize(text: str, stem: bool = True) -> list[str]:
    """Kelimelere ayır, durak kelimeleri at; stem=True ise ilk 5 harfi kök say (Türkçe için basit ve etkili)."""
    tokens = _TOKEN_RE.findall(normalize(text))
    out = []
    for tok in tokens:
        if tok in STOPWORDS:
            continue
        if stem and tok.isalpha() and len(tok) > 5:
            tok = tok[:5]
        out.append(tok)
    return out
