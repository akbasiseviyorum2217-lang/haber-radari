"""Tek bir tarama turu: kaynakları tara, yeni haberleri puanla, konumları çıkar, istenirse Telegram'a bildir.
Hem panelden (elle), hem arka plan zamanlayıcısından, hem de worker.py'den aynı kod çalışır."""
import time
from datetime import datetime

import db
import ai_filter
import bildirim as notifier
from collector import collect


def _simdi():
    return datetime.now().replace(microsecond=0)


def tara(tur="otomatik", ilerleme=None, kaynak_raporu=None, kaynaklari_tara=True, puanla_azami=None, konu=None):
    """Bir tarama turu çalıştırır. konu verilirse yalnızca o ders, verilmezse tüm dersler (sırayla).
    Kilit ders başına tutulur: bir dersin taraması sürerken başka ders (ve başka öğretmen) kendi dersini tarayabilir.
    Taranmakta olan bir ders atlanır; hiçbir ders taranamadıysa {'atlandi': True} döner.
    kaynaklari_tara=False: yalnızca bekleyenleri puanlar. puanla_azami: bu turda puanlanacak en çok haber, tüm
    dersler için ortak bütçedir (verilmezse Ayarlar'daki değer). Sonuç: yeni, puanlanan, kalan, bildirilen,
    kaynak_hata, hata, sure_sn."""
    import dersler
    kodlar = [konu] if konu else dersler.tum_kodlar()
    alinan = [k for k in kodlar if db.kilit_al(f"tarama:{k}")]
    atlanan = len(kodlar) - len(alinan)
    if not alinan:
        return {"atlandi": True, "hata": "Bu ders şu anda taranıyor, bitince tekrar deneyin." if konu
                else "Tüm dersler şu anda taranıyor."}
    t0 = time.time()
    basla = _simdi()
    sonuc = dict(atlandi=False, yeni=0, puanlanan=0, kalan=0, bildirilen=0, kaynak_hata=0, hata="")
    hatalar = []
    try:
        telegram_acik = bool(notifier.alicilar())
        if telegram_acik and db.bildirilen_sayisi() == 0:
            db.hepsini_bildirildi_say()          # ilk kurulumda eski haberler için bildirim yağmasın

        ai_filter.ortami_yenile()
        anahtar = ai_filter.anahtar_var()
        butce = puanla_azami or int(db.ayar_oku("puanla_azami") or 120)
        if not anahtar:
            hatalar.append(f"{ai_filter.anahtar_adi()} bulunamadı. .env dosyasına ekleyip kaydedin; puanlama atlandı.")
        for kod in alinan:
            try:
                if kaynaklari_tara:
                    print(f"[{time.strftime('%H:%M:%S')}] Ders {kod}: kaynaklar taranıyor...", flush=True)
                    yeni, rapor = collect(kod)
                    print(f"[{time.strftime('%H:%M:%S')}] Ders {kod}: {len(yeni)} yeni haber, "
                          f"{len(rapor)} kaynak tarandı.", flush=True)
                    sonuc["yeni"] += len(yeni)
                    sonuc["kaynak_hata"] += sum(1 for r in rapor if r["hata"])
                    if kaynak_raporu is not None:
                        kaynak_raporu.extend(rapor)
                if anahtar and butce > 0:
                    s = ai_filter.puanla_hepsi(butce, ilerleme, kod)
                    butce -= s["puanlanan"]
                    sonuc["puanlanan"] += s["puanlanan"]
                    if s["hata"]:
                        hatalar.append(f"Puanlama: {s['hata']}")
                        butce = 0                 # kota/hata: diğer derslerde de denemeyi bırak
            except Exception as e:
                hatalar.append(f"Beklenmeyen hata: {str(e)[:150]}")
        sonuc["kalan"] = db.bekleyen_sayisi(konu)
        if atlanan:
            hatalar.append(f"{atlanan} ders başka bir taramada olduğu için atlandı.")

        db.konumlari_isle()

        if telegram_acik:
            n, h = notifier.bildir_hepsi()
            sonuc["bildirilen"] = n
            if h:
                hatalar.append(f"Bildirim: {h}")
    except Exception as e:
        hatalar.append(f"Beklenmeyen hata: {str(e)[:150]}")
    finally:
        sonuc["hata"] = " | ".join(hatalar)
        sonuc["sure_sn"] = time.time() - t0
        if not konu:
            db.ayar_yaz("son_tarama", basla.isoformat())
        db.gecmis_ekle(basla.strftime("%Y-%m-%d %H:%M:%S"), tur, sonuc["yeni"], sonuc["puanlanan"], sonuc["kalan"],
                       sonuc["bildirilen"], sonuc["kaynak_hata"], sonuc["hata"], sonuc["sure_sn"])
        for k in alinan:
            db.kilit_birak(f"tarama:{k}")
    return sonuc
