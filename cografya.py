"""Haber metinlerindeki yer adlarını tanıyıp haritada gösterilecek konuma çevirir.

Konumlar yapay zekâdan alınmaz; aşağıdaki sabit listeden eşleştirilir. Böylece uydurma koordinat çıkmaz.
Koordinatlar yaklaşık merkez noktalarıdır (il merkezi, körfezin ortası, limanın bulunduğu yer)."""
import re

# (kod, görünen ad, ek adlar, enlem, boylam, tür, belirsiz)
# tür: deniz | bogaz | korfez | liman | il | ilce | gol
# belirsiz=True: sıradan bir kelimeyle karışabilen adlar (Ordu, Kaş, Kemer...). Yalnızca büyük harfle ve
# ek/'ili' gibi bir bağlamla yazılmışsa eşleşir.
_LISTE = [
    # --- denizler (genel adlar; haritada varsayılan olarak gizlidir)
    ("karadeniz", "Karadeniz", [], 42.60, 34.20, "deniz", False),
    ("marmara_denizi", "Marmara Denizi", [], 40.75, 28.20, "deniz", False),
    ("ege_denizi", "Ege Denizi", [], 38.60, 25.60, "deniz", False),
    ("akdeniz", "Akdeniz", [], 36.00, 31.50, "deniz", False),
    # --- boğazlar
    ("istanbul_bogazi", "İstanbul Boğazı", ["boğaziçi"], 41.12, 29.06, "bogaz", False),
    ("canakkale_bogazi", "Çanakkale Boğazı", ["çanakkale boğazı"], 40.18, 26.40, "bogaz", False),
    # --- körfezler
    ("izmit_korfezi", "İzmit Körfezi", [], 40.72, 29.70, "korfez", False),
    ("gemlik_korfezi", "Gemlik Körfezi", [], 40.43, 29.10, "korfez", False),
    ("saros_korfezi", "Saros Körfezi", [], 40.50, 26.40, "korfez", False),
    ("edremit_korfezi", "Edremit Körfezi", [], 39.55, 26.85, "korfez", False),
    ("candarli_korfezi", "Çandarlı Körfezi", [], 38.92, 26.95, "korfez", False),
    ("izmir_korfezi", "İzmir Körfezi", [], 38.48, 26.85, "korfez", False),
    ("guluk_korfezi", "Güllük Körfezi", [], 37.20, 27.57, "korfez", False),
    ("gokova_korfezi", "Gökova Körfezi", [], 36.95, 27.95, "korfez", False),
    ("fethiye_korfezi", "Fethiye Körfezi", [], 36.62, 29.05, "korfez", False),
    ("antalya_korfezi", "Antalya Körfezi", [], 36.70, 30.70, "korfez", False),
    ("mersin_korfezi", "Mersin Körfezi", [], 36.62, 34.55, "korfez", False),
    ("iskenderun_korfezi", "İskenderun Körfezi", [], 36.65, 36.15, "korfez", False),
    # --- limanlar ve sanayi bölgeleri
    ("aliaga", "Aliağa", ["nemrut"], 38.80, 26.97, "liman", False),
    ("ambarli", "Ambarlı", [], 40.96, 28.68, "liman", False),
    ("haydarpasa", "Haydarpaşa", [], 41.00, 29.02, "liman", False),
    ("tuzla", "Tuzla", [], 40.82, 29.30, "liman", True),
    ("dilovasi", "Dilovası", [], 40.78, 29.54, "liman", False),
    ("derince", "Derince", [], 40.75, 29.83, "liman", False),
    ("yarimca", "Yarımca", [], 40.76, 29.77, "liman", False),
    ("gebze", "Gebze", [], 40.80, 29.43, "ilce", False),
    ("izmit", "İzmit", [], 40.77, 29.94, "ilce", False),
    ("marmara_eregli", "Marmara Ereğlisi", [], 40.97, 27.96, "liman", False),
    ("karadeniz_eregli", "Karadeniz Ereğlisi", ["ereğli"], 41.28, 31.42, "liman", False),
    ("bandirma", "Bandırma", [], 40.35, 27.98, "liman", False),
    ("gemlik", "Gemlik", [], 40.43, 29.16, "ilce", False),
    ("mudanya", "Mudanya", [], 40.38, 28.88, "ilce", False),
    ("erdek", "Erdek", [], 40.40, 27.79, "ilce", False),
    ("dortyol", "Dörtyol", [], 36.84, 36.22, "liman", False),
    ("yumurtalik", "Yumurtalık", [], 36.77, 35.79, "liman", False),
    ("ceyhan", "Ceyhan", [], 37.03, 35.82, "liman", False),
    ("tasucu", "Taşucu", [], 36.32, 33.89, "liman", False),
    # --- iller ve ilçeler (kıyı şeridi)
    ("istanbul", "İstanbul", [], 41.01, 28.98, "il", False),
    ("sile", "Şile", [], 41.18, 29.61, "ilce", False),
    ("kiyikoy", "Kıyıköy", ["midye"], 41.63, 28.10, "ilce", False),
    ("kirklareli", "Kırklareli", [], 41.73, 27.22, "il", False),
    ("tekirdag", "Tekirdağ", [], 40.98, 27.51, "il", False),
    ("canakkale", "Çanakkale", [], 40.15, 26.41, "il", False),
    ("gelibolu", "Gelibolu", [], 40.41, 26.67, "ilce", False),
    ("enez", "Enez", [], 40.72, 26.08, "ilce", False),
    ("balikesir", "Balıkesir", [], 39.65, 27.88, "il", False),
    ("ayvalik", "Ayvalık", [], 39.32, 26.69, "ilce", False),
    ("edremit", "Edremit", [], 39.60, 27.02, "ilce", False),
    ("bursa", "Bursa", [], 40.19, 29.06, "il", False),
    ("yalova", "Yalova", [], 40.65, 29.27, "il", False),
    ("kocaeli", "Kocaeli", [], 40.85, 29.88, "il", False),
    ("sakarya", "Sakarya", [], 40.76, 30.40, "il", False),
    ("karasu", "Karasu", [], 41.10, 30.69, "ilce", True),
    ("duzce", "Düzce", [], 40.84, 31.16, "il", False),
    ("akcakoca", "Akçakoca", [], 41.09, 31.12, "ilce", False),
    ("zonguldak", "Zonguldak", [], 41.45, 31.80, "il", False),
    ("bartin", "Bartın", [], 41.63, 32.34, "il", False),
    ("amasra", "Amasra", [], 41.75, 32.39, "ilce", False),
    ("kastamonu", "Kastamonu", ["inebolu"], 41.38, 33.78, "il", False),
    ("sinop", "Sinop", [], 42.03, 35.15, "il", False),
    ("samsun", "Samsun", [], 41.29, 36.33, "il", False),
    ("unye", "Ünye", [], 41.13, 37.28, "ilce", False),
    ("ordu", "Ordu", [], 40.98, 37.88, "il", True),
    ("giresun", "Giresun", [], 40.91, 38.39, "il", False),
    ("trabzon", "Trabzon", [], 41.00, 39.72, "il", False),
    ("rize", "Rize", [], 41.02, 40.52, "il", False),
    ("hopa", "Hopa", [], 41.40, 41.42, "ilce", False),
    ("izmir", "İzmir", [], 38.42, 27.14, "il", False),
    ("cesme", "Çeşme", [], 38.32, 26.30, "ilce", False),
    ("dikili", "Dikili", [], 39.07, 26.89, "ilce", False),
    ("aydin", "Aydın", [], 37.85, 27.84, "il", True),
    ("kusadasi", "Kuşadası", [], 37.86, 27.26, "ilce", False),
    ("didim", "Didim", [], 37.38, 27.27, "ilce", False),
    ("mugla", "Muğla", [], 37.22, 28.36, "il", False),
    ("bodrum", "Bodrum", [], 37.04, 27.43, "ilce", False),
    ("milas", "Milas", [], 37.31, 27.78, "ilce", False),
    ("datca", "Datça", [], 36.73, 27.69, "ilce", False),
    ("marmaris", "Marmaris", [], 36.85, 28.27, "ilce", False),
    ("fethiye", "Fethiye", [], 36.65, 29.12, "ilce", False),
    ("kas", "Kaş", [], 36.20, 29.64, "ilce", True),
    ("kemer", "Kemer", [], 36.60, 30.56, "ilce", True),
    ("antalya", "Antalya", [], 36.89, 30.71, "il", False),
    ("alanya", "Alanya", [], 36.54, 31.99, "ilce", False),
    ("anamur", "Anamur", [], 36.08, 32.84, "ilce", False),
    ("mersin", "Mersin", [], 36.81, 34.64, "il", False),
    ("adana", "Adana", [], 37.00, 35.32, "il", False),
    ("hatay", "Hatay", [], 36.20, 36.16, "il", False),
    ("iskenderun", "İskenderun", [], 36.59, 36.17, "ilce", False),
    # --- göller ve barajlar (iç su ürünleri)
    ("van_golu", "Van Gölü", [], 38.65, 42.95, "gol", False),
    ("egirdir_golu", "Eğirdir Gölü", ["eğirdir"], 37.87, 30.88, "gol", False),
    ("beysehir_golu", "Beyşehir Gölü", ["beyşehir"], 37.75, 31.55, "gol", False),
    ("sapanca_golu", "Sapanca Gölü", ["sapanca"], 40.70, 30.26, "gol", False),
    ("iznik_golu", "İznik Gölü", ["iznik"], 40.43, 29.53, "gol", False),
    ("ataturk_baraji", "Atatürk Baraj Gölü", ["atatürk barajı"], 37.48, 38.32, "gol", False),
    ("keban_baraji", "Keban Baraj Gölü", ["keban barajı", "keban"], 38.80, 38.75, "gol", False),
]

TUR_ADI = {"deniz": "Deniz", "bogaz": "Boğaz", "korfez": "Körfez", "liman": "Liman / sanayi bölgesi",
           "il": "İl", "ilce": "İlçe", "gol": "Göl / baraj"}

YERLER = {k: dict(kod=k, ad=ad, lat=lat, lon=lon, tur=tur) for k, ad, _, lat, lon, tur, _ in _LISTE}

# büyük harfli kelimenin ardından gelince "il/ilçe/liman" bağlamı sayılan sözcükler
_BAGLAM = {"ili", "valiligi", "belediyesi", "limani", "kiyilari", "sahilleri", "aciklarinda", "korfezi", "ilcesi"}

_KATLA = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def _katla(s):
    """Küçük harfe çevirir ve Türkçe harfleri ASCII karşılığına indirger (İ/ı sorununu çözer)."""
    s = s.replace("İ", "i").replace("I", "ı").lower()
    return s.translate(_KATLA)


def _kelimeler(metin):
    """(ham_kelime, katlanmış_kelime, ardından_kesme_var_mı) üçlüleri."""
    sonuc = []
    for m in re.finditer(r"[A-Za-zÇĞİÖŞÜÂÎÛçğıöşüâîû0-9]+", metin):
        ham = m.group(0)
        sonra = metin[m.end():m.end() + 1]
        sonuc.append((ham, _katla(ham), sonra in ("'", "’", "`")))
    return sonuc


# eşleştirme dizini: [(token_listesi, kod, belirsiz)] — uzun adlar önce
def _dizin_olustur():
    d = []
    for kod, ad, ekler, _, _, _, belirsiz in _LISTE:
        for isim in [ad] + list(ekler):
            tokenlar = [t for _, t, _ in _kelimeler(isim)]
            d.append((tokenlar, kod, belirsiz and isim == ad))
    d.sort(key=lambda x: -len(x[0]))
    return d


_DIZIN = _dizin_olustur()


def _token_uyar(alias_tok, metin_tok):
    if alias_tok == metin_tok:
        return True
    # çekim eki: "izmirde", "mersinli"; kısa adlarda (ör. rize, van) yalnızca tam eşleşme
    return len(alias_tok) >= 5 and metin_tok.startswith(alias_tok) and len(metin_tok) - len(alias_tok) <= 6


def bul(metin, genel_deniz=True, azami=3):
    """Metindeki yerlerin kodlarını (görülme sırasıyla, tekrarsız) döner."""
    if not metin:
        return []
    kel = _kelimeler(metin)
    bulunan, i = [], 0
    while i < len(kel):
        eslesti = False
        for tokenlar, kod, belirsiz in _DIZIN:
            n = len(tokenlar)
            if i + n > len(kel):
                continue
            if not all(_token_uyar(tokenlar[j], kel[i + j][1]) for j in range(n)):
                continue
            if belirsiz:
                ham, _, kesme = kel[i + n - 1]
                sonraki = kel[i + n][1] if i + n < len(kel) else ""
                if not (kel[i][0][:1].isupper() and (kesme or sonraki in _BAGLAM)):
                    continue
            if kod not in bulunan:
                bulunan.append(kod)
            i += n
            eslesti = True
            break
        if not eslesti:
            i += 1
    if not genel_deniz:
        bulunan = [k for k in bulunan if YERLER[k]["tur"] != "deniz"] or bulunan
    return bulunan[:azami]


def yer_listesi():
    """Seçim kutuları için (kod, 'Ad (tür)') çiftleri, ada göre sıralı."""
    return sorted(((k, f"{v['ad']} ({TUR_ADI[v['tur']]})") for k, v in YERLER.items()), key=lambda x: _katla(x[1]))
