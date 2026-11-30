"""X (Twitter) API v2 bağlantısı. Kullanım başına ücretlidir: okunan her gönderi yaklaşık 0,005 dolar.
Bütçe sınırı: .env içinde X_AYLIK_LIMIT_USD (varsayılan 5)."""
import os
import re
import requests
from datetime import date
from dotenv import load_dotenv

from db import get_conn

API = "https://api.x.com/2"
POST_UCRET = 0.005       # okunan her gönderi
KULLANICI_UCRET = 0.010  # okunan her kullanıcı kaydı


class XHata(Exception):
    pass


def anahtar_var():
    load_dotenv(override=True)
    return bool(os.getenv("X_BEARER_TOKEN"))


def aylik_limit():
    try:
        return float(os.getenv("X_AYLIK_LIMIT_USD") or "5")
    except ValueError:
        return 5.0


def _ay():
    return date.today().strftime("%Y-%m")


def aylik_harcama():
    with get_conn() as c:
        r = c.execute("SELECT harcama FROM x_kullanim WHERE ay=?", (_ay(),)).fetchone()
    return float(r[0]) if r else 0.0


def _harca(tutar):
    with get_conn() as c:
        c.execute("INSERT INTO x_kullanim (ay, harcama) VALUES (?, ?) "
                  "ON CONFLICT(ay) DO UPDATE SET harcama = harcama + ?", (_ay(), tutar, tutar))


def _hata(r):
    try:
        j = r.json()
        ayrinti = (j.get("detail") or j.get("title") or j.get("error") or "")[:140]
    except Exception:
        ayrinti = ""
    if r.status_code == 401:
        return "X Bearer Token geçersiz. .env dosyasındaki X_BEARER_TOKEN satırını kontrol edin."
    if r.status_code == 402:
        return "X API krediniz bitmiş. developer.x.com üzerinden kredi yükleyin."
    if r.status_code == 403:
        return f"X bu isteğe izin vermedi (kredi yüklü mü, anahtar doğru uygulamaya mı ait?). {ayrinti}"
    if r.status_code == 429:
        return "X istek sınırına takıldı. Biraz sonra tekrar deneyin."
    return f"X hata verdi ({r.status_code}). {ayrinti}"


def _get(yol, params):
    load_dotenv(override=True)
    token = os.getenv("X_BEARER_TOKEN")
    if not token:
        raise XHata("X_BEARER_TOKEN bulunamadı. .env dosyasına ekleyip kaydedin.")
    if aylik_harcama() >= aylik_limit():
        raise XHata(f"Aylık X bütçe sınırına (${aylik_limit():.2f}) ulaşıldı. Sınırı .env dosyasındaki "
                    "X_AYLIK_LIMIT_USD ile artırabilir ya da gelecek ayı bekleyebilirsiniz.")
    try:
        r = requests.get(API + yol, params=params, headers={"Authorization": f"Bearer {token}"}, timeout=25)
    except requests.RequestException as e:
        raise XHata(f"X'e ulaşılamadı: {str(e)[:120]}")
    if r.status_code != 200:
        raise XHata(_hata(r))
    return r.json()


def _kisalt(metin, n=140):
    metin = re.sub(r"\s+", " ", metin or "").strip()
    return metin if len(metin) <= n else metin[:n - 1].rstrip() + "…"


def baglanti_testi():
    """(basarili_mi, mesaj). Yaklaşık 0,01 dolar harcar."""
    try:
        j = _get("/users/by/username/X", {})
        _harca(KULLANICI_UCRET)
        return True, "Bağlantı çalışıyor (test yaklaşık $0,01 harcadı)." if j.get("data") else "Yanıt boş geldi."
    except XHata as e:
        return False, str(e)


def cek(kaynak, azami=20):
    """kaynak['url'] biçimi: 'x:hesap:kullaniciadi' veya 'x:ara:sorgu'.
    (haber_listesi, son_gonderi_id, extra) döner. Yalnızca son taramadan sonraki gönderileri okur."""
    tur, _, deger = kaynak["url"][2:].partition(":")
    deger = deger.strip().lstrip("@")
    since = kaynak.get("last_id") or None
    extra = kaynak.get("extra")
    items, ids = [], []

    if tur == "hesap":
        if not extra:
            j = _get(f"/users/by/username/{deger}", {})
            _harca(KULLANICI_UCRET)
            if not j.get("data"):
                raise XHata(f"X hesabı bulunamadı: @{deger}")
            extra = j["data"]["id"]
        params = {"max_results": max(5, min(100, azami)), "exclude": "retweets,replies",
                  "tweet.fields": "created_at,lang"}
        if since:
            params["since_id"] = since
        j = _get(f"/users/{extra}/tweets", params)
        veri = j.get("data", [])
        _harca(len(veri) * POST_UCRET)
        for t in veri:
            ids.append(int(t["id"]))
            items.append({"url": f"https://x.com/{deger}/status/{t['id']}",
                          "title": f"@{deger}: {_kisalt(t['text'])}",
                          "source": kaynak["name"], "published": t.get("created_at", ""),
                          "pub_date": (t.get("created_at") or "")[:10] or date.today().isoformat(),
                          "summary": t["text"]})
    elif tur == "ara":
        params = {"query": f"({deger}) -is:retweet -is:reply", "max_results": max(10, min(100, azami)),
                  "tweet.fields": "created_at,lang"}
        if since:
            params["since_id"] = since
        j = _get("/tweets/search/recent", params)
        veri = j.get("data", [])
        _harca(len(veri) * POST_UCRET)
        for t in veri:
            ids.append(int(t["id"]))
            items.append({"url": f"https://x.com/i/status/{t['id']}",
                          "title": _kisalt(t["text"]),
                          "source": kaynak["name"], "published": t.get("created_at", ""),
                          "pub_date": (t.get("created_at") or "")[:10] or date.today().isoformat(),
                          "summary": t["text"]})
    else:
        raise XHata("Tanınmayan X kaynağı türü.")
    son = str(max(ids)) if ids else since
    return items, son, extra
