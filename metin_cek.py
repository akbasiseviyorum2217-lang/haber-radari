"""Haber sayfasının veya PDF'in metnini güvenli biçimde indirip ayıklar.

Güvenlik: Adresler RSS gibi güvenilmeyen kaynaklardan geldiği için yalnızca http/https ve 80/443 portuna izin verilir,
adresin çözüldüğü IP'ler genel internete ait olmalıdır (localhost, yerel ağ ve bulut meta-veri adresleri engellenir),
her yönlendirme yeniden doğrulanır, indirme boyutu ve süresi sınırlıdır."""
import base64
import ipaddress
import json
import re
import socket
from urllib.parse import urljoin, urlparse

import requests

MAKS_BAYT = 4_000_000
ZAMAN_ASIMI = 20
BASLIK = {"User-Agent": "Mozilla/5.0 (compatible; sut-haber-takip/1.0)", "Accept-Language": "tr,en;q=0.8",
          "Accept": "text/html,application/xhtml+xml,application/pdf;q=0.9,*/*;q=0.5"}


class MetinHata(Exception):
    pass


# ------------------------------------------------------------------ adres güvenliği
def _ip_guvenli(ip_metni):
    ip = ipaddress.ip_address(ip_metni.split("%")[0])
    if getattr(ip, "ipv4_mapped", None):
        ip = ip.ipv4_mapped
    return ip.is_global


def adres_dogrula(url, cozucu=socket.getaddrinfo):
    p = urlparse(url or "")
    if p.scheme not in ("http", "https"):
        raise MetinHata("Yalnızca http ve https adresleri açılabilir.")
    if not p.hostname:
        raise MetinHata("Geçersiz adres.")
    port = p.port or (443 if p.scheme == "https" else 80)
    if port not in (80, 443):
        raise MetinHata("Bu adres güvenlik nedeniyle açılamadı (olağandışı port).")
    try:
        kayitlar = cozucu(p.hostname, port)
    except OSError:
        raise MetinHata("Adres çözülemedi (alan adı bulunamadı).")
    if not kayitlar:
        raise MetinHata("Adres çözülemedi.")
    for kayit in kayitlar:
        if not _ip_guvenli(kayit[4][0]):
            raise MetinHata("Bu adres güvenlik nedeniyle açılamadı (yerel veya özel ağ adresi).")


def getir(url, http=requests, cozucu=socket.getaddrinfo, maks_bayt=MAKS_BAYT, zaman=ZAMAN_ASIMI):
    """(içerik_baytları, content_type, son_url) döner."""
    for _ in range(6):
        adres_dogrula(url, cozucu)
        try:
            r = http.get(url, headers=BASLIK, timeout=zaman, stream=True, allow_redirects=False)
        except requests.RequestException as e:
            raise MetinHata(f"Sayfaya ulaşılamadı: {str(e)[:100]}")
        if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
            url = urljoin(url, r.headers["Location"])
            continue
        if r.status_code >= 400:
            raise MetinHata(f"Sayfa açılamadı (HTTP {r.status_code}). Site otomatik erişimi engelliyor olabilir; "
                            "metni kopyalayıp 'Metni yapıştır' sekmesinden özetletebilirsiniz.")
        veri = bytearray()
        for parca in r.iter_content(65536):
            veri += parca
            if len(veri) > maks_bayt:
                raise MetinHata("Sayfa çok büyük (4 MB üzeri), okunmadı.")
        return bytes(veri), (r.headers.get("Content-Type") or "").lower(), url
    raise MetinHata("Çok fazla yönlendirme.")


# ------------------------------------------------------------------ Google Haberler adresi
def google_news_mi(url):
    return (urlparse(url or "").hostname or "") == "news.google.com"


def google_news_coz(url, http=requests):
    """news.google.com/rss/articles/... bağlantısını asıl haber adresine çevirmeye çalışır.
    Google bu bağlantıları resmî olmayan bir uç noktayla çözdürüyor; zamanla değişebilir, bu yüzden başarısız
    olursa MetinHata fırlatılır ve kullanıcıya metni yapıştırma yolu gösterilir."""
    m = re.search(r"/(?:rss/)?articles/([^/?#]+)", urlparse(url).path)
    if not m:
        raise MetinHata("Google Haberler bağlantısı tanınmadı.")
    kod = m.group(1)

    # 1) eski biçim: adres kodun içinde gömülü
    try:
        ham = base64.urlsafe_b64decode(kod + "=" * (-len(kod) % 4))
        e = re.search(rb"https?://[^\x00-\x20\"'<>]+", ham)
        if e:
            return e.group(0).decode("utf-8", "ignore")
    except Exception:
        pass

    # 2) yeni biçim: imza ve zaman damgası alınıp çözüm uç noktasına sorulur
    try:
        sayfa = None
        for taban in ("https://news.google.com/rss/articles/", "https://news.google.com/articles/"):
            r = http.get(taban + kod, headers=BASLIK, timeout=ZAMAN_ASIMI)
            sg = re.search(r'data-n-a-sg="([^"]+)"', r.text)
            ts = re.search(r'data-n-a-ts="([^"]+)"', r.text)
            if sg and ts:
                sayfa = (sg.group(1), ts.group(1))
                break
        if not sayfa:
            raise MetinHata("imza bulunamadı")
        sg, ts = sayfa
        ic = ('["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
              f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{kod}",{ts},"{sg}"]')
        istek = json.dumps([[["Fbv4je", ic, None, "generic"]]])
        r = http.post("https://news.google.com/_/DotsSplashUi/data/batchexecute", data={"f.req": istek},
                      headers={**BASLIK, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
                      timeout=ZAMAN_ASIMI)
        govde = json.loads(r.text.split("\n\n")[1])[:-2]
        adres = json.loads(govde[0][2])[1]
        if adres.startswith("http"):
            return adres
    except MetinHata:
        pass
    except Exception:
        pass
    raise MetinHata("Google Haberler bağlantısı asıl habere çevrilemedi. Haberi tarayıcıda açıp metni kopyalayarak "
                    "'Metni yapıştır' sekmesinden özetletebilirsiniz.")


# ------------------------------------------------------------------ metin ayıklama
def _coz(veri, tur):
    m = re.search(r"charset=([\w-]+)", tur or "")
    adaylar = [m.group(1)] if m else []
    m2 = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", veri[:4096], re.I)
    if m2:
        adaylar.append(m2.group(1).decode("ascii", "ignore"))
    adaylar += ["utf-8", "windows-1254"]
    for k in adaylar:
        try:
            return veri.decode(k)
        except (LookupError, UnicodeDecodeError):
            continue
    return veri.decode("utf-8", "replace")


def _temiz_satirlar(metin):
    satirlar = [re.sub(r"[ \t\u00a0]+", " ", s).strip() for s in metin.splitlines()]
    cikti, bos = [], 0
    for s in satirlar:
        if not s:
            bos += 1
            if bos <= 1:
                cikti.append("")
        else:
            bos = 0
            cikti.append(s)
    return "\n".join(cikti).strip()


def pdf_metni(veri):
    try:
        from pypdf import PdfReader
        import io
    except ImportError:
        raise MetinHata("PDF okumak için terminalde 'pip install pypdf' çalıştırın.")
    try:
        okuyucu = PdfReader(io.BytesIO(veri))
        if okuyucu.is_encrypted:
            raise MetinHata("PDF şifreli, okunamadı.")
        sayfalar = [(s.extract_text() or "") for s in okuyucu.pages[:60]]
    except MetinHata:
        raise
    except Exception:
        raise MetinHata("PDF okunamadı (bozuk veya taranmış görsel olabilir).")
    return _temiz_satirlar("\n\n".join(sayfalar))


def html_metni(html):
    try:
        import trafilatura
        m = trafilatura.extract(html, include_comments=False, include_tables=True, favor_recall=True)
        if m and len(m) > 200:
            return _temiz_satirlar(m)
    except ImportError:
        pass
    except Exception:
        pass
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        for t in soup(["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "iframe", "svg"]):
            t.decompose()
        kok = soup.find("article") or soup.find("main") or soup.body or soup
        return _temiz_satirlar(kok.get_text("\n"))
    except ImportError:
        return _temiz_satirlar(re.sub(r"<[^>]+>", "\n", re.sub(r"(?is)<(script|style).*?</\1>", " ", html)))


def metin_al(url, http=requests, cozucu=socket.getaddrinfo):
    """Adresteki sayfa veya PDF'in metnini döner: {'metin', 'url', 'karakter', 'tur'}."""
    hedef = url
    if google_news_mi(url):
        hedef = google_news_coz(url, http)
    veri, tur, son = getir(hedef, http=http, cozucu=cozucu)
    if "pdf" in tur or veri[:4] == b"%PDF" or son.lower().split("?")[0].endswith(".pdf"):
        metin, kind = pdf_metni(veri), "pdf"
    else:
        metin, kind = html_metni(_coz(veri, tur)), "html"
    if len(metin) < 80:
        raise MetinHata("Sayfadan okunabilir metin çıkarılamadı (abonelik duvarı veya JavaScript ile yüklenen sayfa "
                        "olabilir). Metni kopyalayıp 'Metni yapıştır' sekmesinden özetletebilirsiniz.")
    return {"metin": metin, "url": son, "karakter": len(metin), "tur": kind}
