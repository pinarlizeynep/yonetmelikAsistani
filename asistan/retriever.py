"""Madde bazlı BM25 getirme (retrieval). İnternet ve API anahtarı gerektirmez."""
import json
from pathlib import Path

from rank_bm25 import BM25Okapi

from .textnorm import tokenize

DEFAULT_CHUNKS = Path(__file__).resolve().parent.parent / "data" / "chunks.json"


class Retriever:
    def __init__(self, chunks_path: Path | str = DEFAULT_CHUNKS, title_weight: int = 2):
        self.chunks: list[dict] = json.loads(Path(chunks_path).read_text(encoding="utf-8"))
        self.by_id = {c["id"]: c for c in self.chunks}
        docs = []
        for c in self.chunks:
            # Başlık kelimeleri birkaç kez eklenerek ağırlıklandırılır ("Devam zorunluluğu" gibi)
            text = (" " + c["baslik"]) * title_weight + " " + c["metin"]
            docs.append(tokenize(text))
        self.bm25 = BM25Okapi(docs)

    def search(self, query: str, k: int = 4) -> list[dict]:
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(self.chunks)), key=lambda i: scores[i], reverse=True)[:k]
        return [dict(self.chunks[i], skor=round(float(scores[i]), 3)) for i in ranked]


def format_context(chunks: list[dict]) -> str:
    """Getirilen maddeleri prompta konacak biçime çevirir."""
    parts = []
    for c in chunks:
        parts.append(f"[Madde {c['madde']} – {c['baslik']}]\n{c['metin']}")
    return "\n\n".join(parts)
