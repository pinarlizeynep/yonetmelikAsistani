"""LLM istemcileri: Gemini (gerçek) ve FakeLLM (API anahtarı olmadan uçtan uca deneme için)."""
import json
import os
import re
import time
from dataclasses import dataclass


@dataclass
class LLMResponse:
    text: str
    seconds: float


class GeminiLLM:
    """Google Gemini API istemcisi. Anahtar GEMINI_API_KEY ortam değişkeninden okunur."""

    def __init__(self, model: str | None = None, api_key: str | None = None, min_interval: float | None = None):
        from google import genai

        key = api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY tanımlı değil. .env.example dosyasına bakın.")
        self.client = genai.Client(api_key=key)
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        # Ücretsiz katmandaki dakika başı istek sınırına takılmamak için çağrılar arası bekleme
        self.min_interval = float(min_interval if min_interval is not None else os.environ.get("LLM_MIN_INTERVAL", "4"))
        self._last = 0.0

    def generate(self, system: str, prompt: str, schema: dict | None = None, temperature: float = 0.0) -> LLMResponse:
        from google.genai import types

        cfg = {"system_instruction": system, "temperature": temperature}
        if schema is not None:
            cfg["response_mime_type"] = "application/json"
            cfg["response_json_schema"] = schema
        config = types.GenerateContentConfig(**cfg)

        for attempt in range(5):
            wait = self.min_interval - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            start = time.time()
            try:
                resp = self.client.models.generate_content(model=self.model, contents=prompt, config=config)
                self._last = time.time()
                return LLMResponse(text=resp.text or "", seconds=time.time() - start)
            except Exception as exc:  # kota (429) veya geçici hata: bekleyip yeniden dene
                self._last = time.time()
                msg = str(exc)
                if attempt < 4 and ("429" in msg or "503" in msg or "RESOURCE_EXHAUSTED" in msg or "UNAVAILABLE" in msg):
                    time.sleep(10 * (attempt + 1))
                    continue
                raise
        raise RuntimeError("LLM çağrısı tekrar denemelere rağmen başarısız oldu")


class FakeLLM:
    """API anahtarı olmadan akışı denemek için basit, kurallı sahte model.

    Gerçek bir dil modeli değildir; yalnızca kodun uçtan uca çalıştığını göstermek içindir.
    """

    model = "fake"

    def generate(self, system: str, prompt: str, schema: dict | None = None, temperature: float = 0.0) -> LLMResponse:
        props = (schema or {}).get("properties", {})
        if "kapsam_ici" in props:
            soru = prompt.split("Soru:")[-1].strip()
            out = {"kapsam_ici": True, "konu": "genel", "arama_sorgusu": soru}
        elif "destekleniyor" in props:
            out = {"destekleniyor": True, "gerekce": "sahte model", "duzeltilmis_cevap": ""}
        else:
            m = re.search(r"\[Madde ([^\]–]+?) – [^\]]*\]\n(.+)", prompt)
            if m:
                madde, metin = m.group(1).strip(), m.group(2)
                ilk_cumle = metin.split(".")[0][:300]
                out = {"cevap_bulundu": True, "cevap": ilk_cumle, "maddeler": [madde],
                       "alinti": ilk_cumle[:150], "guven": "orta"}
            else:
                out = {"cevap_bulundu": False, "cevap": "Bilmiyorum.", "maddeler": [], "alinti": "", "guven": "dusuk"}
        return LLMResponse(text=json.dumps(out, ensure_ascii=False), seconds=0.0)


def get_llm(kind: str | None = None, **kwargs):
    kind = kind or os.environ.get("LLM_PROVIDER", "gemini")
    if kind == "fake":
        return FakeLLM()
    return GeminiLLM(**kwargs)
