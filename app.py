"""İÜC Yönetmelik Asistanı – Streamlit arayüzü.

Çalıştırma:  streamlit run app.py
"""
import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from asistan.llm import get_llm
from asistan.pipeline import Asistan
from asistan.retriever import Retriever

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

SURUM_ACIKLAMA = {
    "v3": "v3 – Zincir: sınıflandır → getir → cevapla (few-shot + JSON şeması) → doğrula",
    "v2": "v2 – RAG + rol: ilgili maddeler bağlam olarak verilir",
    "v1": "v1 – Zero-shot: yönetmelik verilmez (karşılaştırma için)",
}

st.set_page_config(page_title="İÜC Yönetmelik Asistanı", page_icon="📘", layout="wide")

# Streamlit Cloud'da ayarlar "Secrets" bölümünden gelir; ortam değişkeni yoksa oradan al.
try:
    for _k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_MODEL", "LLM_MIN_INTERVAL", "LLM_PROVIDER"):
        if _k in st.secrets and not os.environ.get(_k):
            os.environ[_k] = str(st.secrets[_k])
except Exception:  # secrets.toml yoksa sorun değil
    pass


@st.cache_resource
def retriever() -> Retriever:
    return Retriever()


def ek_surumler() -> list[str]:
    """prompts/ altında v4_, v5_ ... dosyası olan optimize sürümleri bul."""
    surumler = set()
    for p in (ROOT / "prompts").glob("v*_*.md"):
        s = p.name.split("_")[0]
        if s not in ("v1", "v2", "v3"):
            surumler.add(s)
    return sorted(surumler, key=lambda s: int(s[1:]), reverse=True)


# ---------------- Kenar çubuğu ----------------
with st.sidebar:
    st.header("Ayarlar")
    secenekler = ek_surumler() + ["v3", "v2", "v1"]
    surum = st.selectbox("Prompt sürümü", secenekler, index=secenekler.index("v3"),
                         format_func=lambda s: SURUM_ACIKLAMA.get(s, f"{s} – optimize edilmiş zincir"))
    top_k = st.slider("Getirilecek madde sayısı (k)", 2, 8, 4)

    sahte = os.environ.get("LLM_PROVIDER", "").lower() == "fake"
    anahtar = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not sahte and not anahtar:
        anahtar = st.text_input("Gemini API anahtarı", type="password",
                                help="Google AI Studio'dan alınır. Anahtar yalnızca bu oturumda kullanılır.")
    if sahte:
        st.info("Sahte model (LLM_PROVIDER=fake) açık: cevaplar gerçek değil, yalnızca arayüzü denemek için.")

    if st.button("Sohbeti temizle"):
        st.session_state.mesajlar = []
    st.caption("Kaynak: İÜC Önlisans ve Lisans Eğitim-Öğretim Yönetmeliği (RG 20.08.2018, 30515). "
               "Bu asistan resmî görüş vermez; önemli kararlarda Öğrenci İşleri'ne danışın.")


def asistan_olustur() -> Asistan | None:
    try:
        llm = get_llm("fake") if sahte else get_llm("gemini", api_key=anahtar)
    except Exception as e:  # anahtar yoksa ya da paket eksikse
        st.warning(f"Model başlatılamadı: {e}")
        return None
    return Asistan(llm, retriever(), top_k=top_k)


def cevabi_goster(sonuc: dict) -> None:
    st.markdown(sonuc["cevap"])
    if sonuc.get("maddeler"):
        st.markdown("**Dayanak:** " + ", ".join(f"Madde {m}" for m in sonuc["maddeler"]))
    if sonuc.get("alinti"):
        st.markdown(f"> {sonuc['alinti']}")
    st.caption(f"Sürüm {sonuc.get('surum')} · güven: {sonuc.get('guven', '-')} · "
               f"{sonuc.get('llm_cagri', 0)} model çağrısı · {sonuc.get('sure_sn', 0)} sn")

    chunks = {c["madde"]: c for c in retriever().chunks}
    if sonuc.get("getirilen"):
        with st.expander("Getirilen yönetmelik maddeleri"):
            for m in sonuc["getirilen"]:
                c = chunks.get(m)
                if c:
                    st.markdown(f"**Madde {m} – {c['baslik']}**")
                    st.text(c["metin"])
    with st.expander("Ara adımlar (prompt zinciri)"):
        for adim in sonuc.get("adimlar", []):
            st.json(adim, expanded=False)
    with st.expander("Ham JSON çıktısı"):
        st.code(json.dumps({k: v for k, v in sonuc.items() if k != "adimlar"}, ensure_ascii=False, indent=2),
                language="json")


sekme_sohbet, sekme_test, sekme_hakkinda = st.tabs(["Soru sor", "Test sonuçları", "Hakkında"])

# ---------------- Sohbet ----------------
with sekme_sohbet:
    st.title("📘 İÜC Yönetmelik Asistanı")
    st.write("Devamsızlık, bütünleme, not ortalaması, kayıt dondurma gibi konularda yönetmeliğe "
             "dayalı, madde numaralı cevap alın.")

    if "mesajlar" not in st.session_state:
        st.session_state.mesajlar = []

    ornekler = ["Devamsızlık sınırı yüzde kaç?", "Bütünlemeye kimler girebilir?",
                "Mezun olmak için ortalamam kaç olmalı?", "Yemekhane saat kaçta açılıyor?"]
    cols = st.columns(len(ornekler))
    secilen = None
    for col, o in zip(cols, ornekler):
        if col.button(o, width="stretch"):
            secilen = o

    for m in st.session_state.mesajlar:
        with st.chat_message(m["rol"]):
            if m["rol"] == "user":
                st.markdown(m["icerik"])
            else:
                cevabi_goster(m["icerik"])

    soru = st.chat_input("Sorunuzu yazın…") or secilen
    if soru:
        st.session_state.mesajlar.append({"rol": "user", "icerik": soru})
        with st.chat_message("user"):
            st.markdown(soru)
        asistan = asistan_olustur()
        if asistan:
            with st.chat_message("assistant"):
                with st.spinner("Yönetmelik inceleniyor…"):
                    try:
                        sonuc = asistan.answer(soru, surum)
                    except Exception as e:
                        st.error(f"Model çağrısı başarısız oldu: {e}")
                        sonuc = None
                if sonuc:
                    cevabi_goster(sonuc)
                    st.session_state.mesajlar.append({"rol": "assistant", "icerik": sonuc})

# ---------------- Test sonuçları ----------------
with sekme_test:
    st.header("Test sonuçları")
    ozet = RESULTS / "son_ozet.csv"
    if not ozet.exists():
        st.info("Henüz test çalıştırılmadı. Komut: `python -m eval.run_eval`")
    else:
        df = pd.read_csv(ozet)
        st.dataframe(df, width="stretch", hide_index=True)
        olcutler = [c for c in ["cevap_dogrulugu", "madde_dogrulugu", "getirme_basarisi", "dogru_red_orani",
                                "json_gecerlilik"] if c in df.columns]
        if olcutler:
            st.bar_chart(df.set_index("surum")[olcutler])
        grafikler = sorted(RESULTS.glob("*_grafik.png"))
        if grafikler:
            st.image(str(grafikler[-1]), caption=grafikler[-1].name)
        ayrinti = sorted(RESULTS.glob("*_ayrinti.csv"))
        if ayrinti:
            with st.expander("Soru bazında ayrıntı"):
                st.dataframe(pd.read_csv(ayrinti[-1]), width="stretch", hide_index=True)

# ---------------- Hakkında ----------------
with sekme_hakkinda:
    st.header("Nasıl çalışır?")
    st.markdown("""
- **Getirme (RAG):** Yönetmelik maddelere bölünür, soruya en ilgili maddeler BM25 ile bulunur.
- **Prompt zinciri (v3):** 1) Soru kapsam içinde mi, yönetmelik terimleriyle nasıl aranmalı?
  2) İlgili maddeler getirilir. 3) Rol + few-shot örnekler + JSON şemasıyla cevap üretilir.
  4) Ayrı bir doğrulayıcı prompt cevabın maddelerce desteklendiğini kontrol eder.
- **Kullanılan teknikler:** zero-shot (v1), rol verme, RAG, few-shot, yapılandırılmış çıktı (JSON şeması),
  prompt zincirleme, öz-doğrulama.
- Yönetmelikte olmayan sorularda asistan tahmin yürütmez, bulamadığını söyler.
""")
