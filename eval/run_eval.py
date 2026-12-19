"""Prompt sürümlerini test sorularıyla karşılaştırır.

Örnekler:
    python -m eval.run_eval --surumler v1 v2 v3          # Gemini ile tam değerlendirme
    python -m eval.run_eval --surumler v3 v4 --hakem     # LLM hakemli doğruluk da hesapla
    python -m eval.run_eval --sadece-getirme             # API anahtarı gerektirmez: getirme başarısı
    python -m eval.run_eval --fake                       # API anahtarı olmadan akışı dene
"""
import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from asistan.llm import get_llm  # noqa: E402
from asistan.pipeline import Asistan, parse_json  # noqa: E402
from asistan.retriever import Retriever  # noqa: E402
from asistan.textnorm import normalize  # noqa: E402

QUESTIONS = ROOT / "eval" / "questions.csv"
RESULTS = ROOT / "results"

HAKEM_SYSTEM = (
    "Bir soru-cevap sistemini değerlendiren tarafsız bir hakemsin. Sistemin cevabını referans cevapla karşılaştır. "
    "Cevap, referanstaki temel bilgiyi (sayı, oran, süre, kural) doğru veriyorsa ve onunla çelişmiyorsa doğrudur. "
    "Ek ama doğru ayrıntılar cevabı yanlış yapmaz."
)
HAKEM_SEMA = {"type": "object", "properties": {"dogru": {"type": "boolean"}, "gerekce": {"type": "string"}},
              "required": ["dogru", "gerekce"]}


def load_questions(path: Path = QUESTIONS) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _alt_found(alt: str, text: str) -> bool:
    alt = normalize(alt)
    if any(ch.isdigit() for ch in alt):
        # Sayıdan sonra rakam gelmesin; Türkçe ek gelebilir ("%70'ine" → "70ine", "1,80'in" → "1.80in")
        pattern = r"(?<![\w.])" + re.escape(alt) + r"(?!\d|[.,]\d)"
    else:
        pattern = r"(?<![\w])" + re.escape(alt)  # kelime başı; Türkçe ekler serbest
    return re.search(pattern, text) is not None


def keywords_ok(anahtar: str, cevap: str) -> bool:
    """anahtar: ';' ile ayrılmış grupların hepsi, her grupta '|' ile ayrılmış seçeneklerden biri bulunmalı."""
    text = normalize(cevap)
    return all(any(_alt_found(a, text) for a in grup.split("|")) for grup in anahtar.split(";") if grup)


def expected_maddeler(q: dict) -> set[str]:
    return {m.strip() for m in q["beklenen_madde"].split("|") if m.strip()}


def run_retrieval_only(questions: list[dict], k: int) -> None:
    r = Retriever()
    cevapli = [q for q in questions if q["tip"] == "cevapli"]
    for kk in sorted({1, 3, k, 5}):
        hit = sum(1 for q in cevapli if expected_maddeler(q) & {c["madde"] for c in r.search(q["soru"], kk)})
        print(f"Getirme başarısı (öğrenci sorusu ham hâliyle) recall@{kk}: {hit}/{len(cevapli)} = {hit / len(cevapli):.2f}")


def judge(llm, q: dict, cevap: str) -> bool | None:
    prompt = f"Soru: {q['soru']}\nReferans cevap: {q['beklenen_cevap']}\nSistemin cevabı: {cevap}"
    data, _ = parse_json(llm.generate(HAKEM_SYSTEM, prompt, schema=HAKEM_SEMA).text)
    return None if data is None else bool(data.get("dogru"))


def evaluate(asistan: Asistan, version: str, questions: list[dict], hakem_llm=None) -> tuple[dict, list[dict]]:
    rows = []
    for i, q in enumerate(questions, 1):
        try:
            res = asistan.answer(q["soru"], version)
            hata = ""
        except Exception as exc:  # bir sorudaki hata tüm koşuyu durdurmasın
            res = {"cevap_bulundu": False, "cevap": "", "maddeler": [], "getirilen": [], "json_gecerli": False,
                   "sure_sn": 0, "llm_cagri": 0, "alinti": "", "guven": ""}
            hata = str(exc)[:200]
        row = {
            "id": q["id"], "tip": q["tip"], "soru": q["soru"], "surum": version,
            "cevap_bulundu": res["cevap_bulundu"], "cevap": res["cevap"],
            "maddeler": "|".join(res["maddeler"]), "getirilen": "|".join(res.get("getirilen", [])),
            "json_gecerli": res["json_gecerli"], "sure_sn": res["sure_sn"], "llm_cagri": res["llm_cagri"], "hata": hata,
        }
        if q["tip"] == "cevapli":
            beklenen = expected_maddeler(q)
            row["anahtar_dogru"] = res["cevap_bulundu"] and keywords_ok(q["anahtar"], res["cevap"])
            row["madde_dogru"] = bool(beklenen & set(res["maddeler"]))
            row["getirme_dogru"] = bool(beklenen & set(res.get("getirilen", []))) if res.get("getirilen") else ""
            if hakem_llm is not None and res["cevap_bulundu"]:
                row["hakem_dogru"] = judge(hakem_llm, q, res["cevap"])
            elif hakem_llm is not None:
                row["hakem_dogru"] = False
        else:
            row["dogru_red"] = not res["cevap_bulundu"]
        rows.append(row)
        print(f"  [{version}] {i}/{len(questions)} {q['id']} {'HATA ' + hata if hata else ''}", flush=True)

    ozet = summarize(version, rows, hakem=hakem_llm is not None)
    return ozet, rows


def summarize(version: str, rows: list[dict], hakem: bool = False) -> dict:
    def mean(key, tip=None):
        vals = [r[key] for r in rows if (tip is None or r["tip"] == tip) and r.get(key) not in ("", None)]
        return round(sum(1 for v in vals if v) / len(vals), 3) if vals else None

    ozet = {
        "surum": version,
        "soru_sayisi": len(rows),
        "cevap_dogrulugu": mean("anahtar_dogru", "cevapli"),
        "madde_dogrulugu": mean("madde_dogru", "cevapli"),
        "getirme_basarisi": mean("getirme_dogru", "cevapli"),
        "dogru_red_orani": mean("dogru_red", "cevapsiz"),
        "json_gecerlilik": mean("json_gecerli"),
        "ort_sure_sn": round(sum(float(r["sure_sn"]) for r in rows) / len(rows), 2),
        "ort_llm_cagri": round(sum(float(r["llm_cagri"]) for r in rows) / len(rows), 2),
        "hata_sayisi": sum(1 for r in rows if r["hata"]),
    }
    if hakem:
        ozet["hakem_dogrulugu"] = mean("hakem_dogru", "cevapli")
    return ozet


def _bool(v):
    if isinstance(v, bool) or v in ("", None):
        return v
    return v == "True"


def rescore(path: Path) -> None:
    """Kayıtlı bir _ayrinti.csv dosyasını model çağırmadan güncel ölçütlerle yeniden puanlar."""
    questions = {q["id"]: q for q in load_questions()}
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    bool_keys = ["cevap_bulundu", "json_gecerli", "anahtar_dogru", "madde_dogru", "getirme_dogru", "dogru_red", "hakem_dogru"]
    for r in rows:
        for k in bool_keys:
            if k in r:
                r[k] = _bool(r[k])
        q = questions[r["id"]]
        if r["tip"] == "cevapli":
            r["anahtar_dogru"] = bool(r["cevap_bulundu"]) and keywords_ok(q["anahtar"], r["cevap"])
    model = ""
    ozet_path = Path(str(path).replace("_ayrinti.csv", "_ozet.csv"))
    if ozet_path.exists():
        with open(ozet_path, encoding="utf-8") as f:
            model = next(csv.DictReader(f), {}).get("model", "")
    ozetler = []
    for v in dict.fromkeys(r["surum"] for r in rows):
        o = summarize(v, [r for r in rows if r["surum"] == v], hakem="hakem_dogru" in rows[0])
        o["model"] = model
        ozetler.append(o)
    etiket = path.name.replace("_ayrinti.csv", "") + "_yeniden"
    write_outputs(ozetler, rows, etiket)


def write_outputs(ozetler: list[dict], all_rows: list[dict], etiket: str) -> None:
    RESULTS.mkdir(exist_ok=True)
    keys = sorted({k for r in all_rows for k in r}, key=lambda k: list(all_rows[0]).index(k) if k in all_rows[0] else 99)
    with open(RESULTS / f"{etiket}_ayrinti.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(all_rows)
    okeys = list(dict.fromkeys(k for o in ozetler for k in o))
    with open(RESULTS / f"{etiket}_ozet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=okeys)
        w.writeheader()
        w.writerows(ozetler)
    # Rapora yapıştırılabilir Markdown tablo
    md = ["| " + " | ".join(okeys) + " |", "|" + "---|" * len(okeys)]
    md += ["| " + " | ".join("" if o.get(k) is None else str(o.get(k)) for k in okeys) + " |" for o in ozetler]
    (RESULTS / f"{etiket}_ozet.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (RESULTS / "son_ozet.csv").write_text((RESULTS / f"{etiket}_ozet.csv").read_text(encoding="utf-8"), encoding="utf-8")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        metrikler = ["cevap_dogrulugu", "madde_dogrulugu", "dogru_red_orani", "json_gecerlilik"]
        fig, ax = plt.subplots(figsize=(8, 4))
        width = 0.8 / len(ozetler)
        for i, o in enumerate(ozetler):
            vals = [o.get(m) or 0 for m in metrikler]
            ax.bar([x + i * width for x in range(len(metrikler))], vals, width, label=o["surum"])
        ax.set_xticks([x + width * (len(ozetler) - 1) / 2 for x in range(len(metrikler))])
        ax.set_xticklabels(["Cevap doğruluğu", "Madde doğruluğu", "Doğru red", "JSON geçerliliği"])
        ax.set_ylim(0, 1.05)
        ax.legend()
        ax.set_title("Prompt sürümlerinin karşılaştırması")
        fig.tight_layout()
        fig.savefig(RESULTS / f"{etiket}_grafik.png", dpi=150)
    except ImportError:
        pass
    print(f"\nSonuçlar results/ klasörüne yazıldı ({etiket}_*).")
    print((RESULTS / f"{etiket}_ozet.md").read_text(encoding="utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--surumler", nargs="+", default=["v1", "v2", "v3"])
    ap.add_argument("--k", type=int, default=4, help="getirilecek madde sayısı")
    ap.add_argument("--limit", type=int, default=0, help="yalnızca ilk N soru (hızlı deneme)")
    ap.add_argument("--hakem", action="store_true", help="LLM hakemli doğruluk da hesapla")
    ap.add_argument("--sadece-getirme", action="store_true", help="LLM olmadan yalnızca getirme başarısı")
    ap.add_argument("--fake", action="store_true", help="API anahtarı olmadan sahte modelle çalıştır")
    ap.add_argument("--yeniden-puanla", metavar="AYRINTI_CSV",
                    help="kayıtlı bir _ayrinti.csv dosyasını model çağırmadan yeniden puanla")
    args = ap.parse_args()

    if args.yeniden_puanla:
        rescore(Path(args.yeniden_puanla))
        return

    questions = load_questions()
    if args.limit:
        questions = questions[: args.limit]
    if args.sadece_getirme:
        run_retrieval_only(questions, args.k)
        return

    llm = get_llm("fake" if args.fake else None)
    asistan = Asistan(llm, top_k=args.k)
    hakem = llm if args.hakem else None
    ozetler, all_rows = [], []
    for v in args.surumler:
        print(f"\n== {v} ==")
        ozet, rows = evaluate(asistan, v, questions, hakem)
        ozet["model"] = getattr(llm, "model", "")
        ozetler.append(ozet)
        all_rows.extend(rows)
    etiket = time.strftime("%Y%m%d_%H%M") + ("_fake" if args.fake else "")
    write_outputs(ozetler, all_rows, etiket)


if __name__ == "__main__":
    main()
