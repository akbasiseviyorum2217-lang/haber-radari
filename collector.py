from urllib.parse import urlparse

import feedparser
import requests

import metin_cek
from db import add_many_if_new, kaynaklari_getir, kaynak_x_guncelle, tarih_iso
from sources import HEADERS

# Bu sunuculara doğrudan gidilir. Başka her adres (öğretmenlerin eklediği RSS adresleri dahil) sunucuyu
# yerel ağa yönlendirmesin diye metin_cek içindeki güvenli indirme ile açılır.
GUVENILIR_SUNUCULAR = {"news.google.com", "www.youtube.com", "youtube.com"}


def _rss_adaylari(k):
    if (urlparse(k["url"]).hostname or "") in GUVENILIR_SUNUCULAR:
        r = requests.get(k["url"], headers=HEADERS, timeout=20)
        r.raise_for_status()
        icerik = r.content
    else:
        try:
            icerik, _, _ = metin_cek.getir(k["url"])
        except metin_cek.MetinHata as e:
            raise RuntimeError(str(e))
    feed = feedparser.parse(icerik)
    adaylar = []
    for e in feed.entries:
        yayin = e.get("published", "") or e.get("updated", "")
        adaylar.append({
            "url": e.get("link", ""),
            "title": e.get("title", "").strip(),
            "source": k["name"],
            "published": yayin,
            "pub_date": tarih_iso(yayin),
            "summary": e.get("summary", "") or "",
            "konu": k.get("konu") or "",
        })
    return adaylar


def _site_adaylari(k):
    import json
    import site_tara
    try:
        ayar = json.loads(k.get("extra") or "{}")
    except Exception:
        ayar = {}
    try:
        ogeler, _, _ = site_tara.cek(k["url"])
    except metin_cek.MetinHata as e:
        raise RuntimeError(str(e))
    ogeler = site_tara.filtrele(ogeler, ayar.get("filtre"))
    return [{"url": o["url"], "title": o["title"], "source": k["name"],
             "published": o.get("published", ""), "pub_date": tarih_iso(o.get("published", "")),
             "summary": o.get("summary", ""), "konu": k.get("konu") or ""} for o in ogeler]


def collect(konu=None):
    """Aktif kaynakları tarar (konu verilirse yalnızca o dersin kaynaklarını). (yeni_icerikler, kaynak_raporu) döner."""
    yeni, rapor = [], []
    for k in kaynaklari_getir(sadece_aktif=True, konu=konu):
        satir = {"kaynak": k["name"], "taranan": 0, "yeni": 0, "hata": None}
        try:
            if k["kind"] == "x":
                import x_kaynak
                adaylar, son, extra = x_kaynak.cek(k)
                for a in adaylar:
                    a["konu"] = k.get("konu") or ""
                kaynak_x_guncelle(k["id"], son, extra)
            elif k["kind"] == "site":
                adaylar = _site_adaylari(k)
            else:
                adaylar = _rss_adaylari(k)
            satir["taranan"] = len(adaylar)
            eklenen = add_many_if_new(adaylar)
            gorulen = set()
            for item in adaylar:
                if item["url"] in eklenen and item["url"] not in gorulen:
                    gorulen.add(item["url"])
                    yeni.append(item)
                    satir["yeni"] += 1
        except Exception as ex:
            satir["hata"] = str(ex)[:160]
        rapor.append(satir)
    return yeni, rapor
