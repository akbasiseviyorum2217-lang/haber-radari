"""Panel olmadan arka planda tarama.

  python worker.py             sürekli çalışır; sıklık ve sessiz saatler panelin Ayarlar sekmesinden okunur
  python worker.py --bir-kez   tek tur yapıp çıkar (Windows Görev Zamanlayıcı için)

baslat.bat ve baslat_gizli.vbs bunu panelle birlikte kendiliğinden başlatır.
İkisi aynı anda çalışsa da veritabanındaki kilit sayesinde taramalar çakışmaz."""
import argparse
import time

import db
import tarayici
import zamanlayici


def _yazdir(sonuc, rapor):
    for r in rapor:
        durum = f"HATA: {r['hata']}" if r["hata"] else f"{r['taranan']} tarandı, {r['yeni']} yeni"
        print(f"   {r['kaynak']}: {durum}")
    if sonuc.get("atlandi"):
        print(f"[{time.strftime('%H:%M:%S')}] Atlandı: {sonuc['hata']}")
        return
    print(f"[{time.strftime('%H:%M:%S')}] {sonuc['yeni']} yeni haber, {sonuc['puanlanan']} puanlandı, "
          f"{sonuc['kalan']} sırada, {sonuc['bildirilen']} bildirim, {sonuc['kaynak_hata']} kaynak hatası "
          f"({sonuc['sure_sn']:.0f} sn)." + (f" Uyarı: {sonuc['hata']}" if sonuc["hata"] else ""))


def _tara(tur_adi):
    print(f"[{time.strftime('%H:%M:%S')}] Tarama başlıyor...")
    rapor = []
    son = {"t": 0}

    def _ilerleme(yapilan, toplam):
        if time.time() - son["t"] > 20:
            son["t"] = time.time()
            print(f"[{time.strftime('%H:%M:%S')}] Puanlama: {yapilan}/{toplam}", flush=True)

    sonuc = tarayici.tara(tur_adi, ilerleme=_ilerleme, kaynak_raporu=rapor)
    _yazdir(sonuc, rapor)
    return sonuc


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bir-kez", action="store_true", help="tek tur tarayıp çık")
    args = ap.parse_args()
    db.init_db()
    if args.bir_kez:
        _tara("worker")
    else:
        print("Sürekli çalışıyor. Sıklık ve sessiz saatler panelin Ayarlar sekmesinden okunur. Durdurmak için Ctrl + C.")
        uyarildi = False
        while True:
            if db.ayar_oku("oto_acik") != "1":
                if not uyarildi:
                    print("Otomatik tarama kapalı; panelde Ayarlar > Otomatik tarama anahtarını açınca başlar. Bekleniyor...")
                    uyarildi = True
            else:
                uyarildi = False
                try:
                    zamanlayici.tur("worker", tara_fn=_tara)
                except Exception as e:
                    print("Hata:", e)
            time.sleep(zamanlayici.KONTROL_ARALIGI)
