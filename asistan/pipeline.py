"""Prompt sürümleri ve v3 prompt zinciri.

v1  zero-shot, getirme yok
v2  RAG + rol, JSON metinle istenir
v3  zincir: sınıflandır → getir → cevapla (rol + few-shot + JSON şeması) → doğrula
v4+ v3 ile aynı zincir; prompts/v4_*.md dosyaları varsa onları kullanır (prompt optimizasyonu için)
"""
import json
import re
import time
from pathlib import Path

from .retriever import Retriever, format_context

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
RED_CEVABI = "Bu sorunun cevabını yönetmelikte bulamadım. Öğrenci İşleri'ne danışmanı öneririm."

SINIFLANDIRICI_SEMA = {
    "type": "object",
    "properties": {
        "kapsam_ici": {"type": "boolean"},
        "konu": {"type": "string"},
        "arama_sorgusu": {"type": "string"},
    },
    "required": ["kapsam_ici", "konu", "arama_sorgusu"],
}

CEVAP_SEMA = {
    "type": "object",
    "properties": {
        "cevap_bulundu": {"type": "boolean"},
        "cevap": {"type": "string"},
        "maddeler": {"type": "array", "items": {"type": "string"}},
        "alinti": {"type": "string"},
        "guven": {"type": "string", "enum": ["yuksek", "orta", "dusuk"]},
    },
    "required": ["cevap_bulundu", "cevap", "maddeler", "alinti", "guven"],
}

DOGRULAYICI_SEMA = {
    "type": "object",
    "properties": {
        "destekleniyor": {"type": "boolean"},
        "gerekce": {"type": "string"},
        "duzeltilmis_cevap": {"type": "string"},
    },
    "required": ["destekleniyor", "gerekce", "duzeltilmis_cevap"],
}


def load_prompt(name: str) -> tuple[str, str]:
    """prompts/<name>.md dosyasını '## SYSTEM' ve '## USER' bölümlerine ayırır."""
    text = (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    system = text.split("## SYSTEM", 1)[1].split("## USER", 1)[0].strip()
    user = text.split("## USER", 1)[1].strip()
    return system, user


def fill(template: str, **values: str) -> str:
    # str.format kullanılmaz; promptlardaki JSON süslü parantezleri bozulmasın diye
    for key, val in values.items():
        template = template.replace("{" + key + "}", val)
    return template


def parse_json(text: str) -> tuple[dict | None, bool]:
    """Model çıktısındaki JSON'u ayıklar. (veri, json_gecerli) döner."""
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(cleaned), True
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", cleaned, flags=re.S)
        if m:
            try:
                return json.loads(m.group(0)), False  # kurtarıldı ama biçim kurala uymuyordu
            except json.JSONDecodeError:
                pass
    return None, False


def _normalize_madde(m) -> str:
    s = str(m).strip()
    s = re.sub(r"(?i)^madde\s*", "", s)
    return s.strip(" .")


def _result_from(data: dict | None, raw: str) -> dict:
    if data is None:
        return {"cevap_bulundu": True, "cevap": raw.strip(), "maddeler": [], "alinti": "", "guven": "dusuk"}
    return {
        "cevap_bulundu": bool(data.get("cevap_bulundu", True)),
        "cevap": str(data.get("cevap", "")).strip(),
        "maddeler": [_normalize_madde(m) for m in (data.get("maddeler") or [])],
        "alinti": str(data.get("alinti", "")).strip(),
        "guven": str(data.get("guven", "orta")),
    }


class Asistan:
    def __init__(self, llm, retriever: Retriever | None = None, top_k: int = 4):
        self.llm = llm
        self.retriever = retriever or Retriever()
        self.top_k = top_k

    def answer(self, soru: str, version: str = "v3") -> dict:
        start = time.time()
        if version == "v1":
            out = self._v1(soru)
        elif version == "v2":
            out = self._v2(soru)
        else:
            out = self._chain(soru, version)
        out["surum"] = version
        out["sure_sn"] = round(time.time() - start, 2)
        return out

    # v1: zero-shot, bağlamsız
    def _v1(self, soru: str) -> dict:
        system, user = load_prompt("v1_zero_shot")
        raw = self.llm.generate(system, fill(user, soru=soru)).text
        data, ok = parse_json(raw)
        res = _result_from(data, raw)
        res.update(json_gecerli=ok, getirilen=[], llm_cagri=1, adimlar=[{"adim": "cevap", "ham": raw}])
        return res

    # v2: RAG + rol
    def _v2(self, soru: str) -> dict:
        system, user = load_prompt("v2_rag_rol")
        chunks = self.retriever.search(soru, self.top_k)
        raw = self.llm.generate(system, fill(user, soru=soru, baglam=format_context(chunks))).text
        data, ok = parse_json(raw)
        res = _result_from(data, raw)
        res.update(json_gecerli=ok, getirilen=[c["madde"] for c in chunks], llm_cagri=1,
                   adimlar=[{"adim": "getirme", "maddeler": [c["madde"] for c in chunks]}, {"adim": "cevap", "ham": raw}])
        return res

    def _prompt_name(self, version: str, step: str) -> str:
        name = f"{version}_{step}"
        return name if (PROMPT_DIR / f"{name}.md").exists() else f"v3_{step}"

    # v3+: sınıflandır → getir → cevapla → doğrula
    def _chain(self, soru: str, version: str) -> dict:
        adimlar, cagri = [], 0

        # 1) Sınıflandırma ve sorgu yeniden yazma
        system, user = load_prompt(self._prompt_name(version, "siniflandirici"))
        raw = self.llm.generate(system, fill(user, soru=soru), schema=SINIFLANDIRICI_SEMA).text
        cagri += 1
        sinif, ok1 = parse_json(raw)
        sinif = sinif or {"kapsam_ici": True, "konu": "", "arama_sorgusu": soru}
        adimlar.append({"adim": "siniflandirma", **sinif})
        if not sinif.get("kapsam_ici", True):
            return {"cevap_bulundu": False, "cevap": RED_CEVABI, "maddeler": [], "alinti": "", "guven": "yuksek",
                    "json_gecerli": ok1, "getirilen": [], "llm_cagri": cagri, "adimlar": adimlar}

        # 2) Getirme: özgün soru + yönetmelik terimleriyle yazılmış sorgu
        sorgu = f"{soru} {sinif.get('arama_sorgusu', '')}"
        chunks = self.retriever.search(sorgu, self.top_k)
        baglam = format_context(chunks)
        getirilen = [c["madde"] for c in chunks]
        adimlar.append({"adim": "getirme", "sorgu": sorgu, "maddeler": getirilen})

        # 3) Cevap (rol + few-shot + JSON şeması)
        system, user = load_prompt(self._prompt_name(version, "cevap"))
        raw = self.llm.generate(system, fill(user, soru=soru, baglam=baglam), schema=CEVAP_SEMA).text
        cagri += 1
        data, ok2 = parse_json(raw)
        res = _result_from(data, raw)
        # Getirilmeyen madde numaralarını atfetmeyi engelle (uydurma atıf koruması)
        res["maddeler"] = [m for m in res["maddeler"] if m in getirilen]
        adimlar.append({"adim": "cevap", "ham": raw})

        # 4) Doğrulama (yalnızca cevap bulunduysa)
        if res["cevap_bulundu"]:
            system, user = load_prompt(self._prompt_name(version, "dogrulayici"))
            raw_v = self.llm.generate(
                system,
                fill(user, soru=soru, baglam=baglam, cevap=res["cevap"], maddeler=", ".join(res["maddeler"]) or "-"),
                schema=DOGRULAYICI_SEMA,
            ).text
            cagri += 1
            dog, _ = parse_json(raw_v)
            dog = dog or {"destekleniyor": True, "gerekce": "", "duzeltilmis_cevap": ""}
            adimlar.append({"adim": "dogrulama", **dog})
            if not dog.get("destekleniyor", True):
                if dog.get("duzeltilmis_cevap"):
                    res["cevap"] = dog["duzeltilmis_cevap"]
                    res["guven"] = "orta"
                else:
                    res.update(cevap_bulundu=False, cevap=RED_CEVABI, maddeler=[], alinti="")

        res.update(json_gecerli=ok1 and ok2, getirilen=getirilen, llm_cagri=cagri, adimlar=adimlar)
        return res
