"""Yerel haberler.db (SQLite) verilerini Postgres'e aktarır. Kaynak dosyaya dokunmaz; tekrar çalıştırmak güvenlidir
(zaten aktarılan kayıtlar atlanır).

  Windows (PowerShell):   $env:DATABASE_URL="postgresql://..."; python tasi_postgres.py haberler.db
  Linux/Mac:              DATABASE_URL="postgresql://..." python tasi_postgres.py haberler.db

Oturumlar aktarılmaz; herkes bir kez yeniden giriş yapar."""
import os
import sqlite3
import sys

if not os.getenv("DATABASE_URL"):
    sys.exit("DATABASE_URL tanımlı değil. Postgres bağlantı adresini ortam değişkeni olarak verin.")

import db

# bağımlılık sırasıyla
TABLOLAR = ["users", "dersler", "items", "sources", "videos", "user_items", "user_blocked", "user_video_fav",
            "konumlar", "derin_ozetler", "ozel_aramalar", "user_ayar", "tarama_ayar", "tarama_gecmisi", "x_kullanim"]
SIRALI = {"users": "id", "items": "id", "sources": "id", "ozel_aramalar": "id", "tarama_gecmisi": "id"}


def main(yol):
    if not os.path.exists(yol):
        sys.exit(f"{yol} bulunamadı.")
    kaynak = sqlite3.connect(f"file:{yol}?mode=ro", uri=True)
    db.init_db()
    toplam = {}
    with db.get_conn() as hedef:
        for t in TABLOLAR:
            if not kaynak.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone():
                continue
            kol_k = [r[1] for r in kaynak.execute(f"PRAGMA table_info({t})")]
            kol_h = set(db._kolonlar(hedef, t))
            kol = [k for k in kol_k if k in kol_h]
            satirlar = kaynak.execute(f"SELECT {', '.join(kol)} FROM {t}").fetchall()
            for i in range(0, len(satirlar), 500):
                hedef.executemany(
                    f"INSERT OR IGNORE INTO {t} ({', '.join(kol)}) VALUES ({', '.join('?' * len(kol))})",
                    satirlar[i:i + 500])
            toplam[t] = len(satirlar)
        for t, k in SIRALI.items():       # numaralayıcıyı en büyük numaranın ilerisine al
            hedef.execute(f"SELECT setval(pg_get_serial_sequence('{t}', '{k}'), "
                          f"COALESCE((SELECT MAX({k}) FROM {t}), 1), (SELECT MAX({k}) FROM {t}) IS NOT NULL)")
    for t, n in toplam.items():
        print(f"  {t}: {n} kayıt")
    print("Aktarım tamamlandı.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "haberler.db")
