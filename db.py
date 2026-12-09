import os
import re
import hmac
import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import date
from email.utils import parsedate_to_datetime

import json

VARSAYILAN_KONU = "su_urunleri"   # yalnızca eski kayıtların varsayılanı; yeni dersler rastgele kod alır

DB_PATH = os.getenv("HABER_DB", "haberler.db")


def postgres_mi():
    """DATABASE_URL tanımlıysa veriler Postgres'te tutulur (bulutta çalışırken); değilse yerel SQLite dosyasında."""
    return bool(os.getenv("DATABASE_URL"))


_PG_ZAMAN = "(to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'))"


def _pg_sql(sql):
    """SQLite biçiminde yazılmış sorguyu Postgres'e çevirir."""
    sql = sql.replace("%", "%%").replace("?", "%s")
    ignore = re.search(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", sql, re.I) is not None
    if ignore:
        sql = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", sql, flags=re.I).rstrip().rstrip(";")
        sql += " ON CONFLICT DO NOTHING"
    sql = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "BIGSERIAL PRIMARY KEY", sql, flags=re.I)
    sql = re.sub(r"\bINTEGER\b", "BIGINT", sql)
    sql = re.sub(r"\bREAL\b", "DOUBLE PRECISION", sql)
    sql = sql.replace("CURRENT_TIMESTAMP", _PG_ZAMAN)
    return sql


class _PgImlec:
    def __init__(self, imlec):
        self._i = imlec

    def fetchone(self):
        return self._i.fetchone() if self._i.description else None

    def fetchall(self):
        return self._i.fetchall() if self._i.description else []

    @property
    def rowcount(self):
        return self._i.rowcount

    @property
    def description(self):
        return self._i.description

    def __iter__(self):
        return iter(self.fetchall())


class _PgBaglanti:
    """sqlite3 bağlantısı gibi kullanılır: execute / executemany; '?' parametreleri ve SQLite söz dizimi çevrilir."""
    def __init__(self, baglanti):
        self._b = baglanti

    def execute(self, sql, params=()):
        im = self._b.cursor()
        im.execute(_pg_sql(sql), tuple(params))
        return _PgImlec(im)

    def executemany(self, sql, satirlar):
        im = self._b.cursor()
        im.executemany(_pg_sql(sql), [tuple(p) for p in satirlar])
        return _PgImlec(im)

    def commit(self):
        self._b.commit()


_havuz = None


def _pg_havuz():
    global _havuz
    if _havuz is None:
        from psycopg_pool import ConnectionPool
        _havuz = ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=6, open=True, timeout=30,
                                check=ConnectionPool.check_connection,
                                kwargs={"prepare_threshold": None, "autocommit": False})
        import atexit
        atexit.register(lambda: _havuz.close() if _havuz else None)
    return _havuz


@contextmanager
def get_conn():
    if postgres_mi():
        with _pg_havuz().connection() as c:       # bloğun sonunda commit, hatada rollback
            yield _PgBaglanti(c)
        return
    conn = sqlite3.connect(DB_PATH, timeout=30)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def sorgu_df(sql, params=()):
    """Sorguyu pandas DataFrame olarak döndürür (iki veritabanında da çalışır)."""
    import pandas as pd
    with get_conn() as conn:
        im = conn.execute(sql, params)
        kolonlar = [d[0] for d in im.description]
        return pd.DataFrame(im.fetchall(), columns=kolonlar)


def _kolonlar(conn, tablo):
    if postgres_mi():
        return [r[0] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = current_schema() "
            "AND table_name = ?", (tablo,))]
    return [r[1] for r in conn.execute(f"PRAGMA table_info({tablo})")]


def tarih_iso(metin, yedek=None):
    """Kaynaktan gelen tarih metnini YYYY-AA-GG biçimine çevirir."""
    metin = (metin or "").strip()
    if re.match(r"\d{4}-\d{2}-\d{2}", metin):
        return metin[:10]
    try:
        return parsedate_to_datetime(metin).date().isoformat()
    except Exception:
        return (yedek or date.today().isoformat())[:10]


# Aynı bağlantı farklı derslerde ayrı kayıt olabilsin diye benzersizlik (adres + ders) üzerindedir.
ITEMS_SQL = """CREATE TABLE IF NOT EXISTS {ad} (
    id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT, title TEXT, source TEXT, published TEXT, summary TEXT,
    score INTEGER, ai_summary TEXT, notified INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'yeni', pub_date TEXT, konu TEXT DEFAULT 'su_urunleri', konum_denendi INTEGER DEFAULT 0,
    UNIQUE (url, konu))"""
SOURCES_SQL = """CREATE TABLE IF NOT EXISTS {ad} (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, url TEXT, kind TEXT DEFAULT 'haber', active INTEGER DEFAULT 1,
    last_id TEXT, extra TEXT, konu TEXT DEFAULT 'su_urunleri', UNIQUE (url, konu))"""
VIDEOS_SQL = """CREATE TABLE IF NOT EXISTS {ad} (
    video_id TEXT, title TEXT, channel TEXT, published TEXT, views INTEGER, duration TEXT, description TEXT,
    query TEXT, score INTEGER, ai_summary TEXT, favori INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    konu TEXT DEFAULT 'su_urunleri', PRIMARY KEY (video_id, konu))"""
_ESKI_BICIM = {"items": "url TEXT UNIQUE", "sources": "url TEXT UNIQUE", "videos": "video_id TEXT PRIMARY KEY"}
_KOLONLAR = {
    "items": "id, url, title, source, published, summary, score, ai_summary, notified, created_at, status, "
             "pub_date, COALESCE(konu, 'su_urunleri'), konum_denendi",
    "sources": "id, name, url, kind, active, last_id, extra, COALESCE(konu, 'su_urunleri')",
    "videos": "video_id, title, channel, published, views, duration, description, query, score, ai_summary, "
              "favori, created_at, COALESCE(konu, 'su_urunleri')",
}
_HEDEF = {
    "items": "id, url, title, source, published, summary, score, ai_summary, notified, created_at, status, "
             "pub_date, konu, konum_denendi",
    "sources": "id, name, url, kind, active, last_id, extra, konu",
    "videos": "video_id, title, channel, published, views, duration, description, query, score, ai_summary, "
              "favori, created_at, konu",
}
_SQL = {"items": ITEMS_SQL, "sources": SOURCES_SQL, "videos": VIDEOS_SQL}


def _benzersizligi_guncelle(conn):
    """Eski sürümlerde adres (veya video kimliği) tek başına benzersizdi; iki ders aynı kaynağı izleyemezdi.
    Tabloyu (adres, ders) benzersizliğiyle yeniden kurar. Kayıt numaraları korunur. Birden çok süreç aynı anda
    başlatsa da kilit sayesinde yalnızca biri çalıştırır."""
    if postgres_mi():
        return                              # Postgres'te tablolar zaten yeni biçimde kurulur
    def gerekli(tablo):
        r = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (tablo,)).fetchone()
        return bool(r and _ESKI_BICIM[tablo] in r[0])
    if not any(gerekli(t) for t in _ESKI_BICIM):
        return
    conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    for tablo in _ESKI_BICIM:
        if not gerekli(tablo):          # kilidi beklerken başka süreç yapmış olabilir
            continue
        conn.execute(f"ALTER TABLE {tablo} RENAME TO {tablo}_eski")
        conn.execute(_SQL[tablo].format(ad=tablo).replace("IF NOT EXISTS ", ""))
        conn.execute(f"INSERT OR IGNORE INTO {tablo} ({_HEDEF[tablo]}) SELECT {_KOLONLAR[tablo]} FROM {tablo}_eski")
        conn.execute(f"DROP TABLE {tablo}_eski")
    conn.commit()


_HAZIR = set()


def init_db():
    anahtar = os.getenv("DATABASE_URL") or os.path.abspath(DB_PATH)
    if anahtar in _HAZIR and (postgres_mi() or os.path.exists(DB_PATH)):
        return                              # bu süreçte zaten kuruldu (her sayfa yenilemesinde tekrarlanmasın)
    _init_db()
    _HAZIR.add(anahtar)


def _init_db():
    with get_conn() as conn:
        if postgres_mi():                   # birden çok süreç aynı anda kurulum yapmasın
            conn.execute("SELECT pg_advisory_xact_lock(727274)")
        conn.execute(ITEMS_SQL.format(ad="items"))
        kolonlar = _kolonlar(conn, "items")
        if "status" not in kolonlar:
            conn.execute("ALTER TABLE items ADD COLUMN status TEXT DEFAULT 'yeni'")
        if "pub_date" not in kolonlar:
            conn.execute("ALTER TABLE items ADD COLUMN pub_date TEXT")
        if "konu" not in kolonlar:
            conn.execute("ALTER TABLE items ADD COLUMN konu TEXT DEFAULT 'su_urunleri'")
        if "konum_denendi" not in kolonlar:
            conn.execute("ALTER TABLE items ADD COLUMN konum_denendi INTEGER DEFAULT 0")

        conn.execute(SOURCES_SQL.format(ad="sources"))
        kk = _kolonlar(conn, "sources")
        if "last_id" not in kk:
            conn.execute("ALTER TABLE sources ADD COLUMN last_id TEXT")
        if "extra" not in kk:
            conn.execute("ALTER TABLE sources ADD COLUMN extra TEXT")
        if "konu" not in kk:
            conn.execute("ALTER TABLE sources ADD COLUMN konu TEXT DEFAULT 'su_urunleri'")
        conn.execute("CREATE TABLE IF NOT EXISTS x_kullanim (ay TEXT PRIMARY KEY, harcama REAL DEFAULT 0)")
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ad TEXT UNIQUE, parola_hash TEXT, tuz TEXT,
            yonetici INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER, bitis REAL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_items (
            user_id INTEGER, item_id INTEGER, durum TEXT, PRIMARY KEY (user_id, item_id))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_blocked (
            user_id INTEGER, ad TEXT, PRIMARY KEY (user_id, ad))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_video_fav (
            user_id INTEGER, video_id TEXT, PRIMARY KEY (user_id, video_id))""")
        conn.execute("CREATE TABLE IF NOT EXISTS giris_hata (ad TEXT, ts REAL)")
        conn.execute("""CREATE TABLE IF NOT EXISTS konumlar (
            item_id INTEGER, yer TEXT, kaynak TEXT DEFAULT 'otomatik', PRIMARY KEY (item_id, yer))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS derin_ozetler (
            item_id INTEGER PRIMARY KEY, veri TEXT, kaynak TEXT, url TEXT, karakter INTEGER, model TEXT,
            olusturma TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("CREATE TABLE IF NOT EXISTS tarama_ayar (anahtar TEXT PRIMARY KEY, deger TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS tarama_kilit (ad TEXT PRIMARY KEY, bitis REAL)")
        conn.execute("""CREATE TABLE IF NOT EXISTS tarama_gecmisi (
            id INTEGER PRIMARY KEY AUTOINCREMENT, baslangic TEXT, tur TEXT, yeni INTEGER DEFAULT 0,
            puanlanan INTEGER DEFAULT 0, kalan INTEGER DEFAULT 0, bildirilen INTEGER DEFAULT 0,
            kaynak_hata INTEGER DEFAULT 0, hata TEXT, sure_sn REAL DEFAULT 0)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS ozel_aramalar (
            id INTEGER PRIMARY KEY AUTOINCREMENT, konu TEXT, ifade TEXT, dil TEXT DEFAULT 'tr',
            UNIQUE (konu, ifade))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS dersler (
            kod TEXT PRIMARY KEY, sahip_id INTEGER, ad TEXT, ayar TEXT,
            olusturma TEXT DEFAULT CURRENT_TIMESTAMP)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS user_ayar (
            user_id INTEGER, anahtar TEXT, deger TEXT, PRIMARY KEY (user_id, anahtar))""")

        conn.execute(VIDEOS_SQL.format(ad="videos"))
        vk = _kolonlar(conn, "videos")
        if "konu" not in vk:
            conn.execute("ALTER TABLE videos ADD COLUMN konu TEXT DEFAULT 'su_urunleri'")
        _benzersizligi_guncelle(conn)

        # eski kayıtların tarihlerini doldur
        bos = conn.execute(
            "SELECT id, published, created_at FROM items WHERE pub_date IS NULL").fetchall()
        if bos:
            conn.executemany(
                "UPDATE items SET pub_date=? WHERE id=?",
                [(tarih_iso(p, c), i) for i, p, c in bos])
    import dersler
    dersler.eskileri_aktar()


# ---------- haberler ----------
def add_if_new(item):
    """Yeniyse kaydeder ve True döner, daha önce varsa False."""
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO items (url, title, source, published, summary, pub_date, konu) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (item["url"], item["title"], item["source"], item["published"],
             item["summary"], item.get("pub_date"), item.get("konu") or VARSAYILAN_KONU))
        return cur.rowcount == 1


def add_many_if_new(items):
    """Birçok haberi tek sorguda ekler; yeni eklenenlerin url listesini döner (gidiş-geliş sayısını azaltır)."""
    gorulen, temiz = set(), []
    for it in items:
        u = it.get("url")
        if u and u not in gorulen:
            gorulen.add(u)
            temiz.append(it)
    eklenen = set()
    for i in range(0, len(temiz), 100):
        parca = temiz[i:i + 100]
        degerler, params = [], []
        for it in parca:
            degerler.append("(?, ?, ?, ?, ?, ?, ?)")
            params += [it["url"], it["title"], it["source"], it["published"], it["summary"],
                       it.get("pub_date"), it.get("konu") or VARSAYILAN_KONU]
        sql = ("INSERT INTO items (url, title, source, published, summary, pub_date, konu) VALUES "
               + ", ".join(degerler) + " ON CONFLICT DO NOTHING RETURNING url")
        with get_conn() as conn:
            eklenen.update(r[0] for r in conn.execute(sql, params).fetchall())
    return eklenen


def durum_guncelle(id_, durum):
    with get_conn() as conn:
        conn.execute("UPDATE items SET status=? WHERE id=?", (durum, int(id_)))


def toplu_durum(idler, durum):
    with get_conn() as conn:
        conn.executemany("UPDATE items SET status=? WHERE id=?",
                         [(durum, int(i)) for i in idler])


def bekleyen_sayisi(konu=None):
    with get_conn() as conn:
        if konu:
            return conn.execute("SELECT COUNT(*) FROM items WHERE score IS NULL AND konu=?", (konu,)).fetchone()[0]
        return conn.execute("SELECT COUNT(*) FROM items WHERE score IS NULL").fetchone()[0]


def puanlari_sifirla(konu=None):
    with get_conn() as conn:
        if konu:
            conn.execute("UPDATE items SET score=NULL, ai_summary=NULL WHERE konu=?", (konu,))
        else:
            conn.execute("UPDATE items SET score=NULL, ai_summary=NULL")


def bildirilen_sayisi():
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM items WHERE notified=1").fetchone()[0]


def kullanici_ayar_oku(uid, anahtar, varsayilan=None):
    with get_conn() as conn:
        r = conn.execute("SELECT deger FROM user_ayar WHERE user_id=? AND anahtar=?", (int(uid), anahtar)).fetchone()
    return r[0] if r else varsayilan


def kullanici_ayar_yaz(uid, anahtar, deger):
    with get_conn() as conn:
        conn.execute("INSERT INTO user_ayar (user_id, anahtar, deger) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id, anahtar) DO UPDATE SET deger=excluded.deger",
                     (int(uid), anahtar, str(deger)))


def kullanici_haberlerini_bildirildi_say(uid):
    """Bildirim yeni açılan kullanıcının eski haberleri için mesaj yağmasın."""
    with get_conn() as conn:
        conn.execute("UPDATE items SET notified=1 WHERE notified=0 AND konu IN "
                     "(SELECT kod FROM dersler WHERE sahip_id=?)", (int(uid),))


def hepsini_bildirildi_say():
    with get_conn() as conn:
        conn.execute("UPDATE items SET notified=1 WHERE notified=0")


def ozet_ayir(ai_summary):
    """'[kategori] özet' biçimindeki metni (kategori, özet) olarak ayırır."""
    if not isinstance(ai_summary, str) or not ai_summary:
        return ("", "")
    m = re.match(r"^\[(\w+)\]\s*(.*)$", ai_summary, re.S)
    return (m.group(1), m.group(2)) if m else ("diger", ai_summary)


# ---------- kaynaklar ----------
def kaynaklari_getir(sadece_aktif=False, konu=None):
    kosul, params = [], []
    if sadece_aktif:
        kosul.append("active=1")
    if konu:
        kosul.append("konu=?")
        params.append(konu)
    sorgu = "SELECT id, name, url, kind, active, last_id, extra, konu FROM sources"
    if kosul:
        sorgu += " WHERE " + " AND ".join(kosul)
    with get_conn() as conn:
        satirlar = conn.execute(sorgu + " ORDER BY id", params).fetchall()
    return [dict(id=a, name=b, url=c, kind=d, active=e, last_id=f, extra=g, konu=h)
            for a, b, c, d, e, f, g, h in satirlar]


def kaynak_x_guncelle(id_, last_id, extra):
    with get_conn() as conn:
        conn.execute("UPDATE sources SET last_id=?, extra=? WHERE id=?", (last_id, extra, int(id_)))


def kaynak_ekle(name, url, kind="haber", konu=None, extra=None):
    """Eklendiyse True, aynı adres zaten varsa False döner."""
    with get_conn() as conn:
        cur = conn.execute("INSERT OR IGNORE INTO sources (name, url, kind, konu, extra) VALUES (?, ?, ?, ?, ?)",
                           (name, url, kind, konu or VARSAYILAN_KONU, extra))
        return cur.rowcount == 1


def kaynak_durum(id_, aktif):
    with get_conn() as conn:
        conn.execute("UPDATE sources SET active=? WHERE id=?", (1 if aktif else 0, int(id_)))


def kaynak_sil(id_):
    with get_conn() as conn:
        conn.execute("DELETE FROM sources WHERE id=?", (int(id_),))


# ---------- video arşivi ----------
def video_kaydet(v, sorgu, konu=None):
    """Yeni videoysa kaydeder (True), zaten arşivdeyse görüntülenme sayısını günceller (False)."""
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO videos (video_id, title, channel, published, views, duration, "
            "description, query, konu) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (v["video_id"], v["title"], v["channel"], v["published"], v["views"],
             v["duration"], v["description"], sorgu, konu or VARSAYILAN_KONU))
        if cur.rowcount == 0:
            conn.execute("UPDATE videos SET views=? WHERE video_id=? AND konu=?",
                         (v["views"], v["video_id"], konu or VARSAYILAN_KONU))
        return cur.rowcount == 1


def video_bekleyen_sayisi(konu=None):
    with get_conn() as conn:
        if konu:
            return conn.execute("SELECT COUNT(*) FROM videos WHERE score IS NULL AND konu=?", (konu,)).fetchone()[0]
        return conn.execute("SELECT COUNT(*) FROM videos WHERE score IS NULL").fetchone()[0]


def video_sil(video_id, konu):
    with get_conn() as conn:
        conn.execute("DELETE FROM videos WHERE video_id=? AND konu=?", (video_id, konu))


def video_puanlari_sifirla(konu=None):
    with get_conn() as conn:
        if konu:
            conn.execute("UPDATE videos SET score=NULL, ai_summary=NULL WHERE konu=?", (konu,))
        else:
            conn.execute("UPDATE videos SET score=NULL, ai_summary=NULL")


# ====================================================== kullanıcılar ve oturum
def _hash(parola, tuz_hex):
    return hashlib.pbkdf2_hmac("sha256", parola.encode("utf-8"), bytes.fromhex(tuz_hex), 200_000).hex()


_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _ad_temizle(ad):
    """Boşluk ve Türkçe karakterleri düzeltir: 'Sefa Kaplan' -> 'sefa.kaplan'."""
    ad = " ".join((ad or "").split())
    return ad.translate(_TR).lower().replace(" ", ".")


def kullanici_olustur(ad, parola):
    """(basarili_mi, mesaj). İlk kayıt olan kullanıcı yönetici olur ve eski ortak
    favori/okundu kayıtları ona aktarılır."""
    ad = _ad_temizle(ad)
    if not re.fullmatch(r"[a-z0-9._-]{3,30}", ad):
        return False, "Kullanıcı adı 3-30 karakter olmalı; yalnızca harf (a-z), rakam, nokta, tire ve alt çizgi içerebilir."
    if len(parola or "") < 8:
        return False, "Parola en az 8 karakter olmalı."
    tuz = secrets.token_hex(16)
    with get_conn() as conn:
        ilk = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
        satir = conn.execute("INSERT INTO users (ad, parola_hash, tuz, yonetici) VALUES (?, ?, ?, ?) "
                             "ON CONFLICT(ad) DO NOTHING RETURNING id",
                             (ad, _hash(parola, tuz), tuz, 1 if ilk else 0)).fetchone()
        if not satir:
            return False, "Bu kullanıcı adı alınmış."
        uid = satir[0]
        if ilk:
            conn.execute("INSERT OR IGNORE INTO user_items (user_id, item_id, durum) "
                         "SELECT ?, id, status FROM items WHERE status IN ('favori', 'okundu')", (uid,))
            conn.execute("INSERT OR IGNORE INTO user_video_fav (user_id, video_id) "
                         "SELECT ?, video_id FROM videos WHERE favori=1", (uid,))
    if ilk:
        import dersler
        dersler.eskileri_aktar()
    return True, "Yönetici hesabınız oluşturuldu." if ilk else "Hesabınız oluşturuldu."


def kullanici_dogrula(ad, parola):
    """(kullanici_sozlugu | None, hata_mesaji). 10 dakikada 5 hatalı denemeden sonra geçici kilit koyar."""
    ad = _ad_temizle(ad)
    simdi = time.time()
    with get_conn() as conn:
        conn.execute("DELETE FROM giris_hata WHERE ts < ?", (simdi - 600,))
        hata_sayisi = conn.execute("SELECT COUNT(*) FROM giris_hata WHERE ad=?", (ad,)).fetchone()[0]
        if hata_sayisi >= 5:
            return None, "Çok fazla hatalı deneme. Lütfen birkaç dakika sonra tekrar deneyin."
        r = conn.execute("SELECT id, ad, parola_hash, tuz, yonetici FROM users WHERE ad=?", (ad,)).fetchone()
        # kullanıcı yoksa da aynı işlem süresi harcanır (ad sızdırmamak için)
        hesap = _hash(parola or "", r[3] if r else "00" * 16)
        if r and hmac.compare_digest(hesap, r[2]):
            conn.execute("DELETE FROM giris_hata WHERE ad=?", (ad,))
            return {"id": r[0], "ad": r[1], "yonetici": bool(r[4])}, ""
        conn.execute("INSERT INTO giris_hata (ad, ts) VALUES (?, ?)", (ad, simdi))
    return None, "Kullanıcı adı veya parola hatalı."


def oturum_olustur(user_id, gun=30):
    token = secrets.token_urlsafe(32)
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE bitis < ?", (time.time(),))
        conn.execute("INSERT INTO sessions (token_hash, user_id, bitis) VALUES (?, ?, ?)",
                     (hashlib.sha256(token.encode()).hexdigest(), int(user_id), time.time() + gun * 86400))
    return token


def oturum_kullanici(token):
    if not token:
        return None
    with get_conn() as conn:
        r = conn.execute(
            "SELECT u.id, u.ad, u.yonetici FROM sessions s JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash=? AND s.bitis > ?",
            (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()
    return {"id": r[0], "ad": r[1], "yonetici": bool(r[2])} if r else None


def oturum_hepsini_sil(user_id):
    """Kullanıcının tüm saklı oturumlarını (çerez, depo, kişisel bağlantı) geçersiz kılar."""
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id=?", (int(user_id),))


def oturum_sil(token):
    if token:
        with get_conn() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(token.encode()).hexdigest(),))


def parola_degistir(user_id, eski, yeni):
    if len(yeni or "") < 8:
        return False, "Yeni parola en az 8 karakter olmalı."
    with get_conn() as conn:
        r = conn.execute("SELECT parola_hash, tuz FROM users WHERE id=?", (int(user_id),)).fetchone()
        if not r or not hmac.compare_digest(_hash(eski or "", r[1]), r[0]):
            return False, "Mevcut parola hatalı."
        tuz = secrets.token_hex(16)
        conn.execute("UPDATE users SET parola_hash=?, tuz=? WHERE id=?", (_hash(yeni, tuz), tuz, int(user_id)))
        conn.execute("DELETE FROM sessions WHERE user_id=?", (int(user_id),))  # diğer oturumları kapat
    return True, "Parola değiştirildi."


def kullanicilari_getir():
    with get_conn() as conn:
        satirlar = conn.execute("SELECT id, ad, yonetici, created_at FROM users ORDER BY id").fetchall()
    return [dict(id=a, ad=b, yonetici=bool(c), created_at=d) for a, b, c, d in satirlar]


def kullanici_sil(user_id):
    import dersler
    dersler.sahibin_derslerini_sil(user_id)
    with get_conn() as conn:
        for t in ("user_items", "user_blocked", "user_video_fav", "sessions", "user_ayar"):
            conn.execute(f"DELETE FROM {t} WHERE user_id=?", (int(user_id),))
        conn.execute("DELETE FROM users WHERE id=?", (int(user_id),))


def kullanici_devret(eski_id, yeni_id, eski_hesabi_sil=False):
    """Eski kullanıcının derslerini (kaynak ve ayarlarıyla), favori/okundu işaretlerini, engelli kaynaklarını ve video
    favorilerini yeni kullanıcıya geçirir. Yeni kullanıcıda zaten olan kayıtlar korunur. Telegram/e-posta ayarları
    kişiye özel olduğu için geçmez. (devredilen_ders_sayisi, hata) döner."""
    eski, yeni = int(eski_id), int(yeni_id)
    if eski == yeni:
        return 0, "Eski ve yeni kullanıcı aynı olamaz."
    with get_conn() as conn:
        var = {r[0]: r[1] for r in conn.execute("SELECT id, yonetici FROM users WHERE id IN (?, ?)", (eski, yeni)).fetchall()}
        if eski not in var or yeni not in var:
            return 0, "Kullanıcı bulunamadı."
        if eski_hesabi_sil and var[eski]:
            return 0, "Yönetici hesabı bu yolla silinemez. Önce yönetici yetkisi başka bir hesapta olmalı."
        n = conn.execute("SELECT COUNT(*) FROM dersler WHERE sahip_id=?", (eski,)).fetchone()[0]
        conn.execute("UPDATE dersler SET sahip_id=? WHERE sahip_id=?", (yeni, eski))
        conn.execute("INSERT OR IGNORE INTO user_items (user_id, item_id, durum) "
                     "SELECT ?, item_id, durum FROM user_items WHERE user_id=?", (yeni, eski))
        conn.execute("INSERT OR IGNORE INTO user_blocked (user_id, ad) SELECT ?, ad FROM user_blocked WHERE user_id=?",
                     (yeni, eski))
        conn.execute("INSERT OR IGNORE INTO user_video_fav (user_id, video_id) "
                     "SELECT ?, video_id FROM user_video_fav WHERE user_id=?", (yeni, eski))
        conn.execute("DELETE FROM sessions WHERE user_id=?", (eski,))      # eski hesabın açık oturumları kapanır
    if eski_hesabi_sil:
        kullanici_sil(eski)        # dersler artık yeni kullanıcıda olduğundan silinmez
    return n, ""


# ---------- kişiye özel durum, engel ve favoriler ----------
def kd_ata(user_id, item_id, durum):
    """durum: 'favori' | 'okundu' | 'yeni' ('yeni' kaydı siler)."""
    with get_conn() as conn:
        if durum == "yeni":
            conn.execute("DELETE FROM user_items WHERE user_id=? AND item_id=?", (int(user_id), int(item_id)))
        else:
            conn.execute("INSERT INTO user_items (user_id, item_id, durum) VALUES (?, ?, ?) "
                         "ON CONFLICT(user_id, item_id) DO UPDATE SET durum=excluded.durum",
                         (int(user_id), int(item_id), durum))


def kd_toplu(user_id, idler, durum):
    for i in idler:
        kd_ata(user_id, i, durum)


def engel_ekle(user_id, ad):
    ad = (ad or "").strip()
    if ad:
        with get_conn() as conn:
            conn.execute("INSERT OR IGNORE INTO user_blocked (user_id, ad) VALUES (?, ?)", (int(user_id), ad))


def engel_kaldir(user_id, ad):
    with get_conn() as conn:
        conn.execute("DELETE FROM user_blocked WHERE user_id=? AND ad=?", (int(user_id), ad))


def engelleri_getir(user_id):
    with get_conn() as conn:
        return [r[0] for r in conn.execute(
            "SELECT ad FROM user_blocked WHERE user_id=? ORDER BY ad", (int(user_id),))]


def video_fav(user_id, video_id, deger):
    with get_conn() as conn:
        if deger:
            conn.execute("INSERT OR IGNORE INTO user_video_fav (user_id, video_id) VALUES (?, ?)",
                         (int(user_id), video_id))
        else:
            conn.execute("DELETE FROM user_video_fav WHERE user_id=? AND video_id=?", (int(user_id), video_id))


# ---------- kayıtlı özel video aramaları (ders bazlı) ----------
def ozel_arama_ekle(konu, ifade, dil="tr"):
    ifade = " ".join((ifade or "").split())
    if ifade:
        with get_conn() as conn:
            conn.execute("INSERT OR IGNORE INTO ozel_aramalar (konu, ifade, dil) VALUES (?, ?, ?)",
                         (konu, ifade, dil))


def ozel_aramalari_getir(konu):
    with get_conn() as conn:
        return conn.execute("SELECT id, ifade, dil FROM ozel_aramalar WHERE konu=? ORDER BY id", (konu,)).fetchall()


def ozel_arama_sil(id_):
    with get_conn() as conn:
        conn.execute("DELETE FROM ozel_aramalar WHERE id=?", (int(id_),))


# ====================================================== tam metin özetleri (önbellek)
def derin_ozet_getir(item_id):
    with get_conn() as conn:
        r = conn.execute("SELECT veri, kaynak, url, karakter, model, olusturma FROM derin_ozetler WHERE item_id=?",
                         (int(item_id),)).fetchone()
    if not r:
        return None
    try:
        veri = json.loads(r[0])
    except Exception:
        return None
    return dict(veri=veri, kaynak=r[1], url=r[2], karakter=r[3], model=r[4], olusturma=r[5])


def derin_ozet_kaydet(item_id, veri, kaynak, url, karakter, model):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO derin_ozetler (item_id, veri, kaynak, url, karakter, model) VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(item_id) DO UPDATE SET veri=excluded.veri, kaynak=excluded.kaynak, url=excluded.url, "
            "karakter=excluded.karakter, model=excluded.model, olusturma=CURRENT_TIMESTAMP",
            (int(item_id), json.dumps(veri, ensure_ascii=False), kaynak, url, int(karakter), model))


def derin_ozet_sil(item_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM derin_ozetler WHERE item_id=?", (int(item_id),))


def derin_ozet_idleri():
    with get_conn() as conn:
        return {r[0] for r in conn.execute("SELECT item_id FROM derin_ozetler")}


# ====================================================== haber konumları (harita)
def _html_temizle(metin):
    return re.sub(r"<[^>]+>", " ", metin or "")


def konumlari_isle(azami=5000):
    """Puanlanmış ve konumu henüz denenmemiş haberlerin yer adlarını çıkarır. Yerel ve hızlıdır, ağ/yapay zekâ
    kullanmaz. Elle atanmış konumlar korunur. İşlenen haber sayısını döner."""
    import cografya
    with get_conn() as conn:
        satirlar = conn.execute(
            "SELECT id, title, ai_summary, summary FROM items WHERE konum_denendi=0 AND score IS NOT NULL LIMIT ?",
            (azami,)).fetchall()
        for id_, baslik, ai, ozet in satirlar:
            metin = f"{baslik or ''}. {ozet_ayir(ai)[1]}. {_html_temizle(ozet)[:600]}"
            for yer in cografya.bul(metin):
                conn.execute("INSERT OR IGNORE INTO konumlar (item_id, yer, kaynak) VALUES (?, ?, 'otomatik')",
                             (id_, yer))
            conn.execute("UPDATE items SET konum_denendi=1 WHERE id=?", (id_,))
    return len(satirlar)


def konum_tablosu():
    with get_conn() as conn:
        return conn.execute("SELECT item_id, yer, kaynak FROM konumlar").fetchall()


def konum_ata(item_id, yer_kodlari):
    """Haberin konumlarını elle belirlenen listeyle değiştirir (boş liste: 'konumu yok' demektir)."""
    with get_conn() as conn:
        conn.execute("DELETE FROM konumlar WHERE item_id=?", (int(item_id),))
        for k in yer_kodlari:
            conn.execute("INSERT OR IGNORE INTO konumlar (item_id, yer, kaynak) VALUES (?, ?, 'elle')",
                         (int(item_id), k))
        conn.execute("UPDATE items SET konum_denendi=1 WHERE id=?", (int(item_id),))


def konumlari_yeniden_hesapla():
    """Otomatik bulunan konumları siler ve yeniden çıkarır (elle atananlar korunur)."""
    with get_conn() as conn:
        conn.execute("DELETE FROM konumlar WHERE kaynak='otomatik'")
        conn.execute("UPDATE items SET konum_denendi=0 WHERE id NOT IN (SELECT item_id FROM konumlar WHERE kaynak='elle')")
    return konumlari_isle()


# ====================================================== otomatik tarama: ayarlar, kilit, geçmiş
AYAR_VARSAYILAN = {
    "oto_acik": "0",          # otomatik tarama açık mı
    "aralik_dk": "60",        # iki tarama arası dakika
    "sessiz_acik": "0",       # sessiz saatlerde tarama yapma
    "sessiz_bas": "1",        # sessiz saat başlangıcı (0-23)
    "sessiz_bit": "7",        # sessiz saat bitişi (0-23)
    "puanla_azami": "120",    # her turda en fazla kaç haber puanlansın (yapay zekâ kotasını korur)
    "telegram_oto": "0",      # tarama sonrası önemli haberleri Telegram'a gönder
    "telegram_min": "8",      # bildirim için en düşük puan
    "son_tarama": "",         # son taramanın başlama zamanı (ISO, yerel saat)
}


def ayar_oku(anahtar, varsayilan=None):
    with get_conn() as conn:
        r = conn.execute("SELECT deger FROM tarama_ayar WHERE anahtar=?", (anahtar,)).fetchone()
    if r is not None:
        return r[0]
    return AYAR_VARSAYILAN.get(anahtar, varsayilan)


def ayar_yaz(anahtar, deger):
    with get_conn() as conn:
        conn.execute("INSERT INTO tarama_ayar (anahtar, deger) VALUES (?, ?) "
                     "ON CONFLICT(anahtar) DO UPDATE SET deger=excluded.deger", (anahtar, str(deger)))


def kilit_al(ad="tarama", sure_sn=1800):
    """Aynı anda yalnızca bir tarama çalışsın diye kilit alır. Alındıysa True döner. Kilit takılı kalırsa
    (program çökerse) sure_sn sonra kendiliğinden düşer."""
    simdi = time.time()
    with get_conn() as conn:        # tek atomik komut: kilit boşsa ya da süresi dolmuşsa alınır
        r = conn.execute(
            "INSERT INTO tarama_kilit (ad, bitis) VALUES (?, ?) "
            "ON CONFLICT(ad) DO UPDATE SET bitis=excluded.bitis WHERE tarama_kilit.bitis <= ? RETURNING ad",
            (ad, simdi + sure_sn, simdi)).fetchone()
    return r is not None


def kilit_birak(ad="tarama"):
    with get_conn() as conn:
        conn.execute("DELETE FROM tarama_kilit WHERE ad=?", (ad,))


def kilit_hepsini_birak():
    """Takılı kalmış tüm tarama kilitlerini açar (yönetici aracı)."""
    with get_conn() as conn:
        conn.execute("DELETE FROM tarama_kilit")


def kilit_dolu_mu(ad=None):
    """ad verilirse o kilidin (ör. 'tarama:d1a2b3c4'), verilmezse herhangi bir taramanın sürüp sürmediği."""
    with get_conn() as conn:
        if ad:
            r = conn.execute("SELECT bitis FROM tarama_kilit WHERE ad=?", (ad,)).fetchone()
            return bool(r and r[0] > time.time())
        return conn.execute("SELECT COUNT(*) FROM tarama_kilit WHERE bitis > ?", (time.time(),)).fetchone()[0] > 0


def gecmis_ekle(baslangic, tur, yeni=0, puanlanan=0, kalan=0, bildirilen=0, kaynak_hata=0, hata="", sure_sn=0.0):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO tarama_gecmisi (baslangic, tur, yeni, puanlanan, kalan, bildirilen, kaynak_hata, hata, sure_sn) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (baslangic, tur, yeni, puanlanan, kalan, bildirilen, kaynak_hata, (hata or "")[:300], round(sure_sn, 1)))
        conn.execute("DELETE FROM tarama_gecmisi WHERE id NOT IN (SELECT id FROM tarama_gecmisi ORDER BY id DESC LIMIT 200)")


def gecmis_getir(adet=15):
    with get_conn() as conn:
        return conn.execute(
            "SELECT baslangic, tur, yeni, puanlanan, kalan, bildirilen, kaynak_hata, hata, sure_sn "
            "FROM tarama_gecmisi ORDER BY id DESC LIMIT ?", (adet,)).fetchall()
