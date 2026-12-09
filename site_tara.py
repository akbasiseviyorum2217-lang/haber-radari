"""Bir kurum sitesinin haber/duyuru sayfasını doğrudan okur (Google aramasına bağlı kalmadan).

Sıra: 1) sayfada RSS/Atom bağlantısı varsa onu kullanır, 2) yoksa liste sayfasındaki haber bağlantılarını ayıklar.
Menü, alt bilgi ve sayfalama bağlantılarını elemek için aynı adres kalıbını (ör. /Haber/<sayı>/...) paylaşan
en büyük bağlantı grubunu seçer."""
import re
from collections import Counter
from datetime import datetime
from urllib.parse import urljoin, urlparse

import feedparser

import metin_cek

MAKS_BAGLANTI = 40
_TARIH = re.compile(r"\b(\d{1,2})[./](\d{1,2})[./](20\d{2})\b")
_YOL_ADAYLARI = ("/rss", "/rss.xml", "/feed", "/feed/", "/rss/haberler", "/RSS")
_AYIKLA = ("/login", "/giris", "/iletisim", "/sitemap", "/arama", "/search", "/kvkk", "/english", "/en/")


def _kalip(yol):
    """/Haber/5882/baslik -> /Haber/#/*   (kalıp: ilk iki parça, sayılar # olur)"""
    parcalar = [p for p in yol.split("/") if p]
    if not parcalar:
        return "/"
    return "/" + parcalar[0].lower() + ("/*" if len(parcalar) > 1 else "")


def _tarih_bul(etiket):
    """Bağlantının çevresindeki metinde gg.aa.yyyy tarihi arar; bulamazsa ''."""
    p = etiket
    for _ in range(3):
        if p is None:
            break
        m = _TARIH.search(p.get_text(" ", strip=True)[:400])
        if m:
            try:
                return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).strftime("%Y-%m-%d")
            except ValueError:
                return ""
        p = p.parent
    return ""


def _feed_adresleri(soup, taban):
    bulunan = []
    for l in soup.find_all("link", href=True):
        t = (l.get("type") or "").lower()
        if "rss" in t or "atom" in t:
            bulunan.append(urljoin(taban, l["href"]))
    return bulunan


def liste_ayikla(html_metin, taban):
    """Liste sayfasından [{'url','title','published'}] çıkarır."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html_metin, "html.parser")
    ana = urlparse(taban).hostname or ""
    ana = ana.removeprefix("www.")
    adaylar = []
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        url = urljoin(taban, href).split("#")[0]
        u = urlparse(url)
        if u.scheme not in ("http", "https") or (u.hostname or "").removeprefix("www.") != ana:
            continue
        if any(x in u.path.lower() for x in _AYIKLA) or u.path.rstrip("/") == urlparse(taban).path.rstrip("/"):
            continue
        baslik = re.sub(r"\s+", " ", a.get("title") or a.get_text(" ", strip=True)).strip()
        if len(baslik) < 12 or len(baslik.split()) < 2:        # menü ve "devamı" bağlantılarını ele
            continue
        if len(u.path.strip("/").split("/")) < 2 and not u.path.lower().endswith((".html", ".htm", ".aspx", ".php")):
            continue                                            # tek parçalı adresler çoğunlukla menüdür
        adaylar.append({"url": url, "title": baslik[:300], "published": _tarih_bul(a), "_kalip": _kalip(u.path)})
    if not adaylar:
        return []
    sayim = Counter(a["_kalip"] for a in adaylar)
    haberli = re.compile(r"haber|duyuru|news|basin|basın|bulten|bülten|announce", re.I)
    kalip, adet = max(sayim.items(), key=lambda kv: kv[1] * (3 if haberli.search(kv[0]) else 1))
    secilen = [a for a in adaylar if a["_kalip"] == kalip] if adet >= 3 else adaylar
    gorulen, cikti = set(), []
    for a in secilen:
        if a["url"] in gorulen:
            continue
        gorulen.add(a["url"])
        a.pop("_kalip", None)
        cikti.append(a)
    return cikti[:MAKS_BAGLANTI]


def _feed_oge(feed):
    cikti = []
    for e in feed.entries:
        yayin = e.get("published", "") or e.get("updated", "")
        cikti.append({"url": e.get("link", ""), "title": (e.get("title", "") or "").strip(),
                      "published": yayin, "summary": e.get("summary", "") or ""})
    return [c for c in cikti if c["url"] and c["title"]][:MAKS_BAGLANTI]


_RG_OGE = re.compile(r"/eskiler/\d{4}/\d{2}/\d{8}-\d+[A-Za-z]?\.(?:htm|html|pdf)$", re.I)


def resmi_gazete_mi(url):
    return (urlparse(url).hostname or "").removeprefix("www.") == "resmigazete.gov.tr"


def resmi_gazete(getir, gun=4):
    """Resmî Gazete'nin son günlerdeki içindekiler sayfalarını okur; her kararın/yönetmeliğin başlığını alır.
    Bir günün sayfası açılmazsa (hafta sonu, henüz yayımlanmadı) o gün atlanır."""
    from datetime import date, timedelta
    from bs4 import BeautifulSoup
    ogeler, gorulen, son_hata = [], set(), None
    for i in range(gun):
        d = date.today() - timedelta(days=i)
        adres = f"https://www.resmigazete.gov.tr/eskiler/{d:%Y}/{d:%m}/{d:%Y%m%d}.htm"
        try:
            veri, tur, son = getir(adres)
        except metin_cek.MetinHata as e:
            son_hata = e
            continue
        soup = BeautifulSoup(metin_cek._coz(veri, tur), "html.parser")
        for a in soup.find_all("a", href=True):
            url = urljoin(son, a["href"]).split("#")[0]
            baslik = re.sub(r"\s+", " ", a.get_text(" ", strip=True))
            if _RG_OGE.search(urlparse(url).path) and len(baslik) >= 8 and url not in gorulen:
                gorulen.add(url)
                ogeler.append({"url": url, "title": baslik[:300], "published": d.isoformat()})
    if not ogeler:
        raise son_hata or metin_cek.MetinHata("Resmî Gazete içindekiler sayfasında karar bağlantısı bulunamadı.")
    return ogeler[:200]


def cek(url, getir=None):
    """(ogeler, tur, kullanilan_adres). tur: 'rss' | 'liste'. Hiçbir şey bulunamazsa MetinHata fırlatır."""
    getir = getir or metin_cek.getir
    if resmi_gazete_mi(url):
        return resmi_gazete(getir), "liste", url
    veri, tur, son = getir(url)
    metin = metin_cek._coz(veri, tur)
    if "xml" in tur or metin.lstrip()[:100].lower().startswith(("<?xml", "<rss", "<feed")):
        oge = _feed_oge(feedparser.parse(veri))
        if oge:
            return oge, "rss", son
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(metin, "html.parser")
    for f in _feed_adresleri(soup, son)[:3]:
        try:
            fv, _, fson = getir(f)
            oge = _feed_oge(feedparser.parse(fv))
            if oge:
                return oge, "rss", fson
        except metin_cek.MetinHata:
            continue
    oge = liste_ayikla(metin, son)
    if oge:
        return oge, "liste", son
    raise metin_cek.MetinHata(
        "Bu sayfada haber bağlantısı bulunamadı. Haber/duyuru liste sayfasının adresini (ana sayfa değil) deneyin; "
        "sayfa JavaScript ile yükleniyorsa okunamayabilir.")


def filtrele(ogeler, sozcukler):
    """Başlık veya özet, sözcüklerden en az birini içeriyorsa tutar. Sözcük yoksa hepsini döndürür."""
    s = [x.strip() for x in (sozcukler or []) if x.strip()]
    if not s:
        return ogeler
    tr = str.maketrans("İI", "ii")
    def duz(m):
        return (m or "").translate(tr).lower()
    s = [duz(x) for x in s]
    return [o for o in ogeler if any(x in duz(o["title"] + " " + (o.get("summary") or "")) for x in s)]


def dogrula(url, sozcukler=None, getir=None):
    """Ekleme sırasında çağrılır. {'tur','adet','uygun','ornekler','adres'} döner; olmazsa MetinHata."""
    ogeler, tur, son = cek(url, getir)
    uygun = filtrele(ogeler, sozcukler)
    return {"tur": tur, "adet": len(ogeler), "uygun": len(uygun),
            "ornekler": [o["title"] for o in (uygun or ogeler)[:5]], "adres": son}


# Hazır kurum listesi: adresler eklenirken doğrulanır; site yapısı değişmişse açık bir hata gösterilir.
HAZIR_SITELER = {
    "Resmî Gazete (son 4 günün tüm kararları)": "https://www.resmigazete.gov.tr",
    "Tarım ve Orman Bakanlığı - Haberler": "https://www.tarimorman.gov.tr/Haber",
    "Tarım ve Orman Bakanlığı - Duyurular": "https://www.tarimorman.gov.tr/Duyuru",
    "Ulaştırma ve Altyapı Bakanlığı - Haberler": "https://www.uab.gov.tr/haberler",
    "Ulaştırma ve Altyapı Bakanlığı - Duyurular": "https://www.uab.gov.tr/duyurular",
    "Çevre, Şehircilik ve İklim Değişikliği Bakanlığı - Haberler": "https://csb.gov.tr/haberler",
    "Ticaret Bakanlığı - Haberler": "https://ticaret.gov.tr/haberler",
}
