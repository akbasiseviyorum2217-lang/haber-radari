"""Panelin modern görünümü: üst çubuk, başlık blokları, hero alanı ve görselli kartlar."""
import base64
import html
import math
import os
from datetime import date, datetime, timedelta, timezone

H = html.escape


# ------------------------------------------------------------------ görseller
def _uri_svg(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode()


def _katman_dalga(w, h, renkler):
    cikti = []
    for i, renk in enumerate(renkler):
        y0 = h * (0.50 + 0.13 * i)
        genlik, dalga, faz = 20 + 9 * i, 360 - 70 * i, i * 1.9
        pts = " L".join(f"{x},{y0 + genlik * math.sin(x / dalga * 2 * math.pi + faz):.1f}" for x in range(0, w + 20, 16))
        cikti.append(f"<path d='M0,{h} L{pts} L{w + 16},{h} Z' fill='{renk}' fill-opacity='{0.30 + 0.17 * i:.2f}'/>")
    return cikti


def _katman_izgara(w, h, renkler):
    adim = max(36, w // 28)
    cizgi = [f"<path d='M{x},0 V{h}' stroke='{renkler[1]}' stroke-opacity='.16'/>" for x in range(0, w, adim)]
    cizgi += [f"<path d='M0,{y} H{w}' stroke='{renkler[1]}' stroke-opacity='.16'/>" for y in range(0, h, adim)]
    kare = []
    for i in range(18):                     # deterministik, rastgele görünen dolu kareler
        x = ((i * 7919) % (w // adim)) * adim
        y = ((i * 104729) % (h // adim + 1)) * adim
        kare.append(f"<rect x='{x}' y='{y}' width='{adim}' height='{adim}' fill='{renkler[i % len(renkler)]}' fill-opacity='{0.10 + 0.04 * (i % 4):.2f}'/>")
    return kare + cizgi


def _katman_halka(w, h, renkler):
    cx, cy = w * 0.80, h * 0.38
    cikti = [f"<circle cx='{cx:.0f}' cy='{cy:.0f}' r='{r}' fill='none' stroke='{renkler[i % len(renkler)]}' "
             f"stroke-width='{2 + (i % 3)}' stroke-opacity='{max(0.06, 0.34 - i * 0.03):.2f}'/>"
             for i, r in enumerate(range(60, int(max(w, h) * 1.1), max(44, h // 9)))]
    cikti.append(f"<circle cx='{cx:.0f}' cy='{cy:.0f}' r='{h * 0.13:.0f}' fill='{renkler[0]}' fill-opacity='.35'/>")
    return cikti


def _katman_isin(w, h, renkler):
    cikti = []
    n = 7
    for i in range(n):
        x0 = w * (i / n) - h * 0.3
        gen = w / n * 0.55
        cikti.append(f"<polygon points='{x0:.0f},{h} {x0 + gen:.0f},{h} {x0 + gen + h * 0.9:.0f},0 {x0 + h * 0.9:.0f},0' "
                     f"fill='{renkler[i % len(renkler)]}' fill-opacity='{0.10 + 0.05 * (i % 3):.2f}'/>")
    return cikti


def _katman_tepe(w, h, renkler):
    cikti = []
    for i, renk in enumerate(renkler):
        taban = h * (0.52 + 0.14 * i)
        pts = " ".join(f"{x},{taban - (h * 0.2) * abs(math.sin(x / (210 - 40 * i) + i * 1.3)) - 14 * math.sin(x / 61 + i):.1f}"
                       for x in range(0, w + 24, 24))
        cikti.append(f"<polygon points='0,{h} {pts} {w + 24},{h}' fill='{renk}' fill-opacity='{0.32 + 0.16 * i:.2f}'/>")
    return cikti


_DESENLER = {"dalga": _katman_dalga, "izgara": _katman_izgara, "halka": _katman_halka,
             "isin": _katman_isin, "tepe": _katman_tepe}


def dalga_uri(zemin="#0B2535", renkler=("#0E8EA0", "#12B5C7", "#1F7A8C"), w=1600, h=520, parlama="#12B5C7",
              desen="dalga"):
    """Telifsiz, kodla üretilen arka plan görseli. desen: dalga | izgara | halka | isin | tepe."""
    katman = _DESENLER.get(desen, _katman_dalga)(w, h, list(renkler))
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' preserveAspectRatio='xMidYMid slice'>"
           f"<defs><radialGradient id='g' cx='.78' cy='.22' r='.55'><stop offset='0' stop-color='{parlama}' stop-opacity='.38'/>"
           f"<stop offset='1' stop-color='{parlama}' stop-opacity='0'/></radialGradient></defs>"
           f"<rect width='{w}' height='{h}' fill='{zemin}'/><rect width='{w}' height='{h}' fill='url(#g)'/>"
           + "".join(katman) + "</svg>")
    return _uri_svg(svg)


def logo_uri(koyu="#0B2535", ana="#0E8EA0", vurgu="#12B5C7"):
    return _uri_svg(
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'>"
        f"<polygon points='50,4 90,27 90,73 50,96 10,73 10,27' fill='none' stroke='{ana}' stroke-width='9' stroke-linejoin='round'/>"
        f"<polygon points='50,22 74,36 74,64 50,78 26,64 26,36' fill='{koyu}'/>"
        f"<path d='M33 50 q10 -11 22 0 q-10 11 -22 0z' fill='{vurgu}'/><path d='M54 50 l9 -7 v14z' fill='{vurgu}'/>"
        f"<circle cx='41' cy='48' r='1.8' fill='{koyu}'/></svg>")


LOGO_URI = logo_uri()


def _hero_arka_plan(konu, palet, desen="dalga"):
    """assets/hero_<ders>.jpg, yoksa assets/hero.jpg varsa fotoğraf; yoksa üretilmiş dalga görseli."""
    yol = next((y for y in (f"assets/hero_{konu}.jpg", "assets/hero.jpg") if os.path.exists(y)), None)
    if yol:
        with open(yol, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png" if yol.lower().endswith(".png") else "image/jpeg"
        return (f"linear-gradient(90deg, rgba(8,24,34,.84) 0%, rgba(8,24,34,.55) 55%, rgba(8,24,34,.25) 100%), "
                f"url('data:{mime};base64,{b64}')")
    return f"url('{dalga_uri(palet[0], palet[1], parlama=palet[2], desen=desen)}')"


# ------------------------------------------------------------------ stil
def css():
    return """<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;600;700&family=Merriweather:wght@400;700&family=Poppins:wght@500;600;700&display=swap');
:root{--teal:#0E8EA0;--teal-koyu:#0A6E7D;--acik:#12B5C7;--lacivert:#0B2535;--mavi-gri:#5B7385;--ust:#0E8EA0;--bf:'Playfair Display',Georgia,'Times New Roman',serif}
[data-testid="stSidebar"],[data-testid="stSidebarCollapsedControl"],[data-testid="collapsedControl"],
[data-testid="stAppDeployButton"],.stDeployButton{display:none !important}
.stApp{background:#EEF1F3}
[data-testid="stHeader"]{background:transparent}
.block-container{max-width:1240px;padding-top:3.2rem !important}
h1,h2,h3,[data-testid="stHeading"] h1,[data-testid="stHeading"] h2,[data-testid="stHeading"] h3{
  font-family:var(--bf) !important;font-weight:600 !important;color:var(--lacivert)}
[data-testid="stBaseButton-primary"],button[kind="primary"]{background:var(--teal) !important;border:0 !important;
  border-radius:3px !important;font-weight:600 !important;color:#fff !important}
[data-testid="stBaseButton-primary"]:hover,button[kind="primary"]:hover{background:var(--teal-koyu) !important}
[data-testid="stBaseButton-secondary"],button[kind="secondary"],[data-testid="stPopoverButton"]{border-radius:3px !important}
[data-baseweb="tab-list"]{background:#fff;border-radius:6px;padding:4px 12px;gap:8px;box-shadow:0 1px 4px rgba(15,42,58,.08)}
[data-baseweb="tab"]{font-weight:600}
[data-baseweb="tab-highlight"]{background:var(--teal) !important;height:3px !important}
[class*="st-key-hk"],[class*="st-key-mhk"],[class*="st-key-vk"]{background:#fff;border-radius:6px !important;border-color:#E1E8ED !important;
  box-shadow:0 1px 4px rgba(15,42,58,.07)}
.st-key-konusecim{margin:16px 0 2px}
.st-key-konusecim [data-testid="stButtonGroup"]{gap:8px}
.st-key-konusecim [data-testid="stButtonGroup"] button{padding:10px 22px !important;font-weight:600 !important;font-size:1rem !important;
  border-radius:3px !important;background:#fff !important;border:1px solid #DDE5EA !important;color:var(--lacivert) !important;min-height:46px}
.st-key-konusecim [data-testid="stButtonGroup"] button[aria-checked="true"],
.st-key-konusecim [data-testid="stButtonGroup"] button[aria-pressed="true"],
.st-key-konusecim [data-testid="stButtonGroup"] button[kind$="Active"]{background:var(--teal) !important;color:#fff !important;border-color:var(--teal) !important}
.st-key-baslik{background:#fff;padding:14px 22px;border-radius:0 0 6px 6px;box-shadow:0 1px 4px rgba(15,42,58,.08)}
.ustc{background:var(--ust);color:#fff;font-size:.84rem;display:flex;justify-content:space-between;gap:16px;flex-wrap:wrap;
  padding:9px 22px;border-radius:6px 6px 0 0}
.ustc b{font-weight:600}
.logo{display:flex;align-items:center;gap:12px}
.logo i{width:46px;height:46px;flex:none;background:center/contain no-repeat}
.logo .ad{font-family:var(--bf);font-size:1.15rem;font-weight:700;color:var(--lacivert);line-height:1.15}
.logo .alt{font-size:.78rem;color:var(--mavi-gri);margin-top:3px}
.bilgi{display:flex;align-items:center;gap:12px;padding-left:18px;border-left:1px solid #E1E8ED}
.bilgi .ic{width:42px;height:42px;border:2px solid var(--acik);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:1.1rem;flex:none}
.bilgi .et{font-size:.8rem;color:var(--mavi-gri)}.bilgi .de{font-size:1.15rem;font-weight:700;color:var(--lacivert);line-height:1.2}
.hero{position:relative;border-radius:6px;overflow:hidden;min-height:410px;margin:18px 0 20px;display:flex;align-items:center;
  justify-content:space-between;gap:34px;padding:54px 50px;color:#fff;background-size:cover;background-position:center;background-color:var(--lacivert)}
.hero .bas{font-family:var(--bf);font-size:clamp(32px,4.6vw,54px);line-height:1.1;font-weight:600;margin:0}
.hero .l1{color:var(--acik);display:block}.hero .l2{color:#fff;display:block}
.hero p{max-width:520px;color:rgba(255,255,255,.9);font-size:1.05rem;line-height:1.6;margin:18px 0 26px}
.hero .btn{display:inline-block;background:var(--teal);color:#fff !important;padding:13px 26px;border-radius:3px;font-weight:600;text-decoration:none}
.hero .btn:hover{background:var(--teal-koyu)}
.hero .lnk{color:#fff !important;margin:12px 0 0 24px;border-bottom:1px solid rgba(255,255,255,.55);text-decoration:none;padding-bottom:2px;display:inline-block;white-space:nowrap}
.ozel{flex:0 0 350px;background:rgba(11,37,53,.74);border:1px solid rgba(255,255,255,.2);border-radius:6px;padding:20px 22px}
.ozel .et{font-size:.8rem;color:var(--acik);font-weight:600;margin-bottom:10px}
.ozel .puan{display:inline-block;color:#fff;font-weight:700;font-size:1.05rem;padding:3px 11px;border-radius:4px;margin-bottom:10px}
.ozel .bs{font-family:var(--bf);font-size:1.28rem;line-height:1.3;margin-bottom:10px;
  display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
.ozel .ky{font-size:.85rem;color:rgba(255,255,255,.75);margin-bottom:14px}
.ozel a{color:#fff !important;font-weight:600;text-decoration:none;border-bottom:1px solid var(--acik)}
.izgara{display:grid;grid-template-columns:1.05fr 1fr 1fr 1fr;gap:18px;margin-bottom:24px}
.k{background:#fff;border-radius:4px;box-shadow:0 1px 4px rgba(15,42,58,.1);overflow:hidden;display:flex;flex-direction:column}
.k-giris{padding:26px 24px}
.k-giris .bs{font-family:var(--bf);font-size:1.75rem;line-height:1.15;color:var(--lacivert);font-weight:600}
.kural{width:44px;height:3px;background:var(--acik);margin:12px 0 14px}
.k-giris p,.k-govde{color:#4A6272;font-size:.93rem;line-height:1.55}
.k-gorsel{height:150px;background-size:cover;background-position:center;position:relative;background-color:var(--lacivert)}
.k-gorsel span{position:absolute;left:0;right:0;bottom:0;padding:30px 16px 11px;color:#fff;font-family:var(--bf);
  font-size:1.3rem;background:linear-gradient(transparent,rgba(0,0,0,.66))}
.k-govde{padding:16px 18px 18px;display:flex;flex-direction:column;gap:10px;flex:1}
.k-govde .sayi{font-weight:700;color:var(--lacivert);font-size:1.55rem;line-height:1}
.k-govde .en{border-top:1px solid #E8EEF2;padding-top:10px;margin-top:auto}
.k-govde .en a{color:var(--teal-koyu);font-weight:600;text-decoration:none;display:-webkit-box;-webkit-line-clamp:2;
  -webkit-box-orient:vertical;overflow:hidden}
.k-govde .en a:hover{text-decoration:underline}
@media(max-width:1000px){.izgara{grid-template-columns:1fr 1fr}.hero{flex-direction:column;align-items:flex-start;padding:36px 26px;min-height:0}
  .ozel{flex:none;width:100%}.bilgi{border-left:0;padding-left:0}}
@media(max-width:560px){.izgara{grid-template-columns:1fr}}
@media(max-width:640px){.block-container{padding:1rem .7rem 3rem!important}.stButton>button,.stDownloadButton>button{min-height:44px}[role=tablist]{position:sticky;top:0;z-index:60;background:#F2F5F7;box-shadow:0 2px 6px rgba(0,0,0,.08)}[role=tab]{min-height:46px;padding:0 12px}[data-testid=stToolbar]{display:none}}
</style>"""


_YAZI = {"serif": "'Playfair Display',Georgia,'Times New Roman',serif",
         "klasik": "'Merriweather',Georgia,'Times New Roman',serif",
         "modern": "'Poppins','Segoe UI',Arial,sans-serif"}


def tema_css(cfg):
    """Dersin renk ve yazı kimliği: tüm arayüzdeki ana renkleri o dersin paletine çevirir."""
    r = cfg.get("renkler") or {}
    ana = r.get("ana", "#0E8EA0")
    degerler = {"--teal": ana, "--ust": ana, "--teal-koyu": r.get("ana_koyu", "#0A6E7D"),
                "--acik": r.get("vurgu", "#12B5C7"), "--lacivert": r.get("koyu", "#0B2535"),
                "--bf": _YAZI.get(cfg.get("yazi"), _YAZI["serif"])}
    return "<style>:root{" + ";".join(f"{k}:{v}" for k, v in degerler.items()) + "}</style>"


# ------------------------------------------------------------------ parçalar
def _yerel_zaman(utc_metin):
    try:
        t = datetime.strptime(utc_metin[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).astimezone()
        return t.strftime("%d.%m.%Y %H:%M")
    except Exception:
        return "-"


def ust_cubuk(son_kayit_utc, kaynak_sayisi, oto=""):
    ek = f" &nbsp;·&nbsp; ⟳ {H(oto)}" if oto else ""
    sol = (f"<span>🕒 Son kayıt: <b>{H(_yerel_zaman(son_kayit_utc))}</b> &nbsp;·&nbsp; "
           f"<b>{kaynak_sayisi}</b> aktif kaynak{ek}</span>")
    sag = "<span>Bu panel resmî bir kurum sayfası değildir</span>"
    return f"<div class='ustc'>{sol}{sag}</div>"


def logo_blogu(alt="", cfg=None):
    r = (cfg or {}).get("renkler") or {}
    uri = logo_uri(r.get("koyu", "#0B2535"), r.get("ana", "#0E8EA0"), r.get("vurgu", "#12B5C7")) if r else LOGO_URI
    return (f"<div class='logo'><i style=\"background-image:url('{uri}')\"></i>"
            f"<div><div class='ad'>Ders İçerik Takip Uygulaması</div><div class='alt'>{H(alt)}</div></div></div>")


def bilgi(ikon, etiket, deger):
    return (f"<div class='bilgi'><div class='ic'>{ikon}</div><div><div class='et'>{H(etiket)}</div>"
            f"<div class='de'>{H(str(deger))}</div></div></div>")


def _renk(p):
    return "#B3341F" if p >= 9 else "#D4821A" if p >= 7 else "#1F7A8C"


def _goreli(d):
    try:
        gun = (date.today() - date.fromisoformat(d)).days
    except Exception:
        return ""
    return "bugün" if gun <= 0 else "dün" if gun == 1 else f"{gun} gün önce" if gun < 30 else d


def ozel_haber(df, gun=7):
    """Hero alanında gösterilecek günün öne çıkan haberi (yoksa None)."""
    sinir = (date.today() - timedelta(days=gun)).isoformat()
    s = df[df["score"].notna() & (df["status"] == "yeni") & (df["pub_date"] >= sinir) & (df["score"] >= 7)]
    s = s.sort_values(["score", "pub_date"], ascending=False)
    return s.iloc[0] if len(s) else None


def hero(haber, konu, cfg):
    panel = ""
    ana_dugme = ""
    if haber is not None:
        p = int(haber["score"])
        kaynak = haber["yayinci"] or haber["source"]
        url = H(haber["url"], quote=True)
        panel = (f"<div class='ozel'><div class='et'>Günün öne çıkan gelişmesi</div>"
                 f"<span class='puan' style='background:{_renk(p)}'>{p}/10</span>"
                 f"<div class='bs'>{H(haber['baslik'])}</div>"
                 f"<div class='ky'>{H(kaynak)} · {H(_goreli(haber['pub_date']))}</div>"
                 f"<a href='{url}' target='_blank' rel='noopener noreferrer'>Haberi aç →</a></div>")
        ana_dugme = f"<a class='btn' href='{url}' target='_blank' rel='noopener noreferrer'>Öne çıkan haberi aç</a>"
    l1, l2, metin = cfg["hero"]
    govde = (f"<div><div class='bas'><span class='l1'>{H(l1)}</span><span class='l2'>{H(l2)}</span></div>"
             f"<p>{H(metin)}</p>"
             f"{ana_dugme}<a class='lnk' href='#icerik'>Tüm gelişmeler ↓</a></div>")
    return (f"<div class='hero' style=\"background-image:{_hero_arka_plan(konu, cfg['hero_palet'], cfg.get('desen', 'dalga'))}\">"
            f"{govde}{panel}</div>")


def _ozet(df, kategoriler, gun=30):
    sinir = (date.today() - timedelta(days=gun)).isoformat()
    s = df[df["score"].notna() & (df["score"] >= 7) & (df["kategori"].isin(kategoriler)) & (df["pub_date"] >= sinir)]
    s = s.sort_values(["score", "pub_date"], ascending=False)
    return len(s), (s.iloc[0] if len(s) else None)


def _kart(baslik, gorsel_css, aciklama, adet, birim, en_baslik, en_url):
    en = (f"<div class='en'><div style='font-size:.8rem;color:#7A8E9C;margin-bottom:3px'>En önemlisi</div>"
          f"<a href='{H(en_url, quote=True)}' target='_blank' rel='noopener noreferrer'>{H(en_baslik)}</a></div>") if en_url else ""
    return (f"<div class='k'><div class='k-gorsel' style=\"background-image:{gorsel_css}\"><span>{H(baslik)}</span></div>"
            f"<div class='k-govde'><div><span class='sayi'>{adet}</span> <span>{H(birim)}</span></div>"
            f"<div>{H(aciklama)}</div>{en}</div></div>")


def kartlar(df, vdf, kaynak_sayisi, cfg):
    giris = ("<div class='k k-giris'><div class='bs'>Neleri takip ediyoruz?</div><div class='kural'></div>"
             f"<p>{H(cfg['giris'])} Şu an <b>{kaynak_sayisi}</b> kaynak izleniyor.</p></div>")
    parcalar = [giris]
    for k in cfg["kartlar"]:
        adet, en = _ozet(df, k["kategoriler"])
        zemin, renkler, parlama = k["palet"]
        parcalar.append(_kart(k["baslik"], f"url('{dalga_uri(zemin, renkler, 700, 320, parlama, cfg.get('desen', 'dalga'))}')",
                              k["aciklama"], adet, "önemli gelişme, son 30 gün",
                              en["baslik"] if en is not None else "", en["url"] if en is not None else ""))

    v = vdf[vdf["score"].notna() & (vdf["score"] >= 7)].copy() if vdf is not None and not vdf.empty else None
    n_v = len(v) if v is not None else 0
    en_v = None
    if n_v:
        v["_v"] = v["views"].fillna(0)
        en_v = v.sort_values(["score", "_v"], ascending=False).iloc[0]
    if en_v is not None:
        gorsel = f"url('https://i.ytimg.com/vi/{H(en_v['video_id'])}/mqdefault.jpg')"
        parcalar.append(_kart("Video arşivi", gorsel, cfg["video_aciklama"], n_v, "uygun video",
                              en_v["title"], f"https://www.youtube.com/watch?v={en_v['video_id']}"))
    else:
        z, r, p = cfg["hero_palet"]
        parcalar.append(_kart("Video arşivi", f"url('{dalga_uri(z, r, 700, 320, p, cfg.get('desen', 'dalga'))}')",
                              cfg["video_aciklama"] + " Video arşivi sekmesinden arama yapabilirsiniz.",
                              0, "uygun video", "", ""))
    return f"<div class='izgara'>{''.join(parcalar)}</div><div id='icerik'></div>"
