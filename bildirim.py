import os
import re
import time
import html
import requests
from dotenv import load_dotenv

import konular
from db import get_conn, ozet_ayir

load_dotenv()


def yapilandirildi():
    return bool(os.getenv("TELEGRAM_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def bot_hazir():
    """Bot anahtarı tanımlı mı (sohbet numarası kullanıcıya göre ayrıca aranır)."""
    return bool(os.getenv("TELEGRAM_TOKEN"))


def chat_gecerli_mi(deger):
    return bool(re.fullmatch(r"-?\d{5,15}", (deger or "").strip()))


def bot_kullanici():
    """Botun @kullanıcı adı (kullanıcılar bota Başlat demek için); alınamazsa None."""
    ad = os.getenv("TELEGRAM_BOT_KULLANICI")
    if ad:
        return ad.lstrip("@")
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        return None
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10)
        return r.json()["result"]["username"] if r.status_code == 200 else None
    except Exception:
        return None


def gonder(metin, chat=None):
    """(basarili_mi, mesaj) döner. chat verilmezse TELEGRAM_CHAT_ID (yönetici) kullanılır."""
    load_dotenv(override=True)
    token = os.getenv("TELEGRAM_TOKEN")
    chat = chat or os.getenv("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False, "TELEGRAM_TOKEN ve TELEGRAM_CHAT_ID .env dosyasında tanımlı değil."
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat, "text": metin, "parse_mode": "HTML"}, timeout=20)
        if r.status_code == 200:
            return True, "Gönderildi."
        return False, f"Telegram hata verdi ({r.status_code}): {r.text[:150]}"
    except Exception as e:
        return False, f"Telegram'a ulaşılamadı: {str(e)[:120]}"


def _rozet(puan):
    return "🔴" if puan >= 9 else "🟠" if puan >= 7 else "🟡"


def eposta_hazir():
    """Gönderici Gmail adresi ve uygulama şifresi tanımlı mı."""
    return bool(os.getenv("GMAIL_ADRES") and os.getenv("GMAIL_SIFRE"))


def eposta_gecerli_mi(deger):
    return bool(re.fullmatch(r"[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}", (deger or "").strip())) and len(deger.strip()) <= 120


def eposta_gonder(alici, konu, duz, html_metin):
    """(basarili_mi, mesaj) döner. Gmail SMTP + uygulama şifresi kullanır."""
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText
    load_dotenv(override=True)
    adres = (os.getenv("GMAIL_ADRES") or "").strip()
    sifre = (os.getenv("GMAIL_SIFRE") or "").replace(" ", "")
    if not (adres and sifre):
        return False, "GMAIL_ADRES ve GMAIL_SIFRE tanımlı değil."
    ileti = MIMEMultipart("alternative")
    ileti["Subject"], ileti["From"], ileti["To"] = konu, f"Ders İçerik Takip Uygulaması <{adres}>", alici
    ileti.attach(MIMEText(duz, "plain", "utf-8"))
    ileti.attach(MIMEText(html_metin, "html", "utf-8"))
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
            s.login(adres, sifre)
            s.sendmail(adres, [alici], ileti.as_string())
        return True, "Gönderildi."
    except smtplib.SMTPAuthenticationError:
        return False, "Gmail girişi reddedildi: adres ya da uygulama şifresi yanlış."
    except Exception as e:
        return False, f"E-posta gönderilemedi: {str(e)[:120]}"


def _eposta_govdesi(satirlar):
    duz, parcalar = [], []
    for id_, baslik, url, puan, ai, konu in satirlar:
        kat, ozet = ozet_ayir(ai)
        ders = konular.al(konu)["ad"]
        duz.append(f"{puan}/10 · {ders} · {kat}\n{baslik}\n{ozet}\n{url}\n")
        parcalar.append(
            f"<p style='margin:0 0 16px'>{_rozet(puan)} <b>{puan}/10</b> · {html.escape(ders)} · {html.escape(kat)}<br>"
            f"<a href='{html.escape(url, quote=True)}'><b>{html.escape(baslik)}</b></a><br>{html.escape(ozet)}</p>")
    return "\n".join(duz), "<div style='font-family:Arial,sans-serif;font-size:15px'>" + "".join(parcalar) + "</div>"


def bildir(min_puan=8, azami=10, sahip_id=None, chat=None, eposta=None):
    """Puanı min_puan ve üzeri, daha önce bildirilmemiş haberleri gönderir.
    chat: Telegram (her haber ayrı mesaj), eposta: tek özet e-posta. İkisi de verilebilir.
    sahip_id verilirse yalnızca o kullanıcının dersleri; verilmezse yönetici hesabın dersleri.
    (gonderilen_sayi, hata_mesaji_veya_None) döner."""
    with get_conn() as conn:
        if sahip_id is None:
            kosul, arg = "u.yonetici = 1", ()
        else:
            kosul, arg = "u.id = ?", (int(sahip_id),)
        satirlar = conn.execute(
            "SELECT i.id, i.title, i.url, i.score, i.ai_summary, i.konu FROM items i "
            "JOIN dersler d ON d.kod = i.konu JOIN users u ON u.id = d.sahip_id "
            f"WHERE {kosul} AND i.score >= ? AND i.notified = 0 ORDER BY i.score DESC, i.id DESC LIMIT ?",
            arg + (min_puan, azami)).fetchall()
    if not satirlar:
        return 0, None
    basarili, hatalar = set(), []
    if chat or not eposta:      # kanal belirtilmemişse eski davranış: .env'deki yönetici numarasına Telegram
        for id_, baslik, url, puan, ai, konu in satirlar:
            kat, ozet = ozet_ayir(ai)
            ders = konular.al(konu)["ad"]
            metin = (f"{_rozet(puan)} <b>{puan}/10</b> · {html.escape(ders)} · {html.escape(kat)}\n"
                     f"<b>{html.escape(baslik)}</b>\n{html.escape(ozet)}\n{html.escape(url)}")
            ok, mesaj = gonder(metin, chat)
            if not ok:
                hatalar.append(mesaj)
                break
            basarili.add(id_)
            time.sleep(0.5)
    if eposta:
        duz, htm = _eposta_govdesi(satirlar)
        konu_satiri = f"Ders İçerik Takip Uygulaması: {len(satirlar)} önemli haber"
        ok, mesaj = eposta_gonder(eposta, konu_satiri, duz, htm)
        if ok:
            basarili.update(r[0] for r in satirlar)
        else:
            hatalar.append(mesaj)
    with get_conn() as conn:
        for id_ in basarili:
            conn.execute("UPDATE items SET notified=1 WHERE id=?", (id_,))
    return len(basarili), (hatalar[0] if hatalar else None)


def alicilar():
    """Bildirim alacak kullanıcılar: [(kullanici_id, ad, chat_veya_None, eposta_veya_None, min_puan)].
    Telegram — yönetici: .env'deki TELEGRAM_CHAT_ID (ya da kendi numarası) ve Ayarlar anahtarı;
    diğerleri: Profilim'de girdikleri numara ve anahtar. E-posta: herkes Profilim'de kendi adresini girer."""
    import db
    sonuc = []
    for k in db.kullanicilari_getir():
        uid = k["id"]
        kendi = (db.kullanici_ayar_oku(uid, "tg_chat") or "").strip()
        if k["yonetici"]:
            chat = kendi or os.getenv("TELEGRAM_CHAT_ID") or ""
            acik = db.ayar_oku("telegram_oto") == "1" or db.kullanici_ayar_oku(uid, "tg_acik") == "1"
            min_p = int(db.kullanici_ayar_oku(uid, "tg_min") or db.ayar_oku("telegram_min") or 8)
        else:
            chat = kendi
            acik = db.kullanici_ayar_oku(uid, "tg_acik") == "1"
            min_p = int(db.kullanici_ayar_oku(uid, "tg_min") or 8)
        tg = chat.strip() if (bot_hazir() and acik and chat_gecerli_mi(chat)) else None
        ep_adres = (db.kullanici_ayar_oku(uid, "ep_adres") or "").strip()
        ep = ep_adres if (eposta_hazir() and db.kullanici_ayar_oku(uid, "ep_acik") == "1"
                          and eposta_gecerli_mi(ep_adres)) else None
        if tg or ep:
            sonuc.append((uid, k["ad"], tg, ep, min_p))
    return sonuc


def bildir_hepsi(azami=10):
    """Herkese kendi derslerinin önemli haberlerini gönderir. (toplam_gonderilen, ilk_hata_veya_None)"""
    toplam, hata = 0, None
    for uid, ad, chat, ep, min_p in alicilar():
        n, h = bildir(min_p, azami, sahip_id=uid, chat=chat, eposta=ep)
        toplam += n
        if h and not hata:
            hata = f"{ad}: {h}"
    return toplam, hata
