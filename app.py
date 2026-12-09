import hashlib
import html
import os
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import db
import ai_filter
import bildirim as notifier
import videolar
import json
import pwa
import site_tara
from urllib.parse import urlsplit
import oturum_deposu
import sosyal
import x_kaynak
import vitrin
import arayuz
import konular as kt
import dersler
import tasarim
import cografya
import tarayici
import zamanlayici
import metin_cek
from collector import collect
from sources import google_news, youtube_rss_bul

st.set_page_config(page_title="Ders İçerik Takip Uygulaması", page_icon="📡", layout="wide", initial_sidebar_state="collapsed")
db.init_db()
zamanlayici.baslat()      # otomatik tarama iş parçacığı (bir kez başlar; ayarlar Ayarlar sekmesinden)

# ------------------------------------------------------------------ görünüm
st.markdown("""
<style>
.block-container { padding-top: 2.2rem; max-width: 1180px; }
.skor { width: 54px; height: 54px; border-radius: 12px; display: flex; align-items: center;
        justify-content: center; font-size: 1.55rem; font-weight: 700; color: #fff; }
.skor-4 { background: #B3341F; } .skor-3 { background: #D4821A; }
.skor-2 { background: #1F7A8C; } .skor-1 { background: #8A99A6; }
.skor-etiket { font-size: .72rem; color: #5B7385; margin-top: 4px; text-align: center; width: 54px; }
.baslik a { color: #0F2A3A; font-weight: 650; font-size: 1.06rem; text-decoration: none; line-height: 1.35; }
.baslik a:hover { text-decoration: underline; }
.ozet { color: #243B4A; margin: .3rem 0 .55rem 0; line-height: 1.5; }
.chip { display: inline-block; padding: 2px 10px; border-radius: 999px; background: #E3ECF0;
        color: #2F5266; font-size: .78rem; margin: 0 6px 4px 0; }
.chip-kat { background: #D7EBEF; color: #135B69; font-weight: 600; }
.meta { color: #5B7385; font-size: .82rem; }
.kapak img { width: 100%; border-radius: 10px; display: block; }
.kapak .sure { position: relative; margin-top: -26px; margin-right: 6px; text-align: right; }
.kapak .sure span { background: rgba(0,0,0,.78); color: #fff; font-size: .72rem; padding: 1px 6px; border-radius: 4px; }
</style>
""", unsafe_allow_html=True)

def arka_plan_logo(yol="assets/logo.png", opaklik=0.05, boyut="min(60vmin, 560px)"):
    """assets/logo.png varsa sayfa arka planına çok hafif, tıklanamaz bir filigran olarak koyar."""
    import base64, os
    if not os.path.exists(yol):
        return
    with open(yol, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    mime = "image/png" if yol.lower().endswith(".png") else "image/jpeg"
    st.markdown(f"""<style>
    [data-testid="stAppViewContainer"]::before {{
        content: ""; position: fixed; inset: 0; z-index: 0; pointer-events: none;
        background: url(data:{mime};base64,{b64}) no-repeat center center;
        background-size: {boyut}; opacity: {opaklik};
    }}
    [data-testid="stMain"] {{ position: relative; z-index: 1; }}
    </style>""", unsafe_allow_html=True)


arka_plan_logo()
st.markdown(arayuz.css(), unsafe_allow_html=True)

KATEGORI_ADI = kt.KATEGORI_ETIKET
VIDEO_KAT_ADI = {"operasyon": "Operasyon / denetim", "haber": "Haber", "egitim": "Eğitim / belgesel", "diger": "Diğer"}


# ------------------------------------------------------------------ yardımcılar
def mesaj(tur, metin):
    st.session_state.setdefault("mesajlar", []).append((tur, metin))


def mesajlari_goster():
    for tur, metin in st.session_state.pop("mesajlar", []):
        getattr(st, tur)(metin)


def baslik_ayir(t):
    """Google Haberler başlıkları 'Haber - Yayıncı' biçiminde gelir."""
    t = t or ""
    if t.startswith("@"):
        return t, ""
    if " - " in t:
        b, y = t.rsplit(" - ", 1)
        if 0 < len(y) <= 40:
            return b.strip(), y.strip()
    return t, ""


def goreli(d):
    try:
        gun = (date.today() - date.fromisoformat(d)).days
    except Exception:
        return ""
    if gun <= 0:
        return "bugün"
    if gun == 1:
        return "dün"
    if gun < 30:
        return f"{gun} gün önce"
    return d


def skor_sinifi(p):
    return "skor-4" if p >= 9 else "skor-3" if p >= 7 else "skor-2" if p >= 4 else "skor-1"


def veriyi_yukle():
    kosul, kp = _kod_sorgusu("i.konu")
    if True:
        df = db.sorgu_df(
            "SELECT i.id, i.url, i.title, i.source, i.published, i.pub_date, i.score, i.ai_summary, "
            "COALESCE(u.durum, 'yeni') AS status, i.created_at, i.konu AS konu FROM items i "
            "LEFT JOIN user_items u ON u.item_id = i.id AND u.user_id = ? WHERE " + kosul, [UID] + kp)
    df["kategori"] = df["ai_summary"].map(lambda s: db.ozet_ayir(s)[0])
    df["ozet"] = df["ai_summary"].map(lambda s: db.ozet_ayir(s)[1])
    df["baslik"] = df["title"].map(lambda t: baslik_ayir(t)[0])
    df["yayinci"] = df["title"].map(lambda t: baslik_ayir(t)[1])
    df["yayinci_ad"] = df["yayinci"].where(df["yayinci"] != "", df["source"])
    df["pub_date"] = df["pub_date"].fillna(df["created_at"].str[:10])
    return df


def calistir(tara):
    """Elle tarama / puanlama. Otomatik tarama ile çakışmaz (ortak kilit); sonuç geçmişe yazılır."""
    if db.kilit_dolu_mu(f"tarama:{KONU}"):
        st.warning("Bu ders şu anda taranıyor (otomatik tarama olabilir). Bitince tekrar deneyin.")
        return
    with st.status("Çalışıyor...", expanded=True) as durum:
        bar = st.progress(0.0)
        durum.update(label="Kaynaklar taranıyor, yeni haberler puanlanıyor..." if tara else "Haberler puanlanıyor...")
        rapor = []
        s = tarayici.tara("elle" if tara else "puanlama", lambda y, t: bar.progress(min(1.0, y / t) if t else 1.0),
                          rapor, kaynaklari_tara=tara, puanla_azami=300, konu=KONU)
        for r in rapor:
            st.write(f"⚠️ {r['kaynak']}: okunamadı ({r['hata']})" if r["hata"]
                     else f"✅ {r['kaynak']}: {r['taranan']} kayıt, {r['yeni']} yeni")
        if s.get("atlandi"):
            durum.update(label="Başka bir tarama sürüyor", state="error")
            mesaj("warning", s["hata"])
        else:
            durum.update(label="Tamamlandı" if not s["hata"] else "Tamamlandı, uyarılarla",
                         state="complete" if not s["hata"] else "error")
            if tara:
                mesaj("success", f"Tarama bitti: {s['yeni']} yeni içerik bulundu.")
            if s["hata"]:
                mesaj("error", s["hata"])
            elif s["puanlanan"]:
                mesaj("success", f"{s['puanlanan']} haber puanlandı." + (f" {s['kalan']} haber sırada." if s["kalan"] else ""))
            if s["bildirilen"]:
                mesaj("info", f"Telegram'a {s['bildirilen']} önemli haber gönderildi.")
    st.rerun()


# ------------------------------------------------------------------ giriş ve kullanıcı
def oturum_ac(k, hatirla):
    st.session_state["kullanici"] = k
    if hatirla:
        token = db.oturum_olustur(k["id"])
        st.session_state["token"] = token         # tarayıcıya çerez olarak pwa.enjekte yazar (adres çubuğunda görünmez)


def cikis_yap():
    db.oturum_sil(st.session_state.get("token") or st.query_params.get("oturum"))
    for anahtar in list(st.session_state.keys()):
        if anahtar in ("kullanici", "token", "giris_kaynagi", "mesajlar", "konu", "_son_konu", "_yeni_ders", "_sh") or anahtar.startswith(("bulten", "sh_")):
            st.session_state.pop(anahtar, None)
    st.query_params.clear()


def giris_ekrani():
    st.markdown("<div style='height:5vh'></div>", unsafe_allow_html=True)
    _, orta, _ = st.columns([1, 1.5, 1])
    with orta:
        st.markdown("## 📡 Ders İçerik Takip Uygulaması")
        st.caption("Kendi dersinizi tanımlayın; mevzuat, haber ve videoları tek yerde, önem sırasına göre izleyin.")
        kayit_kodu = os.getenv("KAYIT_KODU", "")
        ilk_kurulum = not db.kullanicilari_getir()
        t_giris, t_kayit = st.tabs(["Giriş yap", "Kayıt ol"])
        with t_giris:
            with st.form("giris"):
                ad = st.text_input("Kullanıcı adı")
                parola = st.text_input("Parola", type="password")
                hatirla = st.checkbox("Beni 30 gün hatırla", value=True)
                git = st.form_submit_button("Giriş yap", type="primary", width="stretch")
            if git:
                k, hata = db.kullanici_dogrula(ad, parola)
                if k:
                    oturum_ac(k, hatirla)
                    st.rerun()
                st.error(hata)
        with t_kayit:
            if ilk_kurulum:
                st.info("Henüz kullanıcı yok. İlk kayıt olan kişi **yönetici** olur.")
            with st.form("kayit"):
                yad = st.text_input("Kullanıcı adı", help="3-30 karakter: harf, rakam, nokta, tire, alt çizgi")
                p1 = st.text_input("Parola", type="password", help="En az 8 karakter")
                p2 = st.text_input("Parola (tekrar)", type="password")
                kod = st.text_input("Kayıt kodu", type="password") if kayit_kodu else ""
                kayit = st.form_submit_button("Hesap oluştur", type="primary", width="stretch")
            if kayit:
                if p1 != p2:
                    st.error("Parolalar aynı değil.")
                elif kayit_kodu and kod != kayit_kodu:
                    st.error("Kayıt kodu hatalı.")
                else:
                    ok, m = db.kullanici_olustur(yad, p1)
                    if ok:
                        k, _ = db.kullanici_dogrula(yad, p1)
                        oturum_ac(k, True)
                        st.rerun()
                    st.error(m)
        st.caption("Bu panel resmî bir kurum sayfası değildir.")


if "kullanici" not in st.session_state:
    _tok = st.query_params.get("oturum") or st.context.cookies.get("hr_oturum")
    _k = db.oturum_kullanici(_tok)
    if _k:
        st.session_state["kullanici"] = _k
        st.session_state["token"] = _tok
        st.session_state["giris_kaynagi"] = "adres" if st.query_params.get("oturum") else "cerez"
if "kullanici" not in st.session_state:
    # Çerez sunucuya ulaşmıyorsa tarayıcının kendi deposundaki (localStorage) anahtara bakılır.
    _dep = oturum_deposu.oku()
    if isinstance(_dep, dict) and _dep.get("token"):
        _k2 = db.oturum_kullanici(_dep["token"])
        if _k2:
            st.session_state["kullanici"] = _k2
            st.session_state["token"] = _dep["token"]
            st.session_state["giris_kaynagi"] = "depo"
            st.rerun()
        oturum_deposu.sil()                    # geçersiz/silinmiş anahtarı temizle
if "kullanici" not in st.session_state:
    pwa.enjekte(None, temizle=bool(_tok))     # geçersiz/silinmiş saklı oturumu temizler
    giris_ekrani()
    st.stop()
pwa.enjekte(st.session_state.get("token"))
oturum_deposu.yaz(st.session_state.get("token"))

KULLANICI = st.session_state["kullanici"]
UID = KULLANICI["id"]
YONETICI = KULLANICI["yonetici"]
ENGELLI_LISTE = db.engelleri_getir(UID)
ENGELLI = {e.lower() for e in ENGELLI_LISTE}
DERSLER = dersler.kullanici_dersleri(UID)         # yalnızca bu kullanıcının dersleri; başkasınınkini görmez
KODLAR = [d["kod"] for d in DERSLER]
DERS_ADLARI = {d["kod"]: f"{d['cfg'].get('ikon', '📚')} {d['ad']}" for d in DERSLER}


def _kod_sorgusu(sutun):
    """Veri sorgularını kullanıcının derslerine kısıtlar: (SQL parçası, parametreler)."""
    if not KODLAR:
        return "0", []
    return f"{sutun} IN ({','.join('?' * len(KODLAR))})", list(KODLAR)


def durum_ata(item_id, durum):
    db.kd_ata(UID, item_id, durum)


def toplu_ata(idler, durum):
    db.kd_toplu(UID, idler, durum)


def video_fav_ata(video_id, deger):
    db.video_fav(UID, video_id, deger)


def kaynak_engelle(ad):
    db.engel_ekle(UID, ad)


def video_yukle(tum=False):
    kosul, kp = _kod_sorgusu("v.konu")
    if True:
        v = db.sorgu_df(
            "SELECT v.video_id, v.title, v.channel, v.published, v.views, v.duration, v.description, "
            "v.query, v.score, v.ai_summary, v.created_at, v.konu AS konu, "
            "CASE WHEN f.video_id IS NULL THEN 0 ELSE 1 END AS favori "
            "FROM videos v LEFT JOIN user_video_fav f ON f.video_id=v.video_id AND f.user_id=? WHERE " + kosul,
            [UID] + kp)
    v = v[~v["channel"].fillna("").str.lower().isin(ENGELLI)].copy()
    if not tum:
        v = v[v["konu"] == KONU].copy()
    v["kategori"] = v["ai_summary"].map(lambda x: db.ozet_ayir(x)[0])
    v["ozet"] = v["ai_summary"].map(lambda x: db.ozet_ayir(x)[1])
    return v


# ------------------------------------------------------------------ tam metin özeti ve haber kartı
_DERIN_YASAK = ("youtube.com", "youtu.be", "x.com/", "twitter.com/")
_GUVEN = {"yuksek": "Yüksek", "orta": "Orta", "dusuk": "Düşük"}
_METIN_TURU = {"mevzuat": "Mevzuat", "haber": "Haber", "duyuru": "Duyuru", "rapor": "Rapor", "diger": "Diğer"}


def derin_uygun(url):
    return not any(k in (url or "").lower() for k in _DERIN_YASAK)


def _md_hucre(x):
    return str(x).replace("|", "\\|").replace("\n", " ")


def _derin_md(baslik, url, kayit):
    v = kayit["veri"]
    sat = [f"# {baslik}", "", f"Kaynak: {kayit['url'] or url}", "",
           "> Yapay zekâ özetidir, hukuki görüş değildir. Karar vermeden önce kaynak metni okuyun.", "",
           "## Özet", v["ozet"], "", f"**Yürürlük / başlangıç:** {v['yururluk']}", ""]
    for baslik_, anahtar in (("Ne değişti", "ne_degisti"), ("Kimi etkiler", "kimi_etkiler"),
                             ("Yaptırımlar ve yükümlülükler", "yaptirim"), ("Yapılması gerekenler", "yapilmasi_gerekenler"),
                             ("İlgili mevzuat", "ilgili_mevzuat")):
        if v[anahtar]:
            sat += [f"## {baslik_}"] + [f"- {x}" for x in v[anahtar]] + [""]
    if v["onemli_tarihler"]:
        sat += ["## Önemli tarihler", "| Tarih | Açıklama |", "| --- | --- |"]
        sat += [f"| {_md_hucre(t['tarih'])} | {_md_hucre(t['aciklama'])} |" for t in v["onemli_tarihler"]] + [""]
    return "\n".join(sat)


def _derin_goster(kayit, baslik, url):
    v = kayit["veri"]
    kaynak = "bağlantıdan okundu" if kayit["kaynak"] == "baglanti" else "yapıştırılan metin"
    st.markdown(
        f"<span class='chip chip-kat'>{html.escape(_METIN_TURU.get(v['metin_turu'], 'Diğer'))}</span>"
        f"<span class='chip'>Güven: {_GUVEN.get(v['guven'], 'Orta')}</span>"
        f"<span class='chip'>{html.escape(kaynak)}</span>"
        f"<span class='meta'>{int(kayit['karakter'] or 0):,} karakter okundu".replace(",", ".") + "</span>",
        unsafe_allow_html=True)
    if v["uyari"] or v["guven"] == "dusuk":
        st.warning(v["uyari"] or "Metin eksik veya belirsiz olabilir; sonuçları kaynakla doğrulayın.")
    with st.container(border=True):
        st.markdown("**Özet**")
        st.write(v["ozet"])
    st.markdown(f"**Yürürlük / başlangıç:** {v['yururluk']}")
    for baslik_, anahtar in (("Ne değişti", "ne_degisti"), ("Kimi etkiler", "kimi_etkiler"),
                             ("Yaptırımlar ve yükümlülükler", "yaptirim"), ("Yapılması gerekenler", "yapilmasi_gerekenler"),
                             ("İlgili mevzuat", "ilgili_mevzuat")):
        if v[anahtar]:
            st.markdown(f"**{baslik_}**\n\n" + "\n".join(f"- {x}" for x in v[anahtar]))
    if v["onemli_tarihler"]:
        st.markdown("**Önemli tarihler**\n\n| Tarih | Açıklama |\n| --- | --- |\n" +
                    "\n".join(f"| {_md_hucre(t['tarih'])} | {_md_hucre(t['aciklama'])} |" for t in v["onemli_tarihler"]))
    st.caption("Bu özet yapay zekâ tarafından, yalnızca okunan metne dayanarak üretilmiştir ve hukuki görüş değildir. "
               "Karar vermeden önce kaynak metni mutlaka okuyun.")
    st.download_button("Özeti indir (.md)", _derin_md(baslik, url, kayit).encode("utf-8"),
                       f"ozet_{abs(hash(baslik)) % 100000}.md", "text/markdown", key=f"dind{abs(hash(baslik + url))}")


def _derin_uret(item_id, baslik, url, konu, metin=None):
    ai_filter.ortami_yenile()
    hata_mesaji, okuma_hatasi = None, False
    with st.status("Hazırlanıyor...", expanded=True) as durum:
        try:
            if metin is None:
                st.write("Sayfa indiriliyor ve okunuyor...")
                al = metin_cek.metin_al(url)
                metin, son_url, kaynak = al["metin"], al["url"], "baglanti"
            else:
                if len(metin.strip()) < 80:
                    raise metin_cek.MetinHata("Yapıştırılan metin çok kısa (en az birkaç cümle olmalı).")
                son_url, kaynak = url, "yapistirilan"
            st.write(f"{len(metin):,} karakter okundu. Yapay zekâ özetliyor...".replace(",", "."))
            veri, kullanilan = ai_filter.derin_ozet(metin, baslik, konu)
            db.derin_ozet_kaydet(item_id, veri, kaynak, son_url, kullanilan, ai_filter.model_adi())
            durum.update(label="Tamamlandı", state="complete")
        except metin_cek.MetinHata as e:
            durum.update(label="Metin okunamadı", state="error", expanded=False)
            hata_mesaji, okuma_hatasi = str(e), True
        except Exception as e:
            durum.update(label="Özet hazırlanamadı", state="error", expanded=False)
            hata_mesaji = str(e) if isinstance(e, ValueError) else ai_filter.hata_acikla(e)
    if hata_mesaji:                       # mesaj, katlanan kutunun dışında görünsün
        st.error(hata_mesaji)
        if okuma_hatasi:
            st.info("Haberi tarayıcıda açıp metni kopyalayın, üstteki 'Metni yapıştır' sekmesine bırakıp özetletin.")
        return
    st.rerun(scope="fragment")


@st.dialog("Tam metin özeti", width="large", on_dismiss="rerun")   # kapanınca kartlar yenilensin
def derin_ozet_penceresi(item_id, baslik, url, konu):
    st.markdown(f"**{baslik}**")
    st.caption(url)
    kayit = db.derin_ozet_getir(item_id)
    if kayit:
        _derin_goster(kayit, baslik, url)
        if st.button("Yeniden oluştur", key=f"dyeni{item_id}"):
            db.derin_ozet_sil(item_id)
            st.rerun(scope="fragment")
        return
    ai_filter.ortami_yenile()
    if not ai_filter.anahtar_var():
        st.error(f"{ai_filter.anahtar_adi()} bulunamadı. .env dosyasına ekleyip kaydedin.")
        return
    t1, t2 = st.tabs(["Bağlantıdan oku", "Metni yapıştır"])
    with t1:
        st.caption("Haberin sayfası (veya PDF'i) indirilip okunur. Sayfa abonelik duvarının arkasındaysa veya otomatik "
                   "erişimi engelliyorsa yan sekmeden metni yapıştırın.")
        git = st.button("Özeti hazırla", type="primary", key=f"dgit{item_id}")
    with t2:
        yapistirilan = st.text_area("Haber veya mevzuat metni", height=220, key=f"dmetin{item_id}",
                                    placeholder="Metni buraya yapıştırın...")
        git2 = st.button("Yapıştırılan metni özetle", key=f"dgit2{item_id}")
    if git:
        _derin_uret(item_id, baslik, url, konu)
    elif git2:
        _derin_uret(item_id, baslik, url, konu, metin=yapistirilan)


def _ayar_bool(anahtar, widget):
    db.ayar_yaz(anahtar, "1" if st.session_state.get(widget) else "0")


def _ayar_deger(anahtar, widget):
    db.ayar_yaz(anahtar, st.session_state.get(widget))


def _dk_etiketi(dk):
    return f"{dk} dakika" if dk < 60 else (f"{dk // 60} saat" if dk % 60 == 0 else f"{dk} dakika")


def _konum_kaydet(item_id, anahtar):
    db.konum_ata(item_id, st.session_state.get(anahtar, []))


def konum_duzelt(kutu, item_id, mevcut, onek):
    """Haberin konumunu elle değiştirmek için açılır pencere (kutu: bir sütun veya st)."""
    anahtar = f"{onek}yer{item_id}"
    with kutu.popover("📍 Konumu düzelt", width="stretch"):
        st.multiselect("Konumlar (en fazla 3)", [k for k, _ in cografya.yer_listesi()], default=mevcut, key=anahtar,
                       format_func=lambda k: cografya.YERLER[k]["ad"], max_selections=3)
        st.button("Kaydet", key=f"{onek}yerk{item_id}", on_click=_konum_kaydet, args=(item_id, anahtar))


def haber_karti(r, onek="", yerler=None):
    """Tek haber kartı. onek: aynı haber birden çok sekmede çıkınca eleman anahtarlarının çakışmaması için."""
    yayinci = r["yayinci"] or r["source"]
    ikon = ("🎬 " if "youtube" in str(r["url"]).lower()
            else "𝕏 " if ("x.com/" in str(r["url"]) or "twitter.com/" in str(r["url"])) else "")
    yer_chip = "".join(f"<span class='chip'>📍 {html.escape(cografya.YERLER[k]['ad'])}</span>" for k in (yerler or []))
    with st.container(border=True, key=f"{onek}hk{r['id']}"):
        c1, c2, c3 = st.columns([0.9, 8, 1.9])
        c1.markdown(f"<div class='skor {skor_sinifi(r['score'])}'>{int(r['score'])}</div>"
                    f"<div class='skor-etiket'>önem</div>", unsafe_allow_html=True)
        c2.markdown(
            f"<div class='baslik'><a href='{html.escape(r['url'], quote=True)}' target='_blank'>"
            f"{ikon}{html.escape(r['baslik'])}</a></div>"
            f"<div class='ozet'>{html.escape(r['ozet'])}</div>"
            f"<span class='chip chip-kat'>{html.escape(KATEGORI_ADI.get(r['kategori'], r['kategori']))}</span>"
            f"<span class='chip'>{html.escape(yayinci)}</span>{yer_chip}"
            f"<span class='meta'>{html.escape(goreli(r['pub_date']))}</span>",
            unsafe_allow_html=True)
        if derin_uygun(r["url"]):
            hazir = int(r["id"]) in DERIN_IDLERI
            if c2.button("✓ Tam metin özeti hazır" if hazir else "📄 Tam metin özeti", key=f"{onek}do{r['id']}",
                         type="tertiary", help="Haberin sayfasını okuyup yapılandırılmış özet çıkarır"):
                derin_ozet_penceresi(int(r["id"]), r["baslik"], r["url"], r["konu"])
        favori = r["status"] == "favori"
        c3.button("★ Favoriden çıkar" if favori else "☆ Favori", key=f"{onek}fav{r['id']}",
                  width="stretch", on_click=durum_ata, args=(r["id"], "yeni" if favori else "favori"))
        okundu = r["status"] == "okundu"
        c3.button("↩ Yeniye al" if okundu else "✓ Okundu", key=f"{onek}ok{r['id']}",
                  width="stretch", on_click=durum_ata, args=(r["id"], "yeni" if okundu else "okundu"))
        if r["yayinci"] or "x.com/" in str(r["url"]):
            c3.button("🚫 Engelle", key=f"{onek}eng{r['id']}", width="stretch",
                      on_click=kaynak_engelle, args=(r["yayinci_ad"],),
                      help=f"'{r['yayinci_ad']}' kaynağından gelen haberleri gizler. Profilim sekmesinden geri alabilirsiniz.")
        if yerler is not None:
            konum_duzelt(c3, int(r["id"]), list(yerler), onek)


# ------------------------------------------------------------------ yeni ders sihirbazı
def _sh():
    return st.session_state.setdefault("_sh", {"adim": 1, "ad": "", "tanim": "", "konular": "", "anahtar": "",
                                               "haric": "", "ing": False, "hata": ""})


def _sh_kaydet(adim):
    """O adımdaki alanları sihirbaz durumuna kopyalar (adım değişince alanlar ekrandan kalkar)."""
    sh, ss = _sh(), st.session_state
    if adim == 1:
        sh["ad"], sh["tanim"] = ss.get("sh_ad", "").strip(), ss.get("sh_tanim", "").strip()
    elif adim == 2:
        sh["konular"] = ss.get("sh_konular", "")
    elif adim == 3:
        sh["anahtar"], sh["haric"], sh["ing"] = ss.get("sh_anahtar", ""), ss.get("sh_haric", ""), bool(ss.get("sh_ing"))


def _sh_ileri(adim):
    _sh_kaydet(adim)
    sh = _sh()
    hata = ""
    if adim == 1 and len(sh["ad"]) < 2:
        hata = "Dersin adını yazın."
    elif adim == 1 and len(sh["tanim"]) < 5:
        hata = "Dersi bir iki cümleyle tanımlayın."
    elif adim == 2 and not tasarim._liste(sh["konular"]):
        hata = "En az bir konu yazın."
    sh["hata"] = hata
    if not hata:
        sh["adim"] = adim + 1


def _sh_geri(adim):
    _sh_kaydet(adim)
    _sh()["hata"] = ""
    _sh()["adim"] = adim - 1


def _sh_sablon():
    ad = st.session_state.get("sh_sablon")
    sb = tasarim.SABLONLAR.get(ad)
    if sb:
        sh = _sh()
        sh.update(ad=sb["ad"], tanim=sb["tanim"], konular=sb["konular"], anahtar=sb["anahtar"], haric=sb["haric"])
        for anahtar, deger in (("sh_ad", sb["ad"]), ("sh_tanim", sb["tanim"]), ("sh_konular", sb["konular"]),
                               ("sh_anahtar", sb["anahtar"]), ("sh_haric", sb["haric"])):
            st.session_state[anahtar] = deger


def _yeni_ders_ac():
    st.session_state["_yeni_ders"] = True


def _yeni_ders_kapat():
    st.session_state.pop("_yeni_ders", None)
    st.session_state.pop("_sh", None)


def ders_sihirbazi():
    """Öğretmenin dersini 4 adımda tanımladığı 'ileri, ileri' formu. Kaydedilince ders hesaba bağlanır ve
    sonraki girişlerde yeniden sorulmaz."""
    sh = _sh()
    adim = sh["adim"]
    st.markdown("<div style='height:2vh'></div>", unsafe_allow_html=True)
    _, orta, _ = st.columns([1, 2.2, 1])
    with orta:
        ust1, ust2 = st.columns([4, 1], vertical_alignment="center")
        ust1.markdown("## Yeni ders tanımla" if DERSLER else f"## Hoş geldiniz {KULLANICI['ad']}, dersinizi tanımlayalım")
        if DERSLER:
            ust2.button("Vazgeç", on_click=_yeni_ders_kapat, width="stretch")
        else:
            ust2.button("Çıkış yap", on_click=cikis_yap, width="stretch")
        st.caption("Dört kısa adım. Yapay zekâ, yazdıklarınıza göre dersinize özel bir panel (renkler, başlıklar, "
                   "kategoriler, kaynaklar ve puanlama ölçütleri) hazırlar. Bu ders yalnızca sizin hesabınızda görünür.")
        st.progress(adim / 4, text=f"Adım {adim} / 4")
        with st.container(border=True):
            if adim == 1:
                st.session_state.setdefault("sh_ad", sh["ad"])
                st.session_state.setdefault("sh_tanim", sh["tanim"])
                st.markdown("#### Dersiniz nedir?")
                st.text_input("Dersin adı", key="sh_ad", max_chars=60, placeholder="Örn. Deniz Turizmi, Akuakültür Hastalıkları")
                st.text_area("Dersi bir iki cümleyle tanımlayın", key="sh_tanim", height=110, max_chars=300,
                             placeholder="Örn. Yat ve tekne turizmi, marina işletmeciliği ve denizde güvenlik mevzuatı.")
                st.pills("İsterseniz hazır bir örnekle başlayın", list(tasarim.SABLONLAR), key="sh_sablon",
                         on_change=_sh_sablon, help="Alanları örnek bir dersle doldurur; sonra istediğiniz gibi değiştirebilirsiniz.")
            elif adim == 2:
                st.session_state.setdefault("sh_konular", sh["konular"])
                st.markdown("#### Dersin konuları")
                st.text_area("Her satıra bir konu yazın", key="sh_konular", height=190,
                             placeholder="Örn.\nYat ve tekne kiralama\nMarina işletmeciliği\nKruvaziyer turizmi\nDenizde güvenlik")
                st.caption(f"{len(tasarim._liste(st.session_state.get('sh_konular', '')))} konu. "
                           "Haberler bu konulara göre aranır ve puanlanır.")
            elif adim == 3:
                st.session_state.setdefault("sh_anahtar", sh["anahtar"])
                st.session_state.setdefault("sh_haric", sh["haric"])
                st.session_state.setdefault("sh_ing", sh["ing"])
                st.markdown("#### Anahtar kelimeler")
                st.text_area("Anahtar kelimeler (virgülle ayırın)", key="sh_anahtar", height=110,
                             placeholder="Örn. yat turizmi, marina, mavi bayrak, kruvaziyer, dalış")
                st.text_area("İlgilenmediğiniz içerik (isteğe bağlı)", key="sh_haric", height=80,
                             placeholder="Örn. tatil önerisi, otel kampanyası, magazin",
                             help="Bu konulardaki haberler düşük puan alır.")
                st.checkbox("Yabancı (İngilizce) kaynakları da tara", key="sh_ing")
            else:
                st.markdown("#### Özet")
                konular_l = tasarim._liste(sh["konular"], 12, 80)
                st.markdown(f"**{sh['ad']}**  \n{sh['tanim']}")
                st.markdown("**Konular:** " + "; ".join(konular_l))
                st.markdown("**Anahtar kelimeler:** " + (", ".join(tasarim._liste(sh["anahtar"], 25, 40)) or "—"))
                if sh["haric"].strip():
                    st.markdown("**İlgisiz sayılacak:** " + ", ".join(tasarim._liste(sh["haric"], 15, 40)))
                st.markdown("**Yabancı kaynaklar:** " + ("açık" if sh["ing"] else "kapalı"))
                st.info("Dersi oluşturunca yapay zekâ panelinizi tasarlar (10-30 saniye sürebilir). "
                        "Her şeyi sonra Ders ayarları sekmesinden değiştirebilirsiniz.")
        if sh["hata"]:
            st.error(sh["hata"])
        g, i = st.columns([1, 1.4])
        if adim > 1:
            g.button("← Geri", on_click=_sh_geri, args=(adim,), width="stretch")
        if adim < 4:
            i.button("İleri →", type="primary", on_click=_sh_ileri, args=(adim,), width="stretch")
        elif i.button("Dersi oluştur", type="primary", width="stretch"):
            form = {"ad": sh["ad"], "tanim": sh["tanim"], "konular": sh["konular"], "anahtar": sh["anahtar"],
                    "haric": sh["haric"], "ingilizce": sh["ing"]}
            with st.spinner("Yapay zekâ dersiniz için paneli tasarlıyor..."):
                try:
                    cfg, kaynaklar, uyari = tasarim.uret(form)
                    kod = dersler.olustur(UID, cfg, kaynaklar)
                except Exception as e:
                    st.error(f"Ders oluşturulamadı: {str(e)[:200]}")
                    st.stop()
            dersler.son_ders_ata(UID, kod)
            st.session_state["konu"] = kod
            _yeni_ders_kapat()
            mesaj("success", f"“{cfg['ad']}” dersi oluşturuldu ve {len(kaynaklar)} kaynak eklendi. "
                             "Haberleri görmek için sağ üstteki Bu dersi tara düğmesine basın.")
            if uyari:
                mesaj("warning", uyari)
            st.rerun()


if not DERSLER or st.session_state.get("_yeni_ders"):
    ders_sihirbazi()
    st.stop()

# ------------------------------------------------------------------ ders seçimi (son açılan ders hatırlanır)
if not st.session_state.get("konu"):
    _istenen = st.query_params.get("ders")
    st.session_state["konu"] = (st.session_state.get("_son_konu")
                                or (_istenen if _istenen in KODLAR else None)
                                or (dersler.son_ders(UID) if dersler.son_ders(UID) in KODLAR else None)
                                or KODLAR[0])
KONU = st.session_state["konu"]
if KONU not in KODLAR:
    KONU = st.session_state["konu"] = (dersler.son_ders(UID) if dersler.son_ders(UID) in KODLAR else KODLAR[0])
st.session_state["_son_konu"] = KONU
if dersler.son_ders(UID) != KONU:
    dersler.son_ders_ata(UID, KONU)
KONU_CFG = dersler.al(KONU)
KATEGORI_ADI = {**kt.KATEGORI_ETIKET, **KONU_CFG.get("kategori_etiket", {})}
st.query_params["ders"] = KONU
st.markdown(arayuz.tema_css(KONU_CFG), unsafe_allow_html=True)

# ------------------------------------------------------------------ veri
df_ham = veriyi_yukle()
df_hepsi = df_ham[~df_ham["yayinci_ad"].str.lower().isin(ENGELLI)]          # kullanıcının tüm dersleri (profil için)
df = df_hepsi[df_hepsi["konu"] == KONU]                                      # seçili ders
_SON30 = (date.today() - timedelta(days=30)).isoformat()
engel_gizlenen = int((df_ham["konu"] == KONU).sum()) - len(df)
puanli = df[df["score"].notna()].copy()
bekleyen = int(df["score"].isna().sum())
ONEMLI_30 = int(((puanli["score"] >= 7) & (puanli["status"] == "yeni") & (puanli["pub_date"] >= _SON30)).sum())
DERIN_IDLERI = db.derin_ozet_idleri()

# ------------------------------------------------------------------ başlık
with db.get_conn() as _c:
    _son_kayit = _c.execute("SELECT MAX(created_at) FROM items WHERE konu=?", (KONU,)).fetchone()[0] or ""
_kaynak_sayisi = len(db.kaynaklari_getir(True, KONU))
_sonraki_tarama = zamanlayici.sonraki_tarama()
if db.kilit_dolu_mu():
    _oto_metni = "Tarama çalışıyor"
elif _sonraki_tarama is None and db.postgres_mi():
    _oto_metni = "Otomatik tarama: sunucuda, birkaç saatte bir"      # GitHub Actions tarar (bkz. KURULUM_BULUT.md)
elif _sonraki_tarama is None:
    _oto_metni = "Otomatik tarama kapalı"
else:
    _oto_metni = ("Otomatik tarama açık · sonraki: birazdan" if _sonraki_tarama <= datetime.now() + timedelta(minutes=1)
                  else f"Otomatik tarama açık · sonraki: {_sonraki_tarama.strftime('%H:%M')}")
st.markdown(arayuz.ust_cubuk(_son_kayit, _kaynak_sayisi, _oto_metni), unsafe_allow_html=True)
with st.container(key="baslik"):
    _c1, _c2, _c3, _c4 = st.columns([3, 2.1, 2.1, 2.8], vertical_alignment="center")
    _c1.markdown(arayuz.logo_blogu(KONU_CFG['ad'], KONU_CFG), unsafe_allow_html=True)
    _c2.markdown(arayuz.bilgi("📰", "Bugün gelen haber", int((df["pub_date"] == date.today().isoformat()).sum())),
                 unsafe_allow_html=True)
    _c3.markdown(arayuz.bilgi("⭐", "Önemli ve yeni (7+, 30 gün)", ONEMLI_30), unsafe_allow_html=True)
    with _c4:
        _b1, _b2 = st.columns([1.5, 1], vertical_alignment="center")
        tara_btn = _b1.button("Bu dersi tara", type="primary", width="stretch",
                              help="Bu dersin aktif kaynaklarını tarar, yeni haberleri yapay zekâ ile puanlar.")
        with _b2.popover(f"👤 {KULLANICI['ad']}", width="stretch"):
            st.markdown(f"**{KULLANICI['ad']}**" + (" · yönetici" if YONETICI else ""))
            st.button("Çıkış yap", on_click=cikis_yap, width="stretch")

if tara_btn:
    calistir(tara=True)

mesajlari_goster()

if df.empty:
    st.info("Henüz içerik yok. Sağ üstteki **Bu dersi tara** düğmesiyle kaynakları taramaya başlayın.")

with st.container(key="konusecim"):
    _s1, _s2 = st.columns([8, 1.5], vertical_alignment="center")
    _s1.segmented_control("Ders", options=KODLAR, format_func=lambda k: DERS_ADLARI.get(k, k),
                          key="konu", label_visibility="collapsed")
    _s2.button("＋ Yeni ders", key="yeni_ders_btn", on_click=_yeni_ders_ac, width="stretch",
               help="Kendi dersinizi tanımlayın. Her ders kendi renk ve başlıklarıyla ayrı görünür.")

st.markdown(arayuz.hero(arayuz.ozel_haber(df), KONU, KONU_CFG)
            + arayuz.kartlar(df, video_yukle(), _kaynak_sayisi, KONU_CFG), unsafe_allow_html=True)

# ================================================================== HABERLER
def sekme_haber():
    bugun = date.today().isoformat()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Önemli ve yeni (7+, son 30 gün)", ONEMLI_30)
    k2.metric("Bugün gelen", int((df["pub_date"] == bugun).sum()))
    k3.metric("Favoriler", int((df["status"] == "favori").sum()))
    k4.metric("Puanlanmayı bekleyen", bekleyen)

    if bekleyen:
        w1, w2 = st.columns([5, 1.4], vertical_alignment="center")
        w1.warning(f"{bekleyen} haber henüz puanlanmadı. Puanlanana kadar listede görünmezler.")
        if w2.button("Şimdi puanla", width="stretch"):
            calistir(tara=False)

    f1, f2, f3, f4 = st.columns([2.3, 3.7, 1.5, 1.7])
    arama = f1.text_input("Ara", placeholder="Başlık veya özet içinde ara", label_visibility="collapsed")
    durum_sec = f2.segmented_control("Durum", ["Yeni", "Favoriler", "Okunanlar", "Hepsi"],
                                     default="Yeni", label_visibility="collapsed") or "Yeni"
    tarih_sec = f3.selectbox("Tarih", ["Son 3 gün", "Son 7 gün", "Son 30 gün", "Tümü"], index=2,
                             label_visibility="collapsed")
    sirala = f4.selectbox("Sıralama", ["Önem puanı", "En yeni"], label_visibility="collapsed")

    g1, g2, g3 = st.columns([2, 4.5, 1.5])
    min_puan = g1.slider("Minimum puan", 1, 10, 7)
    kats = sorted(k for k in puanli["kategori"].unique() if k)
    secili_kat = g2.pills("Kategori", kats, selection_mode="multi", default=kats,
                          format_func=lambda k: KATEGORI_ADI.get(k, k)) if kats else []
    adet = g3.selectbox("Listele", [20, 50, 100, 200], index=1)

    f = puanli[puanli["score"] >= min_puan]
    if secili_kat:
        f = f[f["kategori"].isin(secili_kat)]
    f = {"Yeni": f[f["status"] == "yeni"], "Favoriler": f[f["status"] == "favori"],
         "Okunanlar": f[f["status"] == "okundu"], "Hepsi": f}[durum_sec]
    gun = {"Son 3 gün": 3, "Son 7 gün": 7, "Son 30 gün": 30}.get(tarih_sec)
    tarih_gizli = 0
    if gun:
        onceki = len(f)
        f = f[f["pub_date"] >= (date.today() - timedelta(days=gun)).isoformat()]
        tarih_gizli = onceki - len(f)
    if arama:
        f = f[f["title"].str.contains(arama, case=False, na=False, regex=False)
              | f["ozet"].str.contains(arama, case=False, na=False, regex=False)]
    f = (f.sort_values(["score", "pub_date", "id"], ascending=False) if sirala.startswith("Önem")
         else f.sort_values(["pub_date", "score", "id"], ascending=False))
    toplam_uyan = len(f)
    f = f.head(adet)

    gizli = int((puanli["score"] < min_puan).sum())
    st.caption(f"{toplam_uyan} haber listeleniyor"
               + (f", {gizli} düşük puanlı haber gizli" if gizli else "")
               + (f", {tarih_gizli} haber seçili tarih aralığının dışında" if tarih_gizli else "") + ".")
    if tarih_gizli and not toplam_uyan:
        st.info(f"Bu filtrelerde {tarih_gizli} haber var ama yayın tarihleri “{tarih_sec}” dışında kalıyor. "
                "Yukarıdan tarih aralığını **Tümü** yapın.")

    if engel_gizlenen:
        st.caption(f"🚫 {engel_gizlenen} haber engellediğiniz kaynaklardan geldiği için gizli. Engelleri Profilim sekmesinden kaldırabilirsiniz.")
    if toplam_uyan:
        b1, b2, _ = st.columns([2.9, 2.6, 4.5])
        b1.button("Görünenleri okundu yap", on_click=toplu_ata,
                  args=(list(f["id"]), "okundu"), width="stretch")
        csv = f[["score", "kategori", "baslik", "yayinci", "pub_date", "ozet", "url"]].rename(columns={
            "score": "Puan", "kategori": "Kategori", "baslik": "Başlık", "yayinci": "Yayıncı",
            "pub_date": "Tarih", "ozet": "Özet", "url": "Bağlantı"}).to_csv(index=False).encode("utf-8-sig")
        b2.download_button("Excel için indir (CSV)", csv, "haberler.csv", "text/csv", width="stretch")
    elif not df.empty:
        st.info("Bu filtrelere uyan haber yok. Minimum puanı düşürmeyi, tarih aralığını genişletmeyi "
                "veya durumu **Hepsi** yapmayı deneyin.")

    for _, r in f.iterrows():
        haber_karti(r)

# ================================================================== VİDEO ARŞİVİ
def sekme_video():
    st.subheader("Video arşivi")
    st.caption("Geçmişte yayınlanmış örnek videoları dersinizin konularına göre YouTube'da "
               "arar ve arşive kaydeder. Bulunanlar saklanır, aynı aramayı tekrarlamanız gerekmez.")
    if not videolar.anahtar_var():
        st.warning("Arama için ücretsiz bir YouTube API anahtarı gerekiyor.")
        with st.expander("Anahtar nasıl alınır?"):
            st.markdown(
                "1. console.cloud.google.com adresine Google hesabınızla girin, yeni bir proje oluşturun.\n"
                "2. **APIs & Services → Library** bölümünde **YouTube Data API v3**'ü bulup **Enable** deyin.\n"
                "3. **APIs & Services → Credentials → Create credentials → API key** ile anahtar oluşturun.\n"
                "4. Proje klasöründeki `.env` dosyasına şu satırı ekleyip kaydedin:\n\n"
                "`YOUTUBE_API_KEY=AIza...`\n\n"
                "Ücretsiz kota günde yaklaşık 100 aramadır. Her konu için yapılan arama 1 aramadır.")

    hazir = videolar.hazir_konular(KONU)
    kayitli = db.ozel_aramalari_getir(KONU)
    # seçenek etiketi -> (arşiv etiketi, arama ifadesi, dil)
    secenekler = {k[0]: (k[0], k[1], k[2]) for k in hazir}
    for _kid, _ifade, _dil in kayitli:
        secenekler["🔎 " + _ifade] = (_ifade, _ifade, _dil)

    with st.form("video_ara"):
        konular = st.pills("Konular", list(secenekler), selection_mode="multi", default=[k[0] for k in hazir[:3]])
        ozel = st.text_input("Kendi arama kelimeleriniz (isteğe bağlı)",
                             placeholder="Örn. dinamitle avcılık denetim; kaçak ağ ele geçirildi",
                             help="Birden fazla arama için noktalı virgül (;) ile ayırın. Her biri ayrı aranır.")
        o1, o2 = st.columns([1, 2])
        ozel_dil = o1.selectbox("Kendi aramam için dil", ["Türkçe", "İngilizce"])
        kaydet = o2.checkbox("Kendi aramalarımı kaydet (sonraki sefer seçenek olarak çıksın)", value=True)
        v1, v2, v3 = st.columns([3, 2, 2])
        yillar = v1.slider("Yayın yılı aralığı", 2010, date.today().year, (2018, date.today().year))
        adet_v = v2.selectbox("Her konu için video", [25, 50, 100], index=1)
        sirala_v = v3.selectbox("Aramada sıralama", list(videolar.SIRALAMA))
        puanla_mi = st.checkbox("Bulunanları yapay zekâ ile değerlendir (alakasız videoları ayıklar)", value=True)
        ara_btn = st.form_submit_button("Ara ve arşive ekle", type="primary")

    if ara_btn:
        secilen = [secenekler[k] for k in (konular or []) if k in secenekler]
        kendi_etiketler = [s[0] for s in secilen if s[0] not in {h[0] for h in hazir}]   # kayıtlı kendi aramalar
        for ifade in [x.strip() for x in ozel.split(";") if x.strip()]:
            dil_kodu = "tr" if ozel_dil == "Türkçe" else "en"
            if all(ifade.lower() != s[1].lower() for s in secilen):
                secilen.append((ifade, ifade, dil_kodu))
            if ifade not in kendi_etiketler:
                kendi_etiketler.append(ifade)
            if kaydet:
                db.ozel_arama_ekle(KONU, ifade, dil_kodu)
        if not secilen:
            mesaj("error", "En az bir konu seçin ya da kendi arama ifadenizi yazın.")
        elif not videolar.anahtar_var():
            mesaj("error", "YOUTUBE_API_KEY bulunamadı. Yukarıdaki yönergeyle anahtarı .env dosyasına ekleyin.")
        else:
            with st.status("YouTube'da aranıyor...", expanded=True) as d:
                hata, yeni_toplam = None, 0
                for etiket, sorgu, dil in secilen:
                    try:
                        bulunan = videolar.ara(sorgu, adet_v, yillar[0], yillar[1],
                                               videolar.SIRALAMA[sirala_v], dil)
                    except videolar.YouTubeHata as e:
                        hata = str(e)
                        break
                    yeni = sum(1 for v in bulunan if db.video_kaydet(v, etiket, KONU))
                    yeni_toplam += yeni
                    st.write(f"✅ {etiket}: {len(bulunan)} video bulundu, {yeni} yeni")
                if hata:
                    d.update(label="Arama yarıda kaldı", state="error")
                    mesaj("error", hata)
                else:
                    d.update(label="Arama tamamlandı", state="complete")
                    mesaj("success", f"{yeni_toplam} yeni video arşive eklendi.")
                if puanla_mi and db.video_bekleyen_sayisi():
                    ai_filter.ortami_yenile()
                    if not ai_filter.anahtar_var():
                        mesaj("warning", f"{ai_filter.anahtar_adi()} yok, videolar değerlendirilmedi.")
                    else:
                        d.update(label="Videolar değerlendiriliyor...", state="running")
                        bar = st.progress(0.0)
                        sv = ai_filter.video_puanla_hepsi(
                            150, lambda y, t: bar.progress(min(1.0, y / t) if t else 1.0))
                        if sv["hata"]:
                            mesaj("error", f"{sv['puanlanan']} video değerlendirildi, sonra durdu: {sv['hata']}")
                        else:
                            mesaj("success", f"{sv['puanlanan']} video yapay zekâ ile değerlendirildi.")
                # kendi aramalarınızın sonuçları gizlenmesin: filtreyi o aramaya ve en düşük uygunluğa ayarla
                if not hata and kendi_etiketler:
                    st.session_state["v_min"] = 1
                    st.session_state["v_arama"] = kendi_etiketler[0] if len(kendi_etiketler) == 1 else "Tümü"
                    mesaj("info", "Kendi aramalarınızın sonuçları tümüyle listelenir. Yapay zekâ puanı düşük bulduklarını "
                                  "rozetlerinden ayırt edebilirsiniz.")
                elif not hata:
                    with db.get_conn() as _cn:
                        _gizli = _cn.execute(
                            f"SELECT COUNT(*) FROM videos WHERE konu=? AND score < ? AND query IN "
                            f"({','.join('?' * len(secilen))})",
                            [KONU, st.session_state.get("v_min", 7)] + [s[0] for s in secilen]).fetchone()[0]
                    if _gizli:
                        mesaj("info", f"{_gizli} video düşük uygunluk puanı nedeniyle listede gizli. Aşağıdaki "
                                      "'Düşük puanlıları da göster' düğmesiyle görebilirsiniz.")
        st.rerun()


    with st.expander("📱 Facebook ve Instagram videoları"):
        st.caption("Facebook ve Instagram kendi içinde herkese açık arama sunmadığından bağlantılar Brave Search "
                   "üzerinden bulunur. Yalnızca başlık, kısa açıklama ve bağlantı kaydedilir; videolar kendi "
                   "sayfalarında açılır. Giriş gerektiren ya da gizli paylaşımlar bulunamaz.")
        if not sosyal.anahtar_var():
            st.warning("Bunun için ücretsiz bir Brave Search API anahtarı gerekiyor (ayda yaklaşık 2.000 sorgu).")
            st.markdown(
                "1. api-dashboard.search.brave.com adresinde hesap açıp **Search** (ücretsiz) planını seçin.\n"
                "2. Anahtarı oluşturun ve `.env` dosyasına `BRAVE_API_KEY=...` satırı olarak ekleyip kaydedin.")
        with st.form("sosyal_ara"):
            s_konular = st.pills("Konular", list(secenekler), selection_mode="multi",
                                 default=[k[0] for k in hazir[:2]], key="sosyal_konular")
            s_ozel = st.text_input("Kendi arama kelimeleriniz (isteğe bağlı)", key="sosyal_ozel",
                                   help="Birden fazla arama için noktalı virgül (;) ile ayırın.")
            p1, p2, p3 = st.columns(3)
            s_plat = p1.multiselect("Platform", ["Facebook", "Instagram"], default=["Facebook", "Instagram"])
            s_zaman = p2.selectbox("Tarih", ["Hepsi", "Son 1 yıl", "Son 1 ay", "Son 1 hafta"])
            s_adet = p3.selectbox("Platform başına", [10, 20, 40], index=1)
            s_puanla = st.checkbox("Bulunanları yapay zekâ ile değerlendir", value=True, key="sosyal_puanla")
            s_btn = st.form_submit_button("Facebook/Instagram'da ara", type="primary")
        if s_btn:
            s_sec = [secenekler[k] for k in (s_konular or []) if k in secenekler]
            for ifade in [x.strip() for x in s_ozel.split(";") if x.strip()]:
                s_sec.append((ifade, ifade, "tr"))
            if not s_sec or not s_plat:
                mesaj("error", "En az bir konu ve bir platform seçin.")
            elif not sosyal.anahtar_var():
                mesaj("error", "BRAVE_API_KEY bulunamadı. Yukarıdaki yönergeyle ekleyin.")
            else:
                _z = {"Hepsi": None, "Son 1 yıl": "py", "Son 1 ay": "pm", "Son 1 hafta": "pw"}[s_zaman]
                hata, toplam = None, 0
                with st.status("Aranıyor...", expanded=True) as d:
                    for etiket, sorgu, dil in s_sec:
                        for pl in s_plat:
                            try:
                                bulunan = sosyal.ara(sorgu, pl.lower(), s_adet, _z, dil)
                            except sosyal.SosyalHata as e:
                                hata = str(e)
                                break
                            yeni = sum(1 for v in bulunan if db.video_kaydet(v, etiket, KONU))
                            toplam += yeni
                            st.write(f"✅ {etiket} · {pl}: {len(bulunan)} bağlantı, {yeni} yeni")
                        if hata:
                            break
                    if hata:
                        d.update(label="Arama yarıda kaldı", state="error")
                        mesaj("error", hata)
                    else:
                        d.update(label="Arama tamamlandı", state="complete")
                        mesaj("success", f"{toplam} yeni bağlantı arşive eklendi.")
                    if s_puanla and db.video_bekleyen_sayisi(KONU):
                        ai_filter.ortami_yenile()
                        if ai_filter.anahtar_var():
                            sv = ai_filter.video_puanla_hepsi(150, konu=KONU)
                            mesaj("error" if sv["hata"] else "success",
                                  sv["hata"] or f"{sv['puanlanan']} kayıt değerlendirildi.")
                    if not hata:
                        st.session_state["v_min"] = 1
                st.rerun()

    if kayitli:
        with st.expander(f"Kayıtlı aramalarım ({len(kayitli)})"):
            for _kid, _ifade, _dil in kayitli:
                k1, k2 = st.columns([8, 1.2], vertical_alignment="center")
                k1.write(f"🔎 {_ifade}  ·  {'Türkçe' if _dil == 'tr' else 'İngilizce'}")
                k2.button("🗑", key=f"os{_kid}", on_click=db.ozel_arama_sil, args=(_kid,), help="Kayıtlı aramayı sil")

    vdf = video_yukle()
    vdf["kategori"] = vdf["ai_summary"].map(lambda x: db.ozet_ayir(x)[0])
    vdf["ozet"] = vdf["ai_summary"].map(lambda x: db.ozet_ayir(x)[1])
    v_bekleyen = int(vdf["score"].isna().sum())

    st.divider()
    if vdf.empty:
        st.info("Arşiv boş. Yukarıdan bir konu seçip **Ara ve arşive ekle**'ye basın.")
    else:
        if v_bekleyen:
            vw1, vw2 = st.columns([5, 1.6], vertical_alignment="center")
            vw1.info(f"{v_bekleyen} video henüz değerlendirilmedi (rozetsiz görünürler).")
            if vw2.button("Şimdi değerlendir", width="stretch", key="vdeger"):
                ai_filter.ortami_yenile()
                if not ai_filter.anahtar_var():
                    mesaj("error", f"{ai_filter.anahtar_adi()} bulunamadı.")
                else:
                    with st.spinner("Videolar değerlendiriliyor..."):
                        sv = ai_filter.video_puanla_hepsi(150)
                    mesaj("error" if sv["hata"] else "success",
                          sv["hata"] or f"{sv['puanlanan']} video değerlendirildi.")
                st.rerun()

        q1, q2, q3, q4 = st.columns([3, 1.7, 1.7, 1.5])
        v_ara = q1.text_input("Arşivde ara", placeholder="Başlık, kanal veya özet", label_visibility="collapsed",
                              key="v_ara")
        v_sirala = q2.selectbox("Sırala", ["Uygunluk puanı", "En yeni", "En çok izlenen"],
                                label_visibility="collapsed", key="v_sirala")
        v_fav = q3.toggle("Yalnızca favoriler", key="v_fav")
        v_adet = q4.selectbox("Listele", [20, 50, 100], label_visibility="collapsed", key="v_adet")
        st.session_state.setdefault("v_min", 7)
        v_sorgular = sorted(q for q in vdf["query"].dropna().unique() if q)
        if st.session_state.get("v_arama", "Tümü") not in ["Tümü"] + v_sorgular:
            st.session_state["v_arama"] = "Tümü"
        st.session_state.setdefault("v_arama", "Tümü")
        r1, r2, r3 = st.columns([2, 3.6, 2.4])
        v_min = r1.slider("Minimum uygunluk", 1, 10, key="v_min")
        v_kats = sorted(k for k in vdf["kategori"].unique() if k)
        v_secili = r2.pills("Tür", v_kats, selection_mode="multi", default=v_kats, key="v_kat",
                            format_func=lambda k: VIDEO_KAT_ADI.get(k, k)) if v_kats else []
        v_arama_sec = r3.selectbox("Hangi aramadan", ["Tümü"] + v_sorgular, key="v_arama")

        kaynak_vdf = vdf if v_arama_sec == "Tümü" else vdf[vdf["query"] == v_arama_sec]
        gizli_dusuk = int((kaynak_vdf["score"] < v_min).sum())
        vf = kaynak_vdf[(kaynak_vdf["score"] >= v_min) | kaynak_vdf["score"].isna()]
        if v_secili:
            vf = vf[vf["kategori"].isin(v_secili) | (vf["kategori"] == "")]
        if v_fav:
            vf = vf[vf["favori"] == 1]
        if v_ara:
            vf = vf[vf["title"].str.contains(v_ara, case=False, na=False, regex=False)
                    | vf["channel"].str.contains(v_ara, case=False, na=False, regex=False)
                    | vf["ozet"].str.contains(v_ara, case=False, na=False, regex=False)]
        vf = {"Uygunluk puanı": vf.assign(_s=vf["score"].fillna(0)).sort_values(["_s", "published"], ascending=False),
              "En yeni": vf.sort_values("published", ascending=False),
              "En çok izlenen": vf.assign(_v=vf["views"].fillna(0)).sort_values("_v", ascending=False)}[v_sirala]
        s1, s2 = st.columns([6, 2], vertical_alignment="center")
        s1.caption(f"{len(vf)} video listeleniyor, arşivde toplam {len(vdf)} video var."
                   + (f" {gizli_dusuk} video 'Minimum uygunluk' ({v_min}) altında olduğu için gizli." if gizli_dusuk else ""))
        if gizli_dusuk:
            s2.button("Düşük puanlıları da göster", key="vhepsi", width="stretch",
                      on_click=lambda: st.session_state.update(v_min=1))
        vcsv = vf[["score", "kategori", "title", "channel", "published", "views", "ozet", "video_id"]].rename(columns={
            "score": "Puan", "kategori": "Tür", "title": "Başlık", "channel": "Kanal", "published": "Tarih",
            "views": "İzlenme", "ozet": "Özet", "video_id": "Video kimliği"}).to_csv(index=False).encode("utf-8-sig")
        st.download_button("Listeyi indir (CSV)", vcsv, "video_arsivi.csv", "text/csv")

        for _, v in vf.head(v_adet).iterrows():
            _sm = sosyal.sosyal_mi(v["video_id"])
            link = html.escape(v["video_id"], quote=True) if _sm else f"https://www.youtube.com/watch?v={v['video_id']}"
            _k = hashlib.sha1(v["video_id"].encode()).hexdigest()[:12] if _sm else v["video_id"]
            with st.container(border=True, key=f"vk{_k}"):
                c1, c2, c3 = st.columns([2.6, 6.6, 1.9])
                sure = f"<div class='sure'><span>{html.escape(v['duration'])}</span></div>" if v["duration"] else ""
                if _sm:
                    _pa = sosyal.platform_adi(v["video_id"])
                    c1.markdown(f"<div class='kapak'><a href='{link}' target='_blank' rel='noopener noreferrer' "
                                f"style='display:flex;align-items:center;justify-content:center;aspect-ratio:16/9;"
                                f"background:var(--lacivert);color:#fff;font-weight:700;text-decoration:none;"
                                f"border-radius:8px'>▶ {_pa}</a></div>", unsafe_allow_html=True)
                else:
                    c1.markdown(f"<div class='kapak'><a href='{link}' target='_blank'>"
                                f"<img src='https://i.ytimg.com/vi/{html.escape(v['video_id'])}/mqdefault.jpg'></a>{sure}</div>",
                                unsafe_allow_html=True)
                chips = ""
                if pd.notna(v["score"]):
                    chips += f"<span class='chip chip-kat'>Uygunluk {int(v['score'])}/10</span>"
                    chips += f"<span class='chip chip-kat'>{html.escape(VIDEO_KAT_ADI.get(v['kategori'], v['kategori']))}</span>"
                chips += f"<span class='chip'>{html.escape(v['channel'] or '')}</span>"
                izl = f" · {int(v['views']):,} izlenme".replace(",", ".") if pd.notna(v["views"]) else ""
                aciklama = v["ozet"] or (v["description"] or "")[:160]
                c2.markdown(
                    f"<div class='baslik'><a href='{link}' target='_blank'>{html.escape(v['title'])}</a></div>"
                    f"<div class='ozet'>{html.escape(aciklama)}</div>{chips}"
                    f"<span class='meta'>{html.escape(v['published'] or '')}{izl}</span>", unsafe_allow_html=True)
                fv = bool(v["favori"])
                c3.button("★ Favoriden çıkar" if fv else "☆ Favori", key=f"vf{_k}",
                          width="stretch", on_click=video_fav_ata, args=(v["video_id"], not fv))
                c3.button("🗑 Kaldır", key=f"vs{_k}", width="stretch",
                          on_click=db.video_sil, args=(v["video_id"], KONU))
                if v["channel"]:
                    c3.button("🚫 Engelle", key=f"ve{_k}", width="stretch",
                              on_click=kaynak_engelle, args=(v["channel"],),
                              help=f"'{v['channel']}' kanalını gizler. Profilim sekmesinden geri alabilirsiniz.")


# ================================================================== HARİTA
def _harita_renk(p):
    return [179, 52, 31, 215] if p >= 9 else [212, 130, 26, 215] if p >= 7 else [31, 122, 140, 215]


def sekme_harita():
    import math
    import pydeck as pdk
    st.subheader("Harita")
    st.caption("Haber metinlerindeki yer adları (körfez, liman, il, boğaz, göl) otomatik tanınır ve haritada gösterilir. "
               "Konumlar yaklaşık merkez noktalarıdır. Yanlış olanı haberin yanındaki '📍 Konumu düzelt' ile değiştirebilirsiniz.")
    db.konumlari_isle()
    if puanli.empty:
        st.info("Harita, haberler puanlandıktan sonra dolar.")
        return
    km = pd.DataFrame(db.konum_tablosu(), columns=["id", "yer", "konum_kaynagi"]).astype(
        {"id": "int64", "yer": "object", "konum_kaynagi": "object"})

    h1, h2, h3, h4 = st.columns([1.7, 3.3, 1.8, 2.2], vertical_alignment="bottom")
    h_min = h1.slider("Minimum puan", 1, 10, 6, key="h_min")
    kats = sorted(k for k in puanli["kategori"].unique() if k)
    varsayilan = ([k for k in ("olay", "denetim") if k in kats] or kats) if KONU == "deniz_kirliligi" else kats
    h_kat = h2.pills("Kategori", kats, selection_mode="multi", default=varsayilan, key=f"h_kat_{KONU}",
                     format_func=lambda k: KATEGORI_ADI.get(k, k)) if kats else []
    h_tarih = h3.selectbox("Dönem", ["Son 30 gün", "Son 90 gün", "Son 1 yıl", "Tümü"], index=1, key="h_tarih")
    h_deniz = h4.toggle("Genel deniz adlarını göster", key="h_deniz",
                        help="Karadeniz, Akdeniz gibi geniş adlar haritayı kalabalıklaştırır, varsayılan olarak gizlidir.")

    g = puanli[puanli["score"] >= h_min]
    if h_kat:
        g = g[g["kategori"].isin(h_kat)]
    gun = {"Son 30 gün": 30, "Son 90 gün": 90, "Son 1 yıl": 365}.get(h_tarih)
    if gun:
        g = g[g["pub_date"] >= (date.today() - timedelta(days=gun)).isoformat()]
    if g.empty:
        st.info("Bu filtrelere uyan haber yok. Minimum puanı düşürmeyi veya dönemi genişletmeyi deneyin.")
        return

    birlesik = g.merge(km, on="id", how="left")
    konumlu = birlesik[birlesik["yer"].notna()]
    if not h_deniz:
        konumlu = konumlu[konumlu["yer"].map(lambda k: cografya.YERLER[k]["tur"] != "deniz").astype(bool)]
    konumsuz_idler = set(g["id"]) - set(konumlu["id"])

    kayit = []
    for kod, grp in konumlu.groupby("yer"):
        y = cografya.YERLER[kod]
        en = grp.sort_values(["score", "pub_date"], ascending=False).iloc[0]
        adet, puan = int(grp["id"].nunique()), int(grp["score"].max())
        kayit.append(dict(kod=kod, ad=y["ad"], tur=cografya.TUR_ADI[y["tur"]], lat=y["lat"], lon=y["lon"], adet=adet,
                          puan=puan, en_iyi=en["baslik"][:110], renk=_harita_renk(puan),
                          yaricap=6000 + 4500 * math.sqrt(adet)))
    st.caption(f"{len(kayit)} bölgede {konumlu['id'].nunique()} haber işaretli · "
               f"{len(konumsuz_idler)} haberin konumu belirlenemedi.")

    secili = None
    if kayit:
        veri = pd.DataFrame(kayit)
        katman = pdk.Layer("ScatterplotLayer", data=veri, id="yerler", get_position="[lon, lat]",
                           get_radius="yaricap", radius_min_pixels=8, radius_max_pixels=42, get_fill_color="renk",
                           get_line_color=[255, 255, 255, 255], line_width_min_pixels=2, stroked=True,
                           pickable=True, auto_highlight=True)
        duz = os.getenv("HARITA_STIL", "").lower() == "duz"     # internet/harita karoları engelliyse düz zemin
        harita = pdk.Deck(
            layers=[katman], initial_view_state=pdk.ViewState(latitude=39.2, longitude=34.6, zoom=4.7),
            map_provider=None if duz else "carto", map_style=None if duz else "light",
            tooltip={"html": "<b>{ad}</b> ({tur})<br/>{adet} haber · en yüksek puan {puan}<br/><i>{en_iyi}</i>",
                     "style": {"backgroundColor": "#0B2535", "color": "white", "fontSize": "13px", "maxWidth": "320px"}})
        try:
            olay = st.pydeck_chart(harita, on_select="rerun", selection_mode="single-object",
                                   key=f"harita_{KONU}", height=540)
            nesneler = (olay.selection.objects or {}).get("yerler") or []
            secili = nesneler[0].get("kod") if nesneler else None
        except TypeError:                                   # eski Streamlit: tıklama seçimi yok
            st.pydeck_chart(harita, height=540)
        st.markdown(
            "<span class='chip' style='background:#F6DCD6;color:#8C2616'>● 9-10 puan</span>"
            "<span class='chip' style='background:#F8E7CF;color:#8A5410'>● 7-8 puan</span>"
            "<span class='chip' style='background:#D2E8ED;color:#135B69'>● altı</span>"
            "<span class='meta'>Daire büyüklüğü haber sayısını gösterir. Noktaya tıklayarak o bölgenin haberlerini görün.</span>",
            unsafe_allow_html=True)
        adlar = {r["kod"]: f"{r['ad']} ({r['adet']} haber)" for r in sorted(kayit, key=lambda r: -r["adet"])}
        sec = st.selectbox("Bölgeye göre filtrele", ["Tüm bölgeler"] + list(adlar), key=f"h_yer_{KONU}",
                           format_func=lambda k: k if k == "Tüm bölgeler" else adlar[k])
        secili = secili or (None if sec == "Tüm bölgeler" else sec)

        liste = konumlu[konumlu["yer"] == secili] if secili else konumlu
        liste = liste.sort_values(["score", "pub_date"], ascending=False).drop_duplicates("id").head(20)
        st.markdown(f"#### {cografya.YERLER[secili]['ad']} · {len(liste)} haber" if secili
                    else "#### Konumu bilinen haberler (puana göre ilk 20)")
        yer_haritasi = konumlu.groupby("id")["yer"].apply(list).to_dict()
        for _, r in liste.iterrows():
            haber_karti(r, onek="m", yerler=yer_haritasi.get(r["id"], []))
    else:
        st.info("Seçili filtrelerde konumu bilinen haber yok. Aşağıdan konumu elle atayabilir veya filtreleri gevşetebilirsiniz.")

    konumsuz = g[g["id"].isin(konumsuz_idler)].sort_values(["score", "pub_date"], ascending=False)
    with st.expander(f"Konumu belirlenemeyen haberler ({len(konumsuz)})"):
        st.caption("Metinde tanınan bir yer adı yok ya da yalnızca geniş bir deniz adı geçiyor. Konumu elle atayabilirsiniz.")
        for _, r in konumsuz.head(15).iterrows():
            ka, kb = st.columns([7, 2.4], vertical_alignment="center")
            ka.markdown(f"<div class='baslik'><a href='{html.escape(r['url'], quote=True)}' target='_blank'>"
                        f"{html.escape(r['baslik'])}</a></div><span class='meta'>puan {int(r['score'])} · "
                        f"{html.escape(goreli(r['pub_date']))}</span>", unsafe_allow_html=True)
            konum_duzelt(kb, int(r["id"]), [], "mk")
        if YONETICI:
            st.button("Konumları yeniden hesapla", key="konum_yeniden", on_click=db.konumlari_yeniden_hesapla,
                      help="Otomatik bulunan konumları siler ve yeniden çıkarır. Elle atadıklarınız korunur.")


# ================================================================== ÖNE ÇIKANLAR
def sekme_vitrin():
    ogeler = vitrin.sec(df, video_yukle(), etiket=KATEGORI_ADI)
    st.subheader(f"Merhaba {KULLANICI['ad']}, öne çıkanlar")
    if not ogeler:
        toplam, puanli_n = len(df), len(puanli)
        son7 = (date.today() - timedelta(days=7)).isoformat()
        yuksek_eski = int(((puanli["score"] >= 7) & (puanli["pub_date"] < son7)).sum()) if puanli_n else 0
        if toplam == 0:
            st.warning("Bu derse henüz hiç haber çekilmedi. Kaynaklar taranınca burada görünür.")
            if st.button("Şimdi tara", type="primary", key="vitrin_tara"):
                calistir(tara=True)
        elif puanli_n == 0:
            st.warning(f"{toplam} haber çekildi ama hiçbiri puanlanmadı; vitrin yalnızca puanlanmış haberleri gösterir."
                       + ("" if ai_filter.anahtar_var() else f" Puanlama için {ai_filter.anahtar_adi()} gerekiyor: .env dosyasına ekleyin."))
            if st.button("Şimdi puanla", type="primary", key="vitrin_puanla", disabled=not ai_filter.anahtar_var()):
                calistir(tara=False)
        else:
            st.info(f"{puanli_n} haber puanlandı ama son 7 günde yüksek puanlı (7+) yeni haber yok"
                    + (f"; {yuksek_eski} önemli haber daha eski tarihli" if yuksek_eski else "")
                    + (f". {bekleyen} haber hâlâ puanlanmayı bekliyor." if bekleyen else ".")
                    + " Hepsini Haberler sekmesinden, tarih aralığını Tümü yaparak görebilirsiniz.")
        return
    n_h = sum(1 for o in ogeler if o["tip"] == "haber")
    n_v = len(ogeler) - n_h
    st.caption(f"Son 7 günde sizin için öne çıkan {n_h} haber ve {n_v} video. Kartları sağa sola kaydırarak gezin, "
               "karta tıklayınca kaynağı açılır.")
    govde = vitrin.html_olustur(ogeler)
    if hasattr(st, "iframe"):           # yeni Streamlit sürümleri
        st.iframe(govde, height=400)
    else:                               # eski sürümler
        components.html(govde, height=400)
    st.caption("Tüm haberleri filtreleyerek görmek için Haberler sekmesine geçin.")


# ================================================================== PROFİL
@st.cache_data(ttl=3600, show_spinner=False)
def _telegram_bot_adi():
    return notifier.bot_kullanici()


def sekme_profil():
    st.subheader(f"Profilim: {KULLANICI['ad']}")
    st.caption("Favorileriniz ve engelleriniz tüm derslerde ortaktır.")
    vdf = video_yukle(tum=True)
    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Favori haber", int((df_hepsi["status"] == "favori").sum()))
    p2.metric("Okuduğum haber", int((df_hepsi["status"] == "okundu").sum()))
    p3.metric("Favori video", int((vdf["favori"] == 1).sum()))
    p4.metric("Engellediğim kaynak", len(ENGELLI_LISTE))

    st.markdown("#### Favori haberlerim")
    fav = df_hepsi[df_hepsi["status"] == "favori"].sort_values("pub_date", ascending=False)
    if fav.empty:
        st.caption("Henüz favori haber yok. Haber kartlarındaki ☆ Favori düğmesiyle ekleyebilirsiniz.")
    for _, r in fav.head(50).iterrows():
        a, b = st.columns([8, 1.6], vertical_alignment="center")
        a.markdown(f"<div class='baslik'><a href='{html.escape(r['url'], quote=True)}' target='_blank'>"
                   f"{html.escape(r['baslik'])}</a></div>"
                   f"<span class='meta'>{html.escape(kt.al(r['konu'])['ad'])} · {html.escape(r['yayinci'] or r['source'])} · {html.escape(goreli(r['pub_date']))}</span>",
                   unsafe_allow_html=True)
        b.button("Kaldır", key=f"pf{r['id']}", on_click=durum_ata, args=(r["id"], "yeni"), width="stretch")

    favv = vdf[vdf["favori"] == 1]
    if not favv.empty:
        st.markdown("#### Favori videolarım")
        for _, v in favv.iterrows():
            a, b = st.columns([8, 1.6], vertical_alignment="center")
            _fl = (html.escape(v['video_id'], quote=True) if sosyal.sosyal_mi(v['video_id'])
                   else f"https://www.youtube.com/watch?v={html.escape(v['video_id'])}")
            a.markdown(f"<div class='baslik'><a href='{_fl}' "
                       f"target='_blank' rel='noopener noreferrer'>🎬 {html.escape(v['title'])}</a></div>"
                       f"<span class='meta'>{html.escape(v['channel'] or '')}</span>", unsafe_allow_html=True)
            b.button("Kaldır", key=f"pv{hashlib.sha1(v['video_id'].encode()).hexdigest()[:12]}", on_click=video_fav_ata, args=(v["video_id"], False),
                     width="stretch")

    st.markdown("#### Engellediğim kaynaklar")
    if not ENGELLI_LISTE:
        st.caption("Engellenmiş kaynak yok. Haber veya video kartındaki 🚫 Engelle düğmesiyle beğenmediğiniz "
                   "kaynakları gizleyebilirsiniz. Engeller yalnızca sizin hesabınızı etkiler.")
    for ad in ENGELLI_LISTE:
        a, b = st.columns([8, 1.6], vertical_alignment="center")
        a.write(f"🚫 {ad}")
        b.button("Engeli kaldır", key=f"ek{ad}", on_click=db.engel_kaldir, args=(UID, ad), width="stretch")

    st.divider()
    st.markdown("#### 🔔 Bildirimler")
    _tg_var, _ep_var = notifier.bot_hazir(), notifier.eposta_hazir()
    if not (_tg_var or _ep_var):
        st.info("Bildirimler henüz kurulmadı. Yönetici Telegram botunu ya da Gmail gönderici hesabını tanımlayınca burada açılır.")
    else:
        st.caption("Derslerinizdeki önemli haberler, tarama sırasında telefonunuza ya da e-posta kutunuza gelir. "
                   "Uygulamada oturum açık olmanız gerekmez.")
        if _tg_var:
            _bot = _telegram_bot_adi()
            with st.expander("Telegram nasıl kurulur? (2 dakika)"):
                st.markdown(
                    "1. Telegram'ı telefonunuza kurun ve hesap açın.\n"
                    + (f"2. [@{_bot}](https://t.me/{_bot}) botunu açıp **Başlat**'a basın.\n" if _bot
                       else "2. Yöneticinizden botun adını isteyip açın ve **Başlat**'a basın.\n")
                    + "3. Telegram'da **@userinfobot**'u açıp **Başlat**'a basın. Size bir sayı (Id) verir.\n"
                    "4. O sayıyı aşağıdaki kutuya yazıp **Kaydet**'e basın, sonra **Test mesajı gönder**'e basın.")
        _chat0 = db.kullanici_ayar_oku(UID, "tg_chat") or ""
        _tg_acik0 = db.kullanici_ayar_oku(UID, "tg_acik") == "1"
        _ep0 = db.kullanici_ayar_oku(UID, "ep_adres") or ""
        _ep_acik0 = db.kullanici_ayar_oku(UID, "ep_acik") == "1"
        with st.form("bildirim_profil"):
            _chat, _tg_acik, _ep, _ep_acik = _chat0, _tg_acik0, _ep0, _ep_acik0
            if _tg_var:
                _chat = st.text_input("Telegram sohbet numaranız (Id)", value=_chat0, placeholder="örn. 123456789")
                _tg_acik = st.checkbox("Telegram'a gönder", value=_tg_acik0)
            if _ep_var:
                _ep = st.text_input("E-posta adresiniz", value=_ep0, placeholder="ornek@gmail.com")
                _ep_acik = st.checkbox("E-postaya gönder (her taramada tek özet e-posta)", value=_ep_acik0)
            _min = st.slider("Bildirim için minimum puan", 5, 10, int(db.kullanici_ayar_oku(UID, "tg_min") or 8))
            _kaydet = st.form_submit_button("Kaydet")
        if _kaydet:
            _chat, _ep = _chat.strip(), _ep.strip()
            if _tg_var and (_tg_acik or _chat) and not notifier.chat_gecerli_mi(_chat):
                st.error("Telegram sohbet numarası yalnızca rakamlardan oluşmalı (örn. 123456789). "
                         "Numarayı @userinfobot'tan alın.")
            elif _ep_var and (_ep_acik or _ep) and not notifier.eposta_gecerli_mi(_ep):
                st.error("E-posta adresi geçerli görünmüyor (örn. ornek@gmail.com).")
            else:
                db.kullanici_ayar_yaz(UID, "tg_min", _min)
                if _tg_var:
                    db.kullanici_ayar_yaz(UID, "tg_chat", _chat)
                if _ep_var:
                    db.kullanici_ayar_yaz(UID, "ep_adres", _ep)
                if (_tg_acik and not _tg_acik0) or (_ep_acik and not _ep_acik0):
                    db.kullanici_haberlerini_bildirildi_say(UID)   # eski haberler için mesaj yağmasın
                if _tg_var:
                    db.kullanici_ayar_yaz(UID, "tg_acik", "1" if _tg_acik else "0")
                if _ep_var:
                    db.kullanici_ayar_yaz(UID, "ep_acik", "1" if _ep_acik else "0")
                st.success("Kaydedildi." + (" Bundan sonraki taramalarda önemli yeni haberler size gelir."
                                           if (_tg_acik or _ep_acik) else ""))
        _t = st.columns(2)
        if _tg_var and _t[0].button("Telegram test mesajı", key="tg_profil_test",
                                    disabled=not notifier.chat_gecerli_mi(_chat0)):
            ok, m = notifier.gonder("🐟 Ders İçerik Takip Uygulaması test mesajı: bildirimler çalışıyor.", chat=_chat0)
            (st.success if ok else st.error)(m)
        if _ep_var and _t[1].button("E-posta test mesajı", key="ep_profil_test",
                                    disabled=not notifier.eposta_gecerli_mi(_ep0)):
            ok, m = notifier.eposta_gonder(_ep0, "Ders İçerik Takip Uygulaması test e-postası",
                                           "Ders İçerik Takip Uygulaması test e-postası: bildirimler çalışıyor.",
                                           "<p>Ders İçerik Takip Uygulaması test e-postası: bildirimler çalışıyor.</p>")
            (st.success if ok else st.error)(m)
        st.caption("Test düğmeleri için önce adresinizi/numaranızı kaydedin. E-posta spam klasörüne düşerse "
                   "\"spam değil\" olarak işaretleyin.")

    st.divider()
    st.markdown("#### Giriş hatırlama")
    _kay = st.session_state.get("giris_kaynagi")
    if _kay in ("cerez", "depo", "adres"):
        st.success("✅ Bu cihaz hatırlanıyor: siteyi kapatıp açınca şifre sormaz (30 gün).")
    elif st.session_state.get("token"):
        st.info("Bu cihaza kaydedildi. Siteyi tamamen kapatıp yeniden açtığınızda şifre sormazsa hatırlıyor demektir. "
                "Yine sorarsa bana bildirin.")
    else:
        st.warning("Bu oturumda \"Beni 30 gün hatırla\" işaretli değildi. Çıkış yapıp işaretleyerek girin.")

    with st.expander("Hâlâ şifre soruyorsa: kişisel giriş bağlantısı"):
        st.markdown("Bu bağlantı **şifre gibidir**: açan kişi hesabınıza girer. Kimseyle paylaşmayın, ekran görüntüsüne almayın. "
                    "Telefonda bağlantıyı açıp **Ana Ekrana Ekle** derseniz uygulama her açılışta şifresiz girer.")
        if st.button("Bağlantı oluştur (90 gün geçerli)", key="kb_olustur"):
            st.session_state["_kb"] = db.oturum_olustur(UID, gun=90)
        if st.session_state.get("_kb"):
            _ad = urlsplit(st.context.url)
            _taban = f"{_ad.scheme}://{_ad.netloc}" if _ad.netloc else ""
            st.code(f"{_taban}/?oturum={st.session_state['_kb']}", language=None)
            st.caption("Kutunun sağ üstündeki simgeyle kopyalayıp Safari ya da Chrome'da açın, sonra ana ekrana ekleyin.")
        if st.button("Bu hesabın tüm bağlantı ve saklı oturumlarını iptal et", key="kb_iptal"):
            db.oturum_hepsini_sil(UID)
            cikis_yap()
            st.rerun()

    st.divider()
    st.markdown("#### Parolayı değiştir")
    with st.form("parola_degistir", clear_on_submit=True):
        eski = st.text_input("Mevcut parola", type="password")
        yeni = st.text_input("Yeni parola (en az 8 karakter)", type="password")
        yeni2 = st.text_input("Yeni parola (tekrar)", type="password")
        degistir_btn = st.form_submit_button("Parolayı değiştir")
    if degistir_btn:
        if yeni != yeni2:
            st.error("Yeni parolalar aynı değil.")
        else:
            ok, m = db.parola_degistir(UID, eski, yeni)
            if ok:
                st.success(m + " Diğer cihazlardaki oturumlar kapatıldı; bu oturum devam ediyor.")
            else:
                st.error(m)

# ================================================================== ANALİZ
def sekme_analiz():
    if puanli.empty:
        st.info("Grafikler, haberler puanlandıktan sonra burada görünür.")
    else:
        a1, a2 = st.columns(2)
        with a1:
            st.subheader("Puan dağılımı")
            st.caption("Filtrenin ne kadarını elediğini gösterir. 7 ve üzeri önemli sayılır.")
            st.bar_chart(puanli["score"].value_counts().reindex(range(1, 11), fill_value=0), color="#1F7A8C")
        with a2:
            st.subheader("Kategoriler")
            st.bar_chart(puanli["kategori"].map(lambda k: KATEGORI_ADI.get(k, k)).value_counts(), color="#1F7A8C")
        a3, a4 = st.columns(2)
        son30 = puanli[puanli["pub_date"] >= (date.today() - timedelta(days=30)).isoformat()]
        with a3:
            st.subheader("Günlük önemli haber sayısı")
            st.caption("Son 30 gün, puanı 7 ve üzeri olanlar.")
            onemli = son30[son30["score"] >= 7].groupby("pub_date").size()
            st.bar_chart(onemli, color="#1F7A8C") if len(onemli) else st.write("Bu aralıkta önemli haber yok.")
        with a4:
            st.subheader("Önemli haber getiren yayıncılar")
            yay = puanli[(puanli["score"] >= 7)]
            yay = yay.assign(y=yay["yayinci"].where(yay["yayinci"] != "", yay["source"]))
            top = yay["y"].value_counts().head(10)
            st.bar_chart(top, color="#1F7A8C") if len(top) else st.write("Henüz veri yok.")

# ================================================================== GÜNLÜK ÖZET
def sekme_ozet():
    st.subheader("Günlük bülten")
    st.write("Son 3 günün önemli haberlerini yapay zekâ tek bir okunabilir bültene çevirir.")
    ozet_gun = st.segmented_control("Aralık", ["Son 1 gün", "Son 3 gün", "Son 7 gün"],
                                    default="Son 3 gün") or "Son 3 gün"
    gun_n = {"Son 1 gün": 1, "Son 3 gün": 3, "Son 7 gün": 7}[ozet_gun]
    aday = puanli[(puanli["score"] >= 7) &
                  (puanli["pub_date"] >= (date.today() - timedelta(days=gun_n)).isoformat())]
    aday = aday.sort_values(["score", "pub_date"], ascending=False).head(25)
    st.caption(f"Bültende {len(aday)} önemli haber kullanılacak.")
    if st.button("Bülteni hazırla", type="primary", disabled=aday.empty):
        ai_filter.ortami_yenile()
        try:
            with st.spinner("Bülten hazırlanıyor..."):
                satirlar = [(r["baslik"], r["ozet"], int(r["score"]), r["kategori"], r["url"])
                            for _, r in aday.iterrows()]
                st.session_state[f"bulten_{KONU}"] = ai_filter.gunluk_ozet(satirlar, KONU)
        except Exception as e:
            st.error(ai_filter.hata_acikla(e))
    if aday.empty:
        st.info("Seçilen aralıkta puanı 7 ve üzeri haber yok.")
    if st.session_state.get(f"bulten_{KONU}"):
        with st.container(border=True):
            st.markdown(st.session_state[f"bulten_{KONU}"])
        st.download_button("Bülteni indir (.md)", st.session_state[f"bulten_{KONU}"].encode("utf-8"),
                           "bulten.md", "text/markdown")

# ================================================================== DERS AYARLARI
def sekme_ders():
    f = KONU_CFG["form"]
    st.subheader(f"{KONU_CFG.get('ikon', '📚')} {KONU_CFG['ad']}: ders ayarları")
    st.caption("Bu ders yalnızca sizin hesabınızda görünür; başka öğretmenler göremez. Konuları ve anahtar kelimeleri "
               "değiştirebilir, paneli yapay zekâya yeniden tasarlatabilir ya da dersi silebilirsiniz.")
    if not KONU_CFG.get("sistem_otomatik"):
        st.info("Bu ders hazır (elle yazılmış) puanlama ölçütleriyle çalışıyor. Konuları değiştirmeniz ölçütleri etkilemez; "
                "aşağıdan tasarımı yeniden ürettirirseniz ölçütler konularınızdan otomatik kurulur.")
    with st.form("ders_duzenle"):
        ad = st.text_input("Dersin adı", f["ad"], max_chars=60)
        tanim = st.text_area("Tanım", f["tanim"], height=90, max_chars=300)
        konular_m = st.text_area("Konular (her satıra bir tane)", "\n".join(f["konular"]), height=150)
        anahtar_m = st.text_area("Anahtar kelimeler (virgülle)", ", ".join(f["anahtar"]), height=90)
        haric_m = st.text_area("İlgisiz sayılacak içerik (virgülle)", ", ".join(f["haric"]), height=70)
        ing = st.checkbox("Yabancı (İngilizce) kaynakları da tara", value=f["ingilizce"])
        yeni_kaynak = st.checkbox("Bu bilgilere göre yeni kaynaklar da ekle (mevcut kaynaklar silinmez)")
        kaydet = st.form_submit_button("Değişiklikleri kaydet", type="primary")
    if kaydet:
        yeni_form = tasarim.temiz_form({"ad": ad, "tanim": tanim, "konular": konular_m, "anahtar": anahtar_m,
                                        "haric": haric_m, "ingilizce": ing})
        hata = tasarim.form_hatasi(yeni_form)
        if hata:
            mesaj("error", hata)
        else:
            dersler.cfg_kaydet(KONU, tasarim.formu_isle(KONU_CFG, yeni_form))
            eklenen = 0
            if yeni_kaynak:
                eklenen = sum(db.kaynak_ekle(k["name"], k["url"], k["kind"], KONU) for k in tasarim.kaynak_listesi(yeni_form))
            mesaj("success", "Ders güncellendi." + (f" {eklenen} yeni kaynak eklendi." if eklenen else ""))
        st.rerun()

    st.divider()
    st.markdown("#### Paneli yeniden tasarlat")
    st.caption("Yapay zekâ renkleri, başlıkları, deseni, kartları ve arama ifadelerini bu dersin bilgilerine göre yeniden önerir. "
               "Kategoriler ve eski puanlar korunur. Beğenmezseniz tekrar deneyebilirsiniz.")
    if st.button("Yapay zekâ ile yeniden tasarla"):
        with st.spinner("Yapay zekâ paneli yeniden tasarlıyor..."):
            try:
                yeni_cfg, _, uyari = tasarim.uret(f, mevcut=KONU_CFG)
                dersler.cfg_kaydet(KONU, yeni_cfg)
                mesaj("warning" if uyari else "success", uyari or "Panel yeniden tasarlandı.")
            except Exception as e:
                mesaj("error", f"Tasarlanamadı: {str(e)[:200]}")
        st.rerun()

    st.divider()
    st.markdown("#### Yeni ders")
    st.button("＋ Başka bir ders tanımla", on_click=_yeni_ders_ac, key="yeni_ders_ayar")

    st.divider()
    st.markdown("#### Dersi sil")
    st.caption("Dersin haberleri, videoları, kaynakları ve favori işaretleri kalıcı olarak silinir. Geri alınamaz.")
    onay = st.checkbox(f"“{KONU_CFG['ad']}” dersini ve tüm verilerini silmek istiyorum", key="ders_sil_onay")
    if st.button("Dersi sil", disabled=not onay):
        dersler.sil(KONU)
        for anahtar in ("konu", "_son_konu"):
            st.session_state.pop(anahtar, None)
        st.query_params.pop("ders", None)
        mesaj("info", "Ders silindi.")
        st.rerun()


# ================================================================== KAYNAKLAR
def sekme_kaynak():
    st.subheader("İzlenen kaynaklar")
    st.caption(f"Ders: **{KONU_CFG['ad']}**. Kapattığınız kaynak taranmaz. Eklediğiniz kaynak bu derse bağlanır; "
               "YouTube kanalı ve RSS adresi de ekleyebilirsiniz. Başka dersinizin kaynaklarını görmek için yukarıdan dersi değiştirin.")
    sayim = df["source"].value_counts().to_dict()
    ikonlar = {"haber": "📰", "resmi": "🏛️", "youtube": "🎬", "rss": "📡", "x": "𝕏", "site": "🌐"}

    def _kaynak_ac_kapat(id_):
        db.kaynak_durum(id_, st.session_state[f"kt{id_}"])

    for k in db.kaynaklari_getir(konu=KONU):
        c = st.columns([0.5, 4, 1.4, 1.2, 0.8], vertical_alignment="center")
        c[0].write(ikonlar.get(k["kind"], "📡"))
        c[1].markdown(f"**{html.escape(k['name'])}**")
        c[2].caption(f"{sayim.get(k['name'], 0)} kayıt")
        c[3].toggle("Aktif", value=bool(k["active"]), key=f"kt{k['id']}",
                    on_change=_kaynak_ac_kapat, args=(k["id"],))
        c[4].button("🗑", key=f"ks{k['id']}", help="Kaynağı sil", on_click=db.kaynak_sil, args=(k["id"],))

    st.divider()
    st.subheader("Kaynakları genişlet")
    st.caption("Yapay zekâ dersinizin konularına göre yeni haber, mevzuat ve kurum kaynakları önerir. Var olanlar silinmez, "
               "aynı olanlar tekrar eklenmez. Önerileri yukarıdaki listeden kapatabilir veya silebilirsiniz.")
    if st.button("Yapay zekâ ile kaynak öner ve ekle"):
        f = KONU_CFG["form"]
        with st.spinner("Kaynaklar aranıyor..."):
            try:
                ham = tasarim.ai_ham(f, KONU_CFG)
                uyari = ""
            except Exception as e:
                ham, uyari = {}, str(e)[:150]
            eklenen = sum(db.kaynak_ekle(k["name"], k["url"], k["kind"], KONU) for k in tasarim.kaynak_listesi(f, ham))
        mesaj("success", f"{eklenen} yeni kaynak eklendi.")
        if uyari:
            mesaj("warning", f"Yapay zekâ önerisi alınamadı ({uyari}); yalnızca konularınızdan türetilen kaynaklar eklendi.")
        st.rerun()

    st.divider()
    st.subheader("Türkçe kurum sitelerini yapay zekâ önerisiyle ekle")
    st.caption("Yapay zekâ dersinize uygun bakanlık, komutanlık, birlik, vakıf ve araştırma merkezi sitelerini önerir. "
               "Her adres gerçekten açılıp doğrulanır; yalnızca okunabilenler eklenir, okunamayanlar nedenleriyle listelenir. "
               "Yapay zekâ adres uydurabileceği için doğrulama şarttır.")
    ky = st.checkbox("Yalnızca ders anahtar kelimelerine uyan haberleri al", value=True, key="oner_filtre",
                     help="Kapalıysa sitelerin bütün haberleri gelir; puanlama ilgisizleri eler ama daha çok puanlama yapılır.")
    if st.button("Yapay zekâ ile Türkçe kurum sitesi öner ve doğrulayarak ekle"):
        f = KONU_CFG["form"]
        sozc = list(f.get("anahtar", []))[:8] if ky else []
        with st.spinner("Siteler öneriliyor ve tek tek açılıyor (bir dakika sürebilir)..."):
            try:
                import kaynak_oneri
                sonuclar = kaynak_oneri.dogrula(kaynak_oneri.oner(f), sozc)
            except Exception as e:
                sonuclar = None
                mesaj("error", f"Öneri alınamadı: {str(e)[:150]}")
        if sonuclar is not None:
            eklendi, var, olmadi = [], [], []
            for r in sonuclar:
                if r["tamam"]:
                    ekstra = json.dumps({"filtre": sozc}, ensure_ascii=False)
                    (eklendi if db.kaynak_ekle(r["ad"], r["sonuc"]["adres"], "site", KONU, ekstra) else var).append(r)
                else:
                    olmadi.append(r)
            if eklendi:
                mesaj("success", f"{len(eklendi)} site doğrulanıp eklendi: " + ", ".join(r["ad"] for r in eklendi))
            if var:
                mesaj("info", "Zaten listede: " + ", ".join(r["ad"] for r in var))
            if olmadi:
                mesaj("warning", "Okunamayan siteler (eklenmedi): " + " · ".join(
                    f"{r['ad']} ({r['hata'][:140]})" for r in olmadi))
            if not (eklendi or var or olmadi):
                mesaj("warning", "Yapay zekâ site önermedi.")
        st.rerun()

    st.divider()
    st.subheader("Kaynak ekle")
    with st.form("kaynak_ekle", clear_on_submit=True):
        turler = ["Google Haberler araması", "Kurum sitesi (doğrudan)", "YouTube kanalı", "RSS adresi"] + (["X hesabı", "X araması"] if YONETICI else [])
        tur = st.radio("Tür", turler, horizontal=True,
                       help=None if YONETICI else "X kaynakları ücretli olduğu için yalnızca yönetici ekleyebilir.")
        ad = st.text_input("Kaynak adı", placeholder="Örn. Çipura fiyatları")
        deger = st.text_input("Arama sözcükleri, kanal adresi, RSS adresi veya X kullanıcı adı",
                              placeholder="Örn. çipura fiyat  |  youtube.com/@kanaladi  |  @kullanici  |  https://.../rss",
                              help="X için: hesap türünde kullanıcı adı, arama türünde arama ifadesi. "
                                   "X okumaları ücretlidir (gönderi başına yaklaşık $0,005).")
        dil = st.selectbox("Arama dili (yalnızca Google Haberler için)", ["Türkçe", "İngilizce"])
        hazir = st.selectbox("Hazır kurum sitesi (yalnızca 'Kurum sitesi' türü için, adres yazmak yerine)",
                             ["(kendi adresimi yazacağım)"] + list(site_tara.HAZIR_SITELER))
        filtre = st.text_input("Yalnızca bu sözcüklerden birini içeren haberler (virgülle; boşsa hepsi, yalnızca 'Kurum sitesi' için)",
                               value=", ".join(KONU_CFG["form"].get("anahtar", [])[:8]),
                               help="Site haber listesinde başlığı bu sözcüklerden birini içeren haberler alınır. "
                                    "Dersinizin anahtar kelimeleri hazır gelir; düzenleyebilir ya da boşaltabilirsiniz.")
        gonder = st.form_submit_button("Kaynağı ekle", type="primary")
    if gonder:
        deger, ad = deger.strip(), ad.strip()
        if tur == "Kurum sitesi (doğrudan)" and not deger and hazir in site_tara.HAZIR_SITELER:
            deger, ad = site_tara.HAZIR_SITELER[hazir], ad or hazir
        if not deger:
            mesaj("error", "Lütfen arama sözcükleri, kanal adresi veya RSS adresi girin.")
        else:
            try:
                if tur == "Google Haberler araması":
                    url, kind = google_news(deger, "tr" if dil == "Türkçe" else "en"), "haber"
                elif tur == "YouTube kanalı":
                    url, kind = youtube_rss_bul(deger), "youtube"
                elif tur == "X hesabı":
                    url, kind = "x:hesap:" + deger.lstrip("@").strip(), "x"
                elif tur == "X araması":
                    url, kind = "x:ara:" + deger, "x"
                elif tur == "Kurum sitesi (doğrudan)":
                    if "." not in deger:
                        raise metin_cek.MetinHata("Bu tür kurum adı değil, sitenin adresini ister (örn. kurum.org.tr). "
                                                  "Adını aramak için 'Google Haberler araması' türünü seçin.")
                    if not deger.startswith("http"):
                        deger = "https://" + deger
                    sozcukler = [x.strip() for x in filtre.split(",") if x.strip()]
                    with st.spinner("Site açılıyor ve doğrulanıyor..."):
                        sonuc = site_tara.kesfet(deger, sozcukler)       # bulamazsa MetinHata
                    url, kind = deger, "site"
                    extra = json.dumps({"filtre": sozcukler}, ensure_ascii=False)
                    ozet = (f"✅ Site doğrulandı ({'RSS akışı' if sonuc['tur'] == 'rss' else 'haber listesi'}, {sonuc['adres']}): "
                            f"{sonuc['adet']} haber bulundu, {sonuc['uygun']} tanesi ders sözcüklerine uyuyor. Örnekler: "
                            + " · ".join(o[:70] for o in sonuc["ornekler"][:3]))
                    if db.kaynak_ekle(ad or deger[:40], url, kind, KONU, extra):
                        mesaj("success", ozet)
                        if sonuc["uygun"] == 0 and sozcukler:
                            mesaj("warning", "Şu an listede sözcüklere uyan haber yok; yeni haber çıktıkça gelir. "
                                             "Sözcükleri çok dar yazdıysanız kaynağı silip filtresiz ekleyin.")
                    else:
                        mesaj("warning", "Bu kaynak zaten listede.")
                    url = None; kind = "site-bitti"
                else:
                    metin_cek.adres_dogrula(deger)       # yerel ağ adreslerine istek atılmasını engeller
                    url, kind = deger, "rss"
                if kind == "x" and not x_kaynak.anahtar_var():
                    mesaj("warning", "X kaynağı eklendi ama X_BEARER_TOKEN henüz tanımlı değil. "
                                     "Ayarlar sekmesindeki yönergeye bakın, tanımlanana kadar taranmaz.")
                if kind == "site-bitti":
                    pass
                elif not url:
                    mesaj("error", "YouTube kanalı bulunamadı. Adresi (youtube.com/@kanal) ya da kanal "
                                   "kimliğini (UC ile başlar) kontrol edin.")
                elif db.kaynak_ekle(ad or (("X: " if kind == "x" else "") + deger[:40]), url, kind, KONU):
                    mesaj("success", "Kaynak eklendi. Sonraki taramada izlenecek.")
                else:
                    mesaj("warning", "Bu kaynak zaten listede.")
            except metin_cek.MetinHata as e:
                mesaj("error", f"Bu adres eklenemedi: {e}")
            except Exception as e:
                mesaj("error", f"Kaynak eklenemedi: {str(e)[:150]}")
        st.rerun()

# ================================================================== AYARLAR
def sekme_ayar():
    st.subheader("Otomatik tarama")
    acik = db.ayar_oku("oto_acik") == "1"
    st.toggle("Otomatik taramayı aç", value=acik, key="w_oto_acik", on_change=_ayar_bool, args=("oto_acik", "w_oto_acik"),
              help="Panel çalıştığı sürece belirlenen aralıkta kaynakları tarar, yeni haberleri puanlar ve konumlarını çıkarır.")
    son, sonraki = zamanlayici._son_tarama(), zamanlayici.sonraki_tarama()
    o1, o2, o3 = st.columns(3)
    o1.metric("Durum", "Çalışıyor" if db.kilit_dolu_mu() else ("Açık" if acik else "Kapalı"))
    o2.metric("Son tarama", son.strftime("%d.%m %H:%M") if son else "Henüz yok")
    o3.metric("Sonraki tarama", "—" if sonraki is None else ("birazdan" if sonraki <= datetime.now() + timedelta(minutes=1)
                                                             else sonraki.strftime("%d.%m %H:%M")))
    if db.kilit_dolu_mu():
        st.button("Takılı kalmış taramayı sıfırla", on_click=db.kilit_hepsini_birak,
                  help="Tarama gerçekten çalışmıyorsa (program kapandıysa) kilidi açar. Çalışan bir tarama varsa dokunmayın.")
    if acik and zamanlayici.sessiz_mi():
        st.caption("Şu an sessiz saatlerde olduğunuz için tarama bekliyor.")

    aralik_secenek = [15, 30, 60, 120, 240, 360, 720]
    mevcut_aralik = int(db.ayar_oku("aralik_dk") or 60)
    if mevcut_aralik not in aralik_secenek:
        aralik_secenek = sorted(aralik_secenek + [mevcut_aralik])
    azami_secenek = [60, 120, 300, 600]
    mevcut_azami = int(db.ayar_oku("puanla_azami") or 120)
    if mevcut_azami not in azami_secenek:
        azami_secenek = sorted(azami_secenek + [mevcut_azami])
    a1, a2, a3 = st.columns(3)
    a1.selectbox("Tarama sıklığı", aralik_secenek, index=aralik_secenek.index(mevcut_aralik), key="w_aralik",
                 format_func=_dk_etiketi, on_change=_ayar_deger, args=("aralik_dk", "w_aralik"))
    a2.selectbox("Her turda en fazla şu kadar haber puanla", azami_secenek, index=azami_secenek.index(mevcut_azami),
                 key="w_azami", on_change=_ayar_deger, args=("puanla_azami", "w_azami"),
                 help="Gemini ücretsiz kotasını korur. Kota dolarsa kalanlar sonraki turda puanlanır.")
    a3.toggle("Sessiz saatlerde tarama yapma", value=db.ayar_oku("sessiz_acik") == "1", key="w_sessiz",
              on_change=_ayar_bool, args=("sessiz_acik", "w_sessiz"))
    if db.ayar_oku("sessiz_acik") == "1":
        s1, s2 = st.columns(2)
        s1.selectbox("Sessiz saat başlangıcı", list(range(24)), index=int(db.ayar_oku("sessiz_bas")), key="w_sbas",
                     format_func=lambda h: f"{h:02d}:00", on_change=_ayar_deger, args=("sessiz_bas", "w_sbas"))
        s2.selectbox("Sessiz saat bitişi", list(range(24)), index=int(db.ayar_oku("sessiz_bit")), key="w_sbit",
                     format_func=lambda h: f"{h:02d}:00", on_change=_ayar_deger, args=("sessiz_bit", "w_sbit"))

    gecmis = db.gecmis_getir(15)
    if gecmis:
        tur_adi = {"otomatik": "Otomatik", "elle": "Elle", "puanlama": "Puanlama", "worker": "Worker"}
        st.markdown("**Son taramalar**")
        st.dataframe(pd.DataFrame(
            [(g[0], tur_adi.get(g[1], g[1]), g[2], g[3], g[4], g[5], g[6], g[8], g[7]) for g in gecmis],
            columns=["Zaman", "Tür", "Yeni haber", "Puanlanan", "Sırada", "Bildirim", "Kaynak hatası", "Süre (sn)", "Not"]),
            hide_index=True, width="stretch")
    st.caption("Otomatik tarama, panel (streamlit) çalıştığı sürece arka planda çalışır. Bilgisayar kapalıyken veya "
               "uykudayken tarama yapılmaz. Altta bilgisayar açılınca paneli kendiliğinden başlatmanın yolu var.")

    st.divider()
    s1, s2 = st.columns(2)
    with s1:
        st.subheader("Yapay zekâ")
        st.write(("🟢 Anahtar tanımlı" if ai_filter.anahtar_var() else "🔴 Anahtar yok")
                 + f" · model: `{ai_filter.model_adi()}`"
                 + (f" · yedek: `{ai_filter.yedek_saglayici()}`" if ai_filter.yedek_saglayici() else ""))
        st.caption("Sağlayıcıyı `.env` dosyasından seçersiniz: `LLM_SAGLAYICI=gemini` (varsayılan), `groq`, `mistral` veya "
                   "`openrouter`; ilgili anahtar `GEMINI_API_KEY`, `GROQ_API_KEY`... Kota dolunca otomatik geçmesi için "
                   "`LLM_YEDEK=groq` gibi bir yedek yazın.")
        if st.button("Bağlantıyı dene"):
            ok, m = ai_filter.baglanti_testi()
            (st.success if ok else st.error)(m)
    with s2:
        st.subheader("Telegram")
        st.write("🟢 Tanımlı" if notifier.yapilandirildi() else
                 "⚪ Tanımlı değil. `.env` dosyasına TELEGRAM_TOKEN ve TELEGRAM_CHAT_ID ekleyin.")
        if st.button("Test mesajı gönder", disabled=not notifier.yapilandirildi()):
            ok, m = notifier.gonder("🐟 Ders İçerik Takip Uygulaması test mesajı: bağlantı çalışıyor.")
            (st.success if ok else st.error)(m)

    st.write(("🟢 YouTube anahtarı tanımlı" if videolar.anahtar_var() else
              "⚪ YouTube anahtarı yok (video arşivi için gerekli, `.env` içine YOUTUBE_API_KEY ekleyin)"))
    st.write(("🟢 Brave Search anahtarı tanımlı (Facebook/Instagram araması)" if sosyal.anahtar_var() else
              "⚪ Brave anahtarı yok (Facebook/Instagram araması için, `.env` içine BRAVE_API_KEY ekleyin)"))

    st.divider()
    st.subheader("X (Twitter)")
    if x_kaynak.anahtar_var():
        harcama, limit = x_kaynak.aylik_harcama(), x_kaynak.aylik_limit()
        st.write(f"🟢 Bearer Token tanımlı · bu ay tahmini harcama **${harcama:.2f}** / sınır **${limit:.2f}**")
        st.progress(min(1.0, harcama / limit) if limit else 1.0)
        if st.button("X bağlantısını dene (yaklaşık $0,01)"):
            ok, m = x_kaynak.baglanti_testi()
            (st.success if ok else st.error)(m)
    else:
        st.write("⚪ Tanımlı değil.")
        with st.expander("X bağlantısı nasıl kurulur?"):
            st.markdown(
                "X API'si ücretsiz katman sunmuyor, kullanım başına ödemeli çalışıyor (okunan her gönderi yaklaşık "
                "**$0,005**, yani 1000 gönderi yaklaşık $5). Güncel fiyatlar için developer.x.com'a bakın.\n\n"
                "1. developer.x.com'da geliştirici hesabı açın, bir **uygulama (App)** oluşturun.\n"
                "2. Faturalandırma bölümünden küçük bir kredi yükleyin (örn. $5).\n"
                "3. Uygulamanın **Bearer Token**'ını kopyalayın.\n"
                "4. `.env` dosyasına ekleyip kaydedin:\n\n"
                "`X_BEARER_TOKEN=AAAA...`\n\n"
                "`X_AYLIK_LIMIT_USD=5`\n\n"
                "Sınır dolunca panel X'i okumayı bırakır, kredinizi korur. Sonra **Kaynaklar** sekmesinden "
                "**X hesabı** veya **X araması** ekleyin. Sistem her taramada yalnızca yeni gönderileri okur.")

    st.divider()
    st.subheader("Bildirim kuralları")
    st.toggle("Tarama sonrası önemli haberleri Telegram'a gönder", value=db.ayar_oku("telegram_oto") == "1",
              key="w_tg_oto", on_change=_ayar_bool, args=("telegram_oto", "w_tg_oto"),
              disabled=not notifier.yapilandirildi(),
              help="Hem otomatik hem elle taramalardan sonra, puanı aşağıdaki değerin üstünde olan yeni haberler gönderilir.")
    st.slider("Bildirim için minimum puan", 5, 10, int(db.ayar_oku("telegram_min") or 8), key="w_tg_min",
              on_change=_ayar_deger, args=("telegram_min", "w_tg_min"))
    if st.button("Bekleyen önemli haberleri şimdi gönder", disabled=not notifier.yapilandirildi()):
        n, hata = notifier.bildir_hepsi()
        (st.error if hata else st.success)(hata or f"{n} haber gönderildi.")

    st.divider()
    st.subheader("Bilgisayar açılınca kendiliğinden başlatma")
    st.markdown(
        "Otomatik tarama bilgisayarınız açıkken çalışır. `baslat.bat` / `baslat_gizli.vbs` ile başlatırsanız tarama işlemi "
        "panelden bağımsız olarak kendiliğinden başlar; tarayıcıyı açmanız gerekmez. Terminalden yalnızca "
        "`streamlit run app.py` ile açarsanız tarama, sayfayı ilk açtığınız anda başlar. Her seferinde elle başlatmamak için:\n\n"
        "1. Proje klasöründeki **`baslat_gizli.vbs`** dosyasına sağ tıklayıp **Kısayol oluştur** deyin.\n"
        "2. `Win + R` tuşlarına basıp `shell:startup` yazın, açılan klasöre kısayolu taşıyın.\n"
        "3. Bilgisayarı yeniden başlatın. Tarama ve panel arka planda kendiliğinden açılır; paneli görmek için tarayıcıdan "
        "`http://localhost:8501` adresine girmeniz yeter.\n\n"
        "Paneli elle açmak için aynı klasördeki `baslat.bat` dosyasına çift tıklayabilirsiniz.")
    with st.expander("Panel kapalıyken de taramak istiyorum (ileri düzey)"):
        st.markdown(
            "Başlatma dosyaları bunu zaten yapar. Elle çalıştırmak isterseniz:\n\n"
            "- **Sürekli:** `python worker.py` (terminal açık kalmalı).\n"
            "- **Zamanlanmış:** Windows **Görev Zamanlayıcı**'da her saat çalışacak bir görev oluşturun. Program: "
            "`venv\\Scripts\\python.exe`, bağımsız değişken: `worker.py --bir-kez`, başlangıç klasörü: proje klasörü.\n\n"
            "Panel ve worker aynı anda çalışsa da veritabanındaki kilit sayesinde taramalar çakışmaz.")

    st.divider()
    st.subheader("Bakım")
    st.caption("Puanlama ölçütlerini değiştirdiyseniz seçili dersin haberlerini yeniden puanlatabilirsiniz.")
    onay = st.checkbox(f"{KONU_CFG['ad']} dersinin tüm haber ve video puanlarını silip yeniden puanlamak istiyorum")
    if st.button("Puanları sıfırla", disabled=not onay):
        db.puanlari_sifirla(KONU)
        db.video_puanlari_sifirla(KONU)
        mesaj("info", "Puanlar silindi. Sağ üstteki Bu dersi tara düğmesiyle yeniden puanlayın.")
        st.rerun()

    st.divider()
    st.subheader("Kullanıcılar")
    for k in db.kullanicilari_getir():
        c = st.columns([3, 2, 1], vertical_alignment="center")
        c[0].write(f"**{k['ad']}**" + (" · yönetici" if k["yonetici"] else ""))
        c[1].caption(f"Üyelik: {str(k['created_at'])[:10]} · {dersler.ders_sayisi(k['id'])} ders")
        if k["id"] != UID:
            c[2].button("🗑", key=f"ku{k['id']}", on_click=db.kullanici_sil, args=(k["id"],),
                        help="Kullanıcıyı, dersleri dahil tüm verilerini siler")
    kullanicilar = db.kullanicilari_getir()
    with st.expander("Dersleri ve verileri başka kullanıcıya devret"):
        st.caption("Kurumdan ayrılan kişinin derslerini (kaynak ve ayarlarıyla), favori/okundu işaretlerini, engelli "
                   "kaynaklarını ve video favorilerini yeni kişiye geçirir. Yeni kişide zaten olan kayıtlar korunur. "
                   "Telegram ve e-posta bildirim ayarları kişiye özel olduğu için geçmez; yeni kişi kendi Profilim "
                   "sayfasından kendisi girer. Önce yeni kişi kayıt olmalı.")
        if len(kullanicilar) < 2:
            st.info("Devir için en az iki kullanıcı gerekir.")
        else:
            ad_id = {f"{k['ad']} ({dersler.ders_sayisi(k['id'])} ders)": k["id"] for k in kullanicilar}
            with st.form("devir"):
                kimden = st.selectbox("Kimden (ayrılan kişi)", list(ad_id))
                kime = st.selectbox("Kime (yeni kişi)", list(ad_id), index=1)
                sil = st.checkbox("Devirden sonra eski hesabı sil")
                emin = st.checkbox("Eminim, bu işlem geri alınamaz")
                git = st.form_submit_button("Devret", type="primary")
            if git:
                if not emin:
                    st.error("Devretmek için 'Eminim' kutusunu işaretleyin.")
                else:
                    n, hata = db.kullanici_devret(ad_id[kimden], ad_id[kime], sil)
                    if hata:
                        st.error(hata)
                    else:
                        st.success(f"{n} ders ve kişisel kayıtlar devredildi" + (" , eski hesap silindi." if sil else "."))
    st.caption("Kayıtları sınırlamak için .env dosyasına KAYIT_KODU=bir-kod ekleyin. Kodu bilmeyenler hesap açamaz.")


# ------------------------------------------------------------------ sekmeler
sekmeler = [("✨ Öne çıkanlar", sekme_vitrin), ("📰 Haberler", sekme_haber), ("🎬 Video arşivi", sekme_video),
            ("🗺️ Harita", sekme_harita),
            ("📊 Analiz", sekme_analiz), ("🗞️ Günlük özet", sekme_ozet), ("👤 Profilim", sekme_profil)]
sekmeler += [("🎓 Ders ayarları", sekme_ders), ("🔌 Kaynaklar", sekme_kaynak)]
if YONETICI:
    sekmeler += [("⚙️ Ayarlar", sekme_ayar)]
for _sekme, (_, _islev) in zip(st.tabs([e for e, _ in sekmeler]), sekmeler):
    with _sekme:
        _islev()

# ------------------------------------------------------------------ alt bilgi
st.divider()
st.caption("Bu panel resmî bir kurum sayfası değildir. Arka plandaki logo yalnızca görsel amaçlıdır; "
           "Sahil Güvenlik Komutanlığı ile herhangi bir bağlantıyı veya onayı ifade etmez.")
