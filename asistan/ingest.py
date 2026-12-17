"""Yönetmelik metnini (TXT veya PDF) madde madde parçalara ayırır ve data/chunks.json'a yazar.

Kullanım:
    python -m asistan.ingest data/yonetmelik.txt
    python -m asistan.ingest data/yonetmelik.pdf
"""
import json
import re
import sys
from pathlib import Path

MADDE_RE = re.compile(r"(?m)^[ \t]*((?:GEÇİCİ[ \t]+)?MADDE[ \t]+\d+)[ \t]*[–-][ \t]*")
BOLUM_RE = re.compile(r"(?m)^[ \t]*((?:BİRİNCİ|İKİNCİ|ÜÇÜNCÜ|DÖRDÜNCÜ|BEŞİNCİ|ALTINCI|YEDİNCİ)[ \t]+BÖLÜM)[ \t]*\n[ \t]*(.+)$")
# PDF'ten gelen sayfa alt bilgileri (resmi PDF'in her sayfasında var)
NOISE_RE = re.compile(r"(?m)^.*(ELEKTRONİK NÜSHADIR|Dok\.No:|Yay\.Tar:).*$")

KAYNAK_ADI = "İstanbul Üniversitesi-Cerrahpaşa Önlisans ve Lisans Eğitim ve Öğretim Yönetmeliği"


def read_source(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    else:
        text = path.read_text(encoding="utf-8")
    text = NOISE_RE.sub("", text)
    return text


def _tr_cap(text: str) -> str:
    low = " ".join(w.replace("I", "ı").replace("İ", "i").lower() for w in text.split())
    return " ".join(w[:1].replace("i", "İ").upper() + w[1:] for w in low.split())


def _bolum_at(text: str, pos: int) -> str:
    bolum = ""
    for m in BOLUM_RE.finditer(text):
        if m.start() > pos:
            break
        bolum = f"{_tr_cap(m.group(1))}: {m.group(2).strip()}"
    return bolum


def split_articles(text: str, kaynak: str = KAYNAK_ADI) -> list[dict]:
    matches = list(MADDE_RE.finditer(text))
    chunks = []
    for i, m in enumerate(matches):
        label = re.sub(r"\s+", " ", m.group(1)).strip()
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end():end]

        # Başlık: madde işaretinden hemen önceki boş olmayan satır
        before = text[matches[i - 1].end() if i > 0 else 0:start].rstrip().splitlines()
        baslik = before[-1].strip() if before else ""
        # Sonraki maddenin başlığını ve bölüm başlıklarını bu maddenin gövdesinden çıkar
        body_lines = body.rstrip().splitlines()
        if i + 1 < len(matches) and body_lines:
            body_lines = body_lines[:-1]
        body = "\n".join(body_lines)
        body = BOLUM_RE.sub("", body)
        body = re.sub(r"\n{2,}", "\n", body).strip()

        no = re.search(r"\d+", label).group(0)
        gecici = label.upper().startswith("GEÇİCİ")
        chunks.append({
            "id": f"g{no}" if gecici else f"m{no}",
            "madde": f"Geçici {no}" if gecici else no,
            "baslik": baslik,
            "bolum": _bolum_at(text, start),
            "kaynak": kaynak,
            "metin": f"{label} – {body}",
        })
    return chunks


def main(argv: list[str]) -> None:
    src = Path(argv[1]) if len(argv) > 1 else Path("data/yonetmelik.txt")
    out = Path(argv[2]) if len(argv) > 2 else Path("data/chunks.json")
    chunks = split_articles(read_source(src))
    out.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(chunks)} madde yazıldı: {out}")


if __name__ == "__main__":
    main(sys.argv)
