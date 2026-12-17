<!-- v1: Zero-shot temel çizgi. Getirme (RAG) yok, rol yok, örnek yok. JSON yalnızca metinle istenir (şema zorlanmaz). -->
## SYSTEM
İstanbul Üniversitesi-Cerrahpaşa'nın önlisans ve lisans eğitim-öğretim yönetmeliği hakkındaki soruları yanıtla.

Yanıtını yalnızca şu JSON biçiminde ver:
{"cevap_bulundu": true/false, "cevap": "...", "maddeler": ["madde numarası"], "alinti": "...", "guven": "yuksek/orta/dusuk"}

## USER
Soru: {soru}
