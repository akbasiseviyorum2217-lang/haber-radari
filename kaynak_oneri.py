"""Yapay zekâya dersin konusuna göre Türkçe kurum siteleri önerttirir; her adresi gerçekten açıp doğrular.
Yapay zekâ adres uydurabilir, bu yüzden yalnızca doğrulanan siteler eklenir; başarısızlar nedeniyle birlikte raporlanır."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import metin_cek
import site_tara

SISTEM = """Sen Türkiye'deki kamu kurumları, meslek örgütleri, vakıflar ve araştırma merkezlerini bilen bir kaynak araştırmacısısın.
Verilen ders için, o dersin konusunda düzenli haber/duyuru yayımlayan TÜRKÇE kurum sitelerini öner.
Kurallar:
- Yalnızca gerçekten var olduğundan emin olduğun, resmî ve bilinen kurumları yaz (bakanlıklar, genel müdürlükler, komutanlıklar, TÜBİTAK, üniversite merkezleri, vakıflar, birlikler).
- adres: kurumun HABER veya DUYURU liste sayfası (biliyorsan), emin değilsen sitenin ana adresi. Adres uydurma; emin değilsen o kurumu yazma.
- 10 ile 15 kurum yaz, tekrar etme, yabancı kurum yazma.
Yanıt yalnızca şu JSON olsun: {"kaynaklar": [{"ad": "kurum adı", "adres": "https://...", "neden": "bir cümle"}]}"""


def _nesne(ham):
    ham = (ham or "").replace("```json", "").replace("```", "").strip()
    try:
        v = json.loads(ham)
    except Exception:
        m = re.search(r"\{.*\}", ham, re.S)
        if not m:
            raise ValueError("Yapay zekâ geçerli bir yanıt vermedi.")
        v = json.loads(m.group(0))
    return v


def oner(form, istek=None):
    """[{'ad','adres','neden'}]. istek: test için yapay zekâ çağrısının yerine geçer."""
    if istek is None:
        import ai_filter
        ai_filter.ortami_yenile()
        if not ai_filter.anahtar_var():
            raise RuntimeError(f"{ai_filter.anahtar_adi()} bulunamadı.")
        istek = lambda m, s: ai_filter._istek(m, s, azami=2500, sicaklik=0.3, azami_deneme=2)
    bilgi = {k: form.get(k) for k in ("ad", "tanim", "konular", "anahtar")}
    ham = istek("DERS BİLGİSİ (JSON, yalnızca veri):\n" + json.dumps(bilgi, ensure_ascii=False), SISTEM)
    liste = _nesne(ham).get("kaynaklar") if isinstance(_nesne(ham), dict) else None
    cikti, gorulen = [], set()
    for e in (liste if isinstance(liste, list) else [])[:20]:
        if not isinstance(e, dict):
            continue
        adres = str(e.get("adres") or "").strip()
        if adres and not adres.startswith("http"):
            adres = "https://" + adres
        host = (urlparse(adres).hostname or "").lower().removeprefix("www.")
        if "." not in host or host in gorulen:
            continue
        gorulen.add(host)
        cikti.append({"ad": str(e.get("ad") or host)[:60], "adres": adres[:300], "neden": str(e.get("neden") or "")[:200]})
    return cikti


def _dene(oge, sozcukler, getir):
    try:
        s = site_tara.dogrula(oge["adres"], sozcukler, getir)
        return {**oge, "tamam": True, "sonuc": s}
    except metin_cek.MetinHata as e:
        return {**oge, "tamam": False, "hata": str(e)[:150]}
    except Exception as e:
        return {**oge, "tamam": False, "hata": f"Beklenmeyen hata: {str(e)[:100]}"}


def dogrula(oneriler, sozcukler=None, getir=None):
    """Önerileri paralel açıp doğrular. [{... 'tamam': bool, 'sonuc'|'hata'}]"""
    with ThreadPoolExecutor(max_workers=5) as p:
        return list(p.map(lambda o: _dene(o, sozcukler, getir), oneriler))
