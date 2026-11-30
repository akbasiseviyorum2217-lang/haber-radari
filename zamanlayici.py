"""Panel çalıştığı sürece arka planda kendiliğinden tarama yapan zamanlayıcı.
Ayarlar (açık/kapalı, sıklık, sessiz saatler) veritabanından okunur; Ayarlar sekmesinden değiştirilir."""
import threading
import time
from datetime import datetime, timedelta

import db
import tarayici

KONTROL_ARALIGI = 30          # saniye: ayarlar ve süre bu sıklıkla kontrol edilir
_is = None
_kilit = threading.Lock()


def _son_tarama():
    s = db.ayar_oku("son_tarama")
    try:
        return datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def sessiz_mi(simdi=None):
    """Sessiz saat aralığında mıyız? (geceyi aşan aralıklar desteklenir: 22 -> 6)"""
    if db.ayar_oku("sessiz_acik") != "1":
        return False
    saat = (simdi or datetime.now()).hour
    bas, bit = int(db.ayar_oku("sessiz_bas")), int(db.ayar_oku("sessiz_bit"))
    if bas == bit:
        return False
    return bas <= saat < bit if bas < bit else (saat >= bas or saat < bit)


def sonraki_tarama(simdi=None, zorla=False):
    """Bir sonraki otomatik taramanın zamanı (süresi geçmişse 'şimdi'). Kapalıysa None."""
    if not zorla and db.ayar_oku("oto_acik") != "1":
        return None
    simdi = simdi or datetime.now()
    son = _son_tarama()
    aralik = timedelta(minutes=max(5, int(db.ayar_oku("aralik_dk") or 60)))
    hedef = simdi if son is None else max(son + aralik, simdi)
    adim = 0
    while sessiz_mi(hedef) and adim < 48:          # sessiz saatteyse bitişine kadar ertele
        hedef = hedef.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        adim += 1
    return hedef


def gerekli_mi(simdi=None, zorla=False):
    sonraki = sonraki_tarama(simdi, zorla)
    return sonraki is not None and (simdi or datetime.now()) >= sonraki


def tur(tur_adi="otomatik", zorla=False, simdi=None, tara_fn=None):
    """Zamanı geldiyse bir tarama turu çalıştırır. Çalıştırdıysa sonucu, yoksa None döner."""
    if gerekli_mi(simdi, zorla):
        return (tara_fn or tarayici.tara)(tur_adi)
    return None


def _dongu(zorla=False, tur_adi="otomatik"):
    while True:
        try:
            tur(tur_adi, zorla)
        except Exception:
            pass
        time.sleep(KONTROL_ARALIGI)


def baslat():
    """Arka plan iş parçacığını (bir kez) başlatır. Birden çok çağrılsa da tek iş parçacığı çalışır."""
    global _is
    with _kilit:
        if _is is None or not _is.is_alive():
            _is = threading.Thread(target=_dongu, name="otomatik-tarama", daemon=True)
            _is.start()
    return _is
