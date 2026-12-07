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


def bildir(min_puan=8, azami=10, sahip_id=None, chat=None):
    """Puanı min_puan ve üzeri, daha önce bildirilmemiş haberleri gönderir.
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
    gonderilen = 0
    for id_, baslik, url, puan, ai, konu in satirlar:
        kat, ozet = ozet_ayir(ai)
        ders = konular.al(konu)["ad"]
        metin = (f"{_rozet(puan)} <b>{puan}/10</b> · {html.escape(ders)} · {html.escape(kat)}\n"
                 f"<b>{html.escape(baslik)}</b>\n{html.escape(ozet)}\n{html.escape(url)}")
        ok, mesaj = gonder(metin, chat)
        if not ok:
            return gonderilen, mesaj
        with get_conn() as conn:
            conn.execute("UPDATE items SET notified=1 WHERE id=?", (id_,))
        gonderilen += 1
        time.sleep(0.5)
    return gonderilen, None


def alicilar():
    """Bildirim alacak kullanıcılar: [(kullanici_id, ad, chat, min_puan)].
    Yönetici: .env'deki TELEGRAM_CHAT_ID (ya da kendi girdiği numara) ve Ayarlar'daki anahtar.
    Diğerleri: Profilim sekmesinde kendi girdikleri numara ve anahtar."""
    import db
    sonuc = []
    if not bot_hazir():
        return sonuc
    for k in db.kullanicilari_getir():
        kendi = (db.kullanici_ayar_oku(k["id"], "tg_chat") or "").strip()
        if k["yonetici"]:
            chat = kendi or os.getenv("TELEGRAM_CHAT_ID") or ""
            acik = db.ayar_oku("telegram_oto") == "1" or db.kullanici_ayar_oku(k["id"], "tg_acik") == "1"
            min_p = int(db.kullanici_ayar_oku(k["id"], "tg_min") or db.ayar_oku("telegram_min") or 8)
        else:
            chat = kendi
            acik = db.kullanici_ayar_oku(k["id"], "tg_acik") == "1"
            min_p = int(db.kullanici_ayar_oku(k["id"], "tg_min") or 8)
        if acik and chat_gecerli_mi(chat):
            sonuc.append((k["id"], k["ad"], chat.strip(), min_p))
    return sonuc


def bildir_hepsi(azami=10):
    """Herkese kendi derslerinin önemli haberlerini gönderir. (toplam_gonderilen, ilk_hata_veya_None)"""
    toplam, hata = 0, None
    for uid, ad, chat, min_p in alicilar():
        n, h = bildir(min_p, azami, sahip_id=uid, chat=chat)
        toplam += n
        if h and not hata:
            hata = f"{ad}: {h}"
    return toplam, hata
