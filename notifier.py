import os
import time
import html
import requests
from dotenv import load_dotenv

import konular
from db import get_conn, ozet_ayir

load_dotenv()


def yapilandirildi():
    return bool(os.getenv("TELEGRAM_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"))


def gonder(metin):
    """(basarili_mi, mesaj) döner."""
    load_dotenv(override=True)
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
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


def bildir(min_puan=8, azami=10):
    """Puanı min_puan ve üzeri, daha önce bildirilmemiş haberleri gönderir.
    (gonderilen_sayi, hata_mesaji_veya_None) döner."""
    with get_conn() as conn:
        satirlar = conn.execute(
            "SELECT i.id, i.title, i.url, i.score, i.ai_summary, i.konu FROM items i "
            "JOIN dersler d ON d.kod = i.konu JOIN users u ON u.id = d.sahip_id "
            "WHERE u.yonetici = 1 AND i.score >= ? AND i.notified = 0 ORDER BY i.score DESC, i.id DESC LIMIT ?",
            (min_puan, azami)).fetchall()
    gonderilen = 0
    for id_, baslik, url, puan, ai, konu in satirlar:
        kat, ozet = ozet_ayir(ai)
        ders = konular.al(konu)["ad"]
        metin = (f"{_rozet(puan)} <b>{puan}/10</b> · {html.escape(ders)} · {html.escape(kat)}\n"
                 f"<b>{html.escape(baslik)}</b>\n{html.escape(ozet)}\n{html.escape(url)}")
        ok, mesaj = gonder(metin)
        if not ok:
            return gonderilen, mesaj
        with get_conn() as conn:
            conn.execute("UPDATE items SET notified=1 WHERE id=?", (id_,))
        gonderilen += 1
        time.sleep(0.5)
    return gonderilen, None
