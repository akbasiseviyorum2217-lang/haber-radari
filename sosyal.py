"""Facebook / Instagram video bağlantılarını Brave Search API üzerinden bulur.

Meta herkese açık içerikte anahtar kelime araması sunmaz ve sayfalarını taramak kullanım koşullarına aykırıdır.
Bu yüzden yalnızca arama motorunun zaten dizinlediği başlık, kısa açıklama ve bağlantı alınır; sayfaların
içeriği çekilmez. Sonuçlar video arşivine kaydedilir (video kimliği = bağlantının kendisi)."""
import html
import os
import re
import time
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

load_dotenv()

ADRES = "https://api.search.brave.com/res/v1/web/search"

# platform -> (etiket, kabul edilen alan adları, arama kalıpları, kabul edilen yol kalıpları)
PLATFORMLAR = {
    "facebook": ("Facebook", {"facebook.com", "www.facebook.com", "m.facebook.com", "fb.watch", "web.facebook.com"},
                 ["site:facebook.com/watch", "site:facebook.com/reel", "site:facebook.com videos"],
                 re.compile(r"/(watch|reel|reels|videos|share/(v|r))/|/watch/?\?|^/[^/]+/videos/|^/[^/]+$", re.I)),
    "instagram": ("Instagram", {"instagram.com", "www.instagram.com"},
                  ["site:instagram.com/reel", "site:instagram.com/p"],
                  re.compile(r"/(reel|reels|p|tv)/", re.I)),
}


class SosyalHata(Exception):
    pass


def anahtar_var():
    load_dotenv(override=True)
    return bool(os.getenv("BRAVE_API_KEY"))


def _temizle(s, n=300):
    s = re.sub(r"<[^>]+>", "", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()[:n]


def adres_uygun_mu(url, platform):
    """Yalnızca ilgili platformun video/reel bağlantıları kabul edilir."""
    try:
        u = urlparse(url)
    except Exception:
        return False
    etiket, sunucular, _, yol = PLATFORMLAR[platform]
    if u.scheme not in ("http", "https") or (u.hostname or "").lower() not in sunucular:
        return False
    if platform == "facebook" and (u.hostname or "").lower() == "fb.watch":
        return True
    # kök sayfa ve profil sayfaları video değildir
    p = u.path or "/"
    if platform == "facebook":
        return bool(re.search(r"/(watch|reel|reels|videos)(/|$)|/share/(v|r)/", p, re.I))
    return bool(yol.search(p))


def _tarih(r):
    s = (r.get("page_age") or "")[:10]
    return s if re.match(r"\d{4}-\d{2}-\d{2}$", s) else _temizle(r.get("age"), 40)


def ara(ifade, platform, adet=20, yeni_mi=None, dil="tr"):
    """[{video_id (=bağlantı), title, channel (=platform), published, views, duration, description}, ...]
    yeni_mi: None | 'pd' | 'pw' | 'pm' | 'py' (Brave tazelik süzgeci)."""
    load_dotenv(override=True)
    anahtar = os.getenv("BRAVE_API_KEY")
    if not anahtar:
        raise SosyalHata("BRAVE_API_KEY bulunamadı.")
    etiket, _, kaliplar, _ = PLATFORMLAR[platform]
    bulunan, goruldu = [], set()
    for kalip in kaliplar:
        if len(bulunan) >= adet:
            break
        params = {"q": f"{kalip} {ifade}", "count": 20, "search_lang": dil, "safesearch": "moderate"}
        if dil == "tr":
            params["country"] = "TR"
        if yeni_mi:
            params["freshness"] = yeni_mi
        try:
            r = requests.get(ADRES, params=params, timeout=20,
                             headers={"X-Subscription-Token": anahtar, "Accept": "application/json"})
        except requests.RequestException:
            raise SosyalHata("Brave Search'e ulaşılamadı. İnternet bağlantınızı kontrol edin.")
        if r.status_code in (401, 403):
            raise SosyalHata("Brave anahtarı geçersiz ya da yetkisiz. BRAVE_API_KEY değerini kontrol edin.")
        if r.status_code == 429:
            raise SosyalHata("Brave Search kotası doldu (ücretsiz planda saniyede 1 istek ve aylık sınır var). "
                             "Biraz sonra yeniden deneyin.")
        if r.status_code != 200:
            raise SosyalHata(f"Brave Search hata verdi (kod {r.status_code}).")
        try:
            sonuclar = (r.json().get("web") or {}).get("results") or []
        except ValueError:
            raise SosyalHata("Brave Search geçersiz yanıt verdi.")
        for s in sonuclar:
            url = (s.get("url") or "").split("#")[0]
            if url in goruldu or not adres_uygun_mu(url, platform):
                continue
            goruldu.add(url)
            bulunan.append({"video_id": url, "title": _temizle(s.get("title"), 200) or url,
                            "channel": etiket, "published": _tarih(s), "views": None, "duration": "",
                            "description": _temizle(s.get("description"))})
        time.sleep(1.1)            # ücretsiz plan: saniyede 1 istek
    return bulunan[:adet]


def sosyal_mi(video_id):
    return str(video_id or "").startswith(("http://", "https://"))


def platform_adi(video_id):
    h = (urlparse(video_id).hostname or "").lower()
    return "Instagram" if "instagram" in h else "Facebook"
