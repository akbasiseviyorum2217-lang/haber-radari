"""YouTube Data API v3 ile geçmişe dönük video arama."""
import os
import re
import requests
from dotenv import load_dotenv

load_dotenv()

ARAMA_URL = "https://www.googleapis.com/youtube/v3/search"
DETAY_URL = "https://www.googleapis.com/youtube/v3/videos"

# Ders bazlı hazır aramalar konular.py içinde tanımlıdır. (etiket, arama ifadesi, dil)
def hazir_konular(konu):
    import konular
    return konular.al(konu)["video_konulari"]


SIRALAMA = {"Alaka düzeyi": "relevance", "İzlenme": "viewCount", "Tarih": "date"}


class YouTubeHata(Exception):
    pass


def anahtar_var():
    load_dotenv(override=True)
    return bool(os.getenv("YOUTUBE_API_KEY"))


def _hata(r):
    try:
        e = r.json()["error"]
        neden = e["errors"][0]["reason"]
        mesaj = e.get("message", "")
    except Exception:
        return f"YouTube hata verdi ({r.status_code})."
    if neden in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
        return "YouTube günlük kotası doldu. Yarın tekrar deneyin (günde yaklaşık 100 arama yapılabilir)."
    if "API key" in mesaj and ("not valid" in mesaj or "invalid" in mesaj.lower()):
        return "YouTube API anahtarı geçersiz. .env dosyasındaki YOUTUBE_API_KEY satırını kontrol edin."
    if neden in ("accessNotConfigured", "forbidden", "ipRefererBlocked"):
        return ("YouTube Data API v3 bu anahtarın projesinde etkin değil. Google Cloud Console'da "
                "'YouTube Data API v3'ü etkinleştirin.")
    return mesaj[:160] or f"YouTube hata verdi ({r.status_code})."


def sure_bicimle(iso):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return ""
    h, d, s = (int(x or 0) for x in m.groups())
    return f"{h}:{d:02d}:{s:02d}" if h else f"{d}:{s:02d}"


def ara(sorgu, adet=50, baslangic_yil=None, bitis_yil=None, sirala="relevance", dil="tr"):
    """Sorguyla eşleşen videoları (en fazla `adet`) döner. Hata olursa YouTubeHata fırlatır."""
    load_dotenv(override=True)
    anahtar = os.getenv("YOUTUBE_API_KEY")
    if not anahtar:
        raise YouTubeHata("YOUTUBE_API_KEY bulunamadı. .env dosyasına ekleyip kaydedin.")
    params = {"part": "snippet", "type": "video", "q": sorgu, "order": sirala,
              "relevanceLanguage": dil, "safeSearch": "none", "key": anahtar}
    if dil == "tr":
        params["regionCode"] = "TR"
    if baslangic_yil:
        params["publishedAfter"] = f"{int(baslangic_yil)}-01-01T00:00:00Z"
    if bitis_yil:
        params["publishedBefore"] = f"{int(bitis_yil)}-12-31T23:59:59Z"

    idler, token = [], None
    try:
        while len(idler) < adet:
            p = dict(params, maxResults=min(50, adet - len(idler)))
            if token:
                p["pageToken"] = token
            r = requests.get(ARAMA_URL, params=p, timeout=20)
            if r.status_code != 200:
                raise YouTubeHata(_hata(r))
            j = r.json()
            idler += [i["id"]["videoId"] for i in j.get("items", []) if i.get("id", {}).get("videoId")]
            token = j.get("nextPageToken")
            if not token:
                break
        idler = idler[:adet]

        sonuc = []
        for i in range(0, len(idler), 50):
            r = requests.get(DETAY_URL, params={"part": "snippet,statistics,contentDetails",
                                                "id": ",".join(idler[i:i + 50]), "key": anahtar}, timeout=20)
            if r.status_code != 200:
                raise YouTubeHata(_hata(r))
            for v in r.json().get("items", []):
                sn, st = v.get("snippet", {}), v.get("statistics", {})
                sonuc.append({
                    "video_id": v["id"],
                    "title": sn.get("title", ""),
                    "channel": sn.get("channelTitle", ""),
                    "published": (sn.get("publishedAt") or "")[:10],
                    "views": int(st["viewCount"]) if st.get("viewCount") else None,
                    "duration": sure_bicimle(v.get("contentDetails", {}).get("duration")),
                    "description": (sn.get("description") or "")[:500],
                })
        return sonuc
    except requests.RequestException as e:
        raise YouTubeHata(f"YouTube'a ulaşılamadı: {str(e)[:120]}")
