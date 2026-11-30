import re
import requests
from urllib.parse import quote

HEADERS = {"User-Agent": "Mozilla/5.0 (sut-haber-takip)"}


def google_news(sorgu, dil="tr"):
    """Google Haberler üzerinden arama tabanlı RSS adresi üretir."""
    q = quote(sorgu)
    if dil == "tr":
        return f"https://news.google.com/rss/search?q={q}&hl=tr&gl=TR&ceid=TR:tr"
    return f"https://news.google.com/rss/search?q={q}&hl=en&gl=US&ceid=US:en"


# kind: haber | resmi | youtube | rss   (panelden de eklenip çıkarılabilir)
VARSAYILAN_KAYNAKLAR = [
    {"name": "Mevzuat (TR)", "kind": "haber",
     "url": google_news("su ürünleri yönetmelik OR tebliğ OR kanun")},
    {"name": "Av yasakları ve ruhsat (TR)", "kind": "haber",
     "url": google_news("balıkçılık av yasakları OR tebliğ OR av ruhsatı")},
    {"name": "Sektör ve ihracat (TR)", "kind": "haber",
     "url": google_news("su ürünleri ihracat OR yetiştiricilik OR levrek OR çipura OR somon")},
    {"name": "Resmi Gazete (su ürünleri)", "kind": "resmi",
     "url": google_news("site:resmigazete.gov.tr su ürünleri OR balıkçılık")},
    {"name": "Tarım ve Orman Bakanlığı", "kind": "resmi",
     "url": google_news("site:tarimorman.gov.tr su ürünleri OR balıkçılık OR akuakültür")},
    {"name": "Aquaculture regulation (EN)", "kind": "haber",
     "url": google_news("aquaculture OR fisheries regulation OR policy", "en")},
    {"name": "Fisheries management (EN)", "kind": "haber",
     "url": google_news("fisheries management new rules", "en")},
    {"name": "FAO fisheries (EN)", "kind": "resmi",
     "url": google_news("site:fao.org fisheries OR aquaculture", "en")},
]


def youtube_rss_bul(girdi):
    """Kanal adresi (@kullanici, /channel/UC..., video linki) veya kanal kimliğinden RSS adresi üretir.
    Bulamazsa None döner."""
    girdi = (girdi or "").strip()
    if not girdi:
        return None
    if re.fullmatch(r"UC[\w-]{22}", girdi):
        cid = girdi
    else:
        m = (re.search(r"channel_id=(UC[\w-]{22})", girdi)
             or re.search(r"/channel/(UC[\w-]{22})", girdi))
        if m:
            cid = m.group(1)
        else:
            if not girdi.startswith("http"):
                girdi = "https://www.youtube.com/" + girdi.lstrip("/")
            from urllib.parse import urlparse
            if (urlparse(girdi).hostname or "") not in ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"):
                return None          # sunucunun başka sitelere istek atmasını önler
            r = requests.get(girdi, headers=HEADERS, timeout=20)
            m = (re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', r.text)
                 or re.search(r"channel_id=(UC[\w-]{22})", r.text))
            if not m:
                return None
            cid = m.group(1)
    return f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
