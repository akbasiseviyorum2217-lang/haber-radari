"""Haberlerin neden görünmediğini bulmak için (verilere dokunmaz, yalnızca okur).

  python teshis.py                          raporu yazdırır
  python teshis.py --devret DERS_KODU ad    dersi (haber, kaynak, video ile birlikte) o kullanıcıya bağlar;
                                            önce haberler.db'nin yedeğini alır
Paneli kapatıp proje klasöründe çalıştırın."""
import os
import shutil
import sqlite3
import sys
import time

import os
DB = os.getenv("HABER_DB", "haberler.db")


def tablo_var(c, ad):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (ad,)).fetchone() is not None


def say(c, tablo, konu):
    if not tablo_var(c, tablo):
        return 0
    return c.execute(f"SELECT COUNT(*) FROM {tablo} WHERE konu=?", (konu,)).fetchone()[0]


def rapor(c):
    print(f"Veritabanı: {os.path.abspath(DB)}  ({os.path.getsize(DB) / 1024:.0f} KB)")
    if not tablo_var(c, "items"):
        print("items tablosu yok: dosya boş ya da yanlış klasördesiniz.")
        return
    toplam = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    puanli = c.execute("SELECT COUNT(*) FROM items WHERE score IS NOT NULL").fetchone()[0]
    print(f"Toplam haber: {toplam} (puanlanmış: {puanli})")
    if toplam == 0:
        print("-> Haber yok. Bu dosya yeni olabilir: eski haberlerin olduğu klasörü (eski haberler.db) kullanıyor musunuz?")
    kullanicilar = {}
    if tablo_var(c, "users"):
        print("\nKullanıcılar:")
        for i, ad, yon in c.execute("SELECT id, ad, yonetici FROM users ORDER BY id"):
            kullanicilar[i] = ad
            print(f"  {i}: {ad}" + ("  (yönetici)" if yon else ""))
    if not tablo_var(c, "dersler"):
        print("\n'dersler' tablosu yok: yeni sürüm bu veritabanıyla henüz hiç açılmamış (açılınca eski dersler yöneticiye bağlanır).")
        return
    print("\nDersler ve sahipleri:")
    kodlar = set()
    for kod, sahip, ad in c.execute("SELECT kod, sahip_id, ad FROM dersler ORDER BY rowid"):
        kodlar.add(kod)
        print(f"  [{kod}] {ad}  -> sahibi: {kullanicilar.get(sahip, '??? (silinmiş kullanıcı)')}"
              f" | haber {say(c, 'items', kod)}, kaynak {say(c, 'sources', kod)}, video {say(c, 'videos', kod)}")
    sahipsiz = []
    for t in ("items", "sources", "videos"):
        for (k,) in c.execute(f"SELECT DISTINCT konu FROM {t}"):
            if k not in kodlar and k not in sahipsiz:
                sahipsiz.append(k)
    if sahipsiz:
        print("\nSahibi olmayan veri (hiçbir hesapta görünmez):")
        for k in sahipsiz:
            print(f"  [{k}] haber {say(c, 'items', k)}, kaynak {say(c, 'sources', k)}, video {say(c, 'videos', k)}")
    print("\nNe yapmalı?")
    print("  - Haberleriniz bir dersin satırında görünüyorsa, panele o dersin SAHİBİ olan kullanıcıyla girin.")
    print("  - Başka hesaba geçirmek için:  python teshis.py --devret DERS_KODU HEDEF_KULLANICI")


def devret(c, kod, ad):
    sahip = c.execute("SELECT id FROM users WHERE ad=?", (ad.strip().lower(),)).fetchone()
    if not sahip:
        sys.exit(f"'{ad}' adlı kullanıcı yok.")
    if not c.execute("SELECT 1 FROM dersler WHERE kod=?", (kod,)).fetchone():
        sys.exit(f"'{kod}' kodlu ders yok. Raporda köşeli parantez içindeki kodu yazın.")
    yedek = f"{DB}.yedek-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy(DB, yedek)
    c.execute("UPDATE dersler SET sahip_id=? WHERE kod=?", (sahip[0], kod))
    c.commit()
    print(f"Tamam: [{kod}] dersi '{ad}' kullanıcısına bağlandı. Yedek: {yedek}")


if __name__ == "__main__":
    if not os.path.exists(DB):
        sys.exit(f"{DB} bu klasörde yok. Komutu proje klasöründe çalıştırın.")
    baglanti = sqlite3.connect(DB, timeout=30)
    if len(sys.argv) == 4 and sys.argv[1] == "--devret":
        devret(baglanti, sys.argv[2], sys.argv[3])
    else:
        rapor(baglanti)
