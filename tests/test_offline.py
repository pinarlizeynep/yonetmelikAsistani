"""API anahtarı gerektirmeyen uçtan uca testler (sahte model ile).

Çalıştırma:  python -m pytest -q
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from asistan.llm import FakeLLM  # noqa: E402
from asistan.pipeline import RED_CEVABI, Asistan, load_prompt, parse_json  # noqa: E402
from asistan.retriever import Retriever  # noqa: E402
from asistan.textnorm import normalize, tokenize  # noqa: E402


def test_turkce_normalizasyon():
    assert normalize("DEVAMSIZLIK %70") == "devamsızlık % 70"
    assert "ilişi" in tokenize("İlişik kesme")


def test_maddeler_bolundu():
    chunks = Retriever().chunks
    assert len(chunks) == 44
    assert {c["madde"] for c in chunks} >= {"1", "19", "24", "43", "Geçici 1"}


def test_getirme_devam_maddesi():
    r = Retriever()
    maddeler = [c["madde"] for c in r.search("derslere devam zorunluluğu yüzde 70", 4)]
    assert "19" in maddeler


def test_promptlar_yuklenir():
    for ad in ["v1_zero_shot", "v2_rag_rol", "v3_siniflandirici", "v3_cevap", "v3_dogrulayici"]:
        system, user = load_prompt(ad)
        assert system and "{soru}" in user


def test_json_ayristirma():
    data, ok = parse_json('```json\n{"a": 1}\n```')
    assert data == {"a": 1}
    data, ok = parse_json("cevap şu: {\"a\": 2}")
    assert data == {"a": 2} and ok is False


def test_tum_surumler_calisir():
    a = Asistan(FakeLLM(), Retriever(), top_k=4)
    for surum in ["v1", "v2", "v3"]:
        sonuc = a.answer("Bütünleme sınavına kimler girebilir?", surum)
        for alan in ["cevap", "maddeler", "getirilen", "llm_cagri", "json_gecerli"]:
            assert alan in sonuc
    sonuc = a.answer("Bütünleme sınavına kimler girebilir?", "v3")
    assert sonuc["llm_cagri"] == 3
    assert set(sonuc["maddeler"]) <= set(sonuc["getirilen"])


def test_kapsam_disi_red():
    """Sınıflandırıcı 'kapsam dışı' derse zincir getirme yapmadan red cevabı döner."""
    import json
    from asistan.llm import LLMResponse

    class KapsamDisiLLM(FakeLLM):
        def generate(self, system, prompt, schema=None, temperature=0.0):
            if schema and "kapsam_ici" in schema.get("properties", {}):
                return LLMResponse(json.dumps({"kapsam_ici": False, "konu": "yemekhane", "arama_sorgusu": ""}), 0.0)
            return super().generate(system, prompt, schema, temperature)

    sonuc = Asistan(KapsamDisiLLM(), Retriever()).answer("Yemekhane saat kaçta açılıyor?", "v3")
    assert sonuc["cevap_bulundu"] is False
    assert sonuc["cevap"] == RED_CEVABI
    assert sonuc["llm_cagri"] == 1 and sonuc["getirilen"] == []


def test_anahtar_eslesme_turkce_ek():
    """Sayıdan sonra gelen Türkçe ek eşleşmeyi bozmasın, başka bir sayıya da eşleşmesin."""
    from eval.run_eval import keywords_ok

    assert keywords_ok("70", "Teorik derslerin en az %70'ine devam etmek zorundasınız.")
    assert keywords_ok("1.80|1.8", "AGNO'nuz 1,80'in altında kalırsa")
    assert keywords_ok("50;70", "Katkısı en az %50, en fazla %70'tir.")
    assert not keywords_ok("70", "En az %700 devam")
    assert not keywords_ok("40", "En az 140 puan")
    assert keywords_ok("ff;dd|dc", "FF, DD ve DC alan öğrenciler girebilir.")


def test_v4_promptlari_yuklenir_ve_calisir():
    for ad in ["v4_siniflandirici", "v4_cevap", "v4_dogrulayici"]:
        system, user = load_prompt(ad)
        assert system and "{soru}" in user
    sonuc = Asistan(FakeLLM(), Retriever()).answer("Büte kimler girebilir?", "v4")
    assert sonuc["surum"] == "v4" and sonuc["llm_cagri"] == 3
