"""Öğretmenlerin tanımladığı dersler. Her ders tek bir öğretmene aittir; veriler ders koduyla ayrılır ve
panel yalnızca oturumdaki kullanıcının derslerini gösterir."""
import json
import secrets

import db


def _kod_uret(conn):
    while True:
        kod = "d" + secrets.token_hex(4)
        if not conn.execute("SELECT 1 FROM dersler WHERE kod=?", (kod,)).fetchone():
            return kod


def _satir(r):
    try:
        cfg = json.loads(r[3])
    except Exception:
        import tasarim
        cfg = tasarim.bos_cfg(r[2] or "Ders")
    return {"kod": r[0], "sahip_id": r[1], "ad": r[2], "cfg": cfg}


def kullanici_dersleri(uid):
    with db.get_conn() as conn:
        satirlar = conn.execute("SELECT kod, sahip_id, ad, ayar FROM dersler WHERE sahip_id=? ORDER BY olusturma, kod",
                                (int(uid),)).fetchall()
    return [_satir(r) for r in satirlar]


def tum_kodlar():
    with db.get_conn() as conn:
        return [r[0] for r in conn.execute("SELECT kod FROM dersler ORDER BY olusturma, kod")]


def sahibi_mi(uid, kod):
    with db.get_conn() as conn:
        return conn.execute("SELECT 1 FROM dersler WHERE kod=? AND sahip_id=?", (kod, int(uid))).fetchone() is not None


def al(kod):
    """Dersin yapılandırması. Ders yoksa (silinmiş) çökmeyen nötr bir yapılandırma döner."""
    with db.get_conn() as conn:
        r = conn.execute("SELECT kod, sahip_id, ad, ayar FROM dersler WHERE kod=?", (kod or "",)).fetchone()
    if r:
        return _satir(r)["cfg"]
    import tasarim
    return tasarim.bos_cfg()


def olustur(uid, cfg, kaynaklar):
    """Dersi ve ilk kaynaklarını kaydeder; ders kodunu döner."""
    with db.get_conn() as conn:
        kod = _kod_uret(conn)
        conn.execute("INSERT INTO dersler (kod, sahip_id, ad, ayar) VALUES (?, ?, ?, ?)",
                     (kod, int(uid), cfg["ad"], json.dumps(cfg, ensure_ascii=False)))
        for k in kaynaklar:
            conn.execute("INSERT OR IGNORE INTO sources (name, url, kind, konu) VALUES (?, ?, ?, ?)",
                         (k["name"], k["url"], k["kind"], kod))
    return kod


def cfg_kaydet(kod, cfg):
    with db.get_conn() as conn:
        conn.execute("UPDATE dersler SET ad=?, ayar=? WHERE kod=?",
                     (cfg["ad"], json.dumps(cfg, ensure_ascii=False), kod))


def sil(kod):
    """Dersi ve ona bağlı her şeyi (haberler, kaynaklar, videolar, aramalar, kişisel işaretler) siler."""
    with db.get_conn() as conn:
        idler = "SELECT id FROM items WHERE konu=?"
        for t in ("user_items", "konumlar", "derin_ozetler"):
            ad = "item_id"
            conn.execute(f"DELETE FROM {t} WHERE {ad} IN ({idler})", (kod,))
        for t in ("items", "sources", "videos", "ozel_aramalar"):
            conn.execute(f"DELETE FROM {t} WHERE konu=?", (kod,))
        conn.execute("DELETE FROM dersler WHERE kod=?", (kod,))


def sahibin_derslerini_sil(uid):
    for d in kullanici_dersleri(uid):
        sil(d["kod"])


def ders_sayisi(uid):
    with db.get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM dersler WHERE sahip_id=?", (int(uid),)).fetchone()[0]


# ---------- son açılan ders (her girişte yeniden sorulmasın)
def son_ders(uid):
    with db.get_conn() as conn:
        r = conn.execute("SELECT deger FROM user_ayar WHERE user_id=? AND anahtar='son_ders'", (int(uid),)).fetchone()
    return r[0] if r else None


def son_ders_ata(uid, kod):
    with db.get_conn() as conn:
        conn.execute("INSERT INTO user_ayar (user_id, anahtar, deger) VALUES (?, 'son_ders', ?) "
                     "ON CONFLICT(user_id, anahtar) DO UPDATE SET deger=excluded.deger", (int(uid), kod))


# ---------- eski sürümlerden geçiş
def eskileri_aktar():
    """Eski sürümün sabit üç dersi (verisi olanlar) yönetici hesabına bağlanır; böylece mevcut haberler,
    kaynaklar ve videolar kaybolmaz. Yönetici henüz yoksa hiçbir şey yapmaz."""
    import konular
    import tasarim
    with db.get_conn() as conn:
        yonetici = conn.execute("SELECT id FROM users WHERE yonetici=1 ORDER BY id LIMIT 1").fetchone()
        if not yonetici:
            return 0
        eklenen = 0
        for kod, preset in konular.KONULAR.items():
            if conn.execute("SELECT 1 FROM dersler WHERE kod=?", (kod,)).fetchone():
                continue
            veri = any(conn.execute(f"SELECT 1 FROM {t} WHERE konu=? LIMIT 1", (kod,)).fetchone()
                       for t in ("sources", "items", "videos"))
            if not veri:
                continue
            cur = conn.execute("INSERT OR IGNORE INTO dersler (kod, sahip_id, ad, ayar) VALUES (?, ?, ?, ?)",
                               (kod, yonetici[0], preset["ad"],
                                json.dumps(tasarim.eski_cfg(preset), ensure_ascii=False)))
            eklenen += cur.rowcount
    return eklenen
