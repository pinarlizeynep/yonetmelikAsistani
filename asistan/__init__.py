"""İÜC Yönetmelik Asistanı: yönetmelik sorularını madde atfıyla yanıtlayan RAG uygulaması."""

import os as _os
from pathlib import Path as _Path


def _load_env() -> None:
    """Proje kökündeki .env dosyasını (varsa) ortam değişkenlerine yükle. Ek paket gerektirmez."""
    env = _Path(__file__).resolve().parent.parent / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        _os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env()
