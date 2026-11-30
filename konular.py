"""Eski sürümün elle hazırlanmış üç dersi (Su Ürünleri, Deniz Turizmi, Deniz Kirliliği). Artık dersleri öğretmenler
tanımlar (bkz. dersler.py, tasarim.py); bu dosya yalnızca eski kurulumlardaki verileri yeni sisteme aktarmak için tutulur."""
from sources import google_news, VARSAYILAN_KAYNAKLAR

VARSAYILAN_KONU = "su_urunleri"

# Kategori anahtarlarının ekranda görünen adları (tüm dersler için ortak)
KATEGORI_ETIKET = {
    "mevzuat": "Mevzuat", "piyasa": "Piyasa", "bilimsel": "Bilimsel", "diger": "Diğer",
    "guvenlik": "Güvenlik", "olay": "Kirlilik olayı", "denetim": "Denetim",
}

# ---------------------------------------------------------------- yapay zekâ ölçütleri
_JSON_BICIMI = """Sadece şu JSON dizisi formatında cevap ver, listedeki HER öğe için bir eleman olsun:
[{{"id": <numara>, "puan": <1-10 sayı>, "ozet": "<en fazla 2 cümle Türkçe özet>", "kategori": "<{kategoriler}>"}}]"""

_SISTEM_SU = """Sen su ürünleri, balıkçılık ve su ürünleri yetiştiriciliği alanında çalışan bir şirketin haber filtresisin.
Sana numaralı bir haber veya video listesi verilecek. Her biri için şunları değerlendir:

PUAN (1-10):
- 9-10: Yeni kanun, yönetmelik, tebliğ, av yasağı/kota değişikliği, destekleme/ruhsat kararı gibi mevzuat haberi
- 7-8: Sektörü doğrudan etkileyen gelişme (ihracat/ithalat kuralları, uluslararası balıkçılık anlaşmaları, önemli piyasa/fiyat haberi, hastalık salgını)
- 4-6: Genel sektör haberi, ilgili ama aksiyon gerektirmeyen
- 1-3: Alakasız, reklam, magazin, tarif, yerel olay, tıklama tuzağı, düşük kaliteli içerik, bilgi içermeyen video

KATEGORİ: mevzuat, piyasa, bilimsel veya diger

""" + _JSON_BICIMI.format(kategoriler="mevzuat|piyasa|bilimsel|diger")

_SISTEM_TURIZM = """Sen deniz turizmi (yat ve tekne turizmi, marina ve limanlar, kruvaziyer, dalış, kıyı ve plaj turizmi, deniz turizmi tesisleri, mavi bayrak, denizde güvenlik) dersi için haber filtresisin.
Sana numaralı bir haber veya video listesi verilecek. Her biri için şunları değerlendir:

PUAN (1-10):
- 9-10: Yeni kanun, yönetmelik, tebliğ; tesis, işletme veya tekne belgesi ve ruhsat kuralları; kıyı kullanımı, seyir ve denizde güvenlik düzenlemeleri
- 7-8: Sektörü doğrudan etkileyen gelişme (marina ve liman yatırımı, kruvaziyer seferleri, sezon ve pazar verileri, önemli deniz kazası veya güvenlik olayı, uluslararası düzenleme)
- 4-6: Genel sektör haberi, ilgili ama aksiyon gerektirmeyen
- 1-3: Alakasız, reklam, tatil önerisi veya magazin, yerel olay, tıklama tuzağı, düşük kaliteli içerik

KATEGORİ: mevzuat, guvenlik (denizde güvenlik, kaza, kurtarma), piyasa (sezon, yatırım, ticaret) veya diger

""" + _JSON_BICIMI.format(kategoriler="mevzuat|guvenlik|piyasa|diger")

_SISTEM_KIRLILIK = """Sen deniz kirliliği denetçisi dersi için haber filtresisin. Alan: gemilerden kaynaklı kirlilik, MARPOL ve IMO düzenlemeleri, atık kabul ve sintine yönetimi, petrol ve kimyasal sızıntılar, kıyı ve deniz çevresinin korunması, idari para cezaları, liman başkanlığı ve çevre denetimleri, müsilaj ve kirlilik izleme.
Sana numaralı bir haber veya video listesi verilecek. Her biri için şunları değerlendir:

PUAN (1-10):
- 9-10: Yeni kanun, yönetmelik, tebliğ; MARPOL veya IMO düzenlemesi; denetim usulü veya idari ceza değişikliği; resmî denetim kararı
- 7-8: Önemli kirlilik olayı, denetim veya ceza operasyonu, ceza ve mahkeme örneği, önemli bilimsel rapor veya izleme verisi
- 4-6: Genel çevre veya denizcilik haberi, ilgili ama aksiyon gerektirmeyen
- 1-3: Alakasız, reklam, magazin, tıklama tuzağı, düşük kaliteli içerik

KATEGORİ: mevzuat, olay (kirlilik olayı veya kazası), denetim (denetim ve ceza uygulaması), bilimsel veya diger

""" + _JSON_BICIMI.format(kategoriler="mevzuat|olay|denetim|bilimsel|diger")

_VIDEO_BICIM = """Sadece şu JSON dizisi formatında cevap ver, listedeki HER video için bir eleman olsun:
[{"id": <numara>, "puan": <1-10 sayı>, "ozet": "<tek cümle Türkçe özet>", "kategori": "<operasyon|haber|egitim|diger>"}]"""

_VIDEO_SU = """Sen su ürünleri mevzuatı ve kaçak avcılık konusunda eğitim ve bilgilendirme materyali derleyen bir editörsün.
Sana numaralı bir video listesi (başlık, kanal, açıklama) verilecek. Her video için konuya uygunluğu ve bilgi değerini puanla.

PUAN (1-10):
- 9-10: Gerçek denetim veya operasyon görüntüsü, resmi kurum (Sahil Güvenlik, Tarım ve Orman Bakanlığı, zabıta) çalışması, kaçak avın tespiti ve cezası, mevzuat açıklaması
- 7-8: Bilgilendirici haber, belgesel, uzman veya yetkili röportajı
- 4-6: Genel balıkçılık içeriği, konuyla zayıf ilişkili
- 1-3: Alakasız, eğlence veya vlog, tıklama tuzağı, kaçak avlanma yöntemlerini öğreten veya öven içerik

KATEGORİ: operasyon (denetim/operasyon görüntüsü), haber, egitim (belgesel/bilgilendirme), diger

""" + _VIDEO_BICIM

_VIDEO_TURIZM = """Sen deniz turizmi (yat ve tekne turizmi, marina, kruvaziyer, dalış, kıyı turizmi, denizde güvenlik) dersi için eğitim materyali derleyen bir editörsün.
Sana numaralı bir video listesi (başlık, kanal, açıklama) verilecek. Her video için konuya uygunluğu ve bilgi değerini puanla.

PUAN (1-10):
- 9-10: Resmî kurum veya yetkili anlatımı, mevzuat ve güvenlik eğitimi, tesis ve işletme uygulaması, kaza veya kurtarma çalışmasının incelenmesi
- 7-8: Bilgilendirici belgesel, sektör röportajı, iyi uygulama örneği
- 4-6: Genel tanıtım veya zayıf ilişkili içerik
- 1-3: Alakasız, yalnızca tatil vlogu veya eğlence, reklam, tıklama tuzağı, tehlikeli veya kurallara aykırı davranışı özendiren içerik

KATEGORİ: operasyon (kurtarma/denetim/uygulama görüntüsü), haber, egitim (belgesel/bilgilendirme), diger

""" + _VIDEO_BICIM

_VIDEO_KIRLILIK = """Sen deniz kirliliği denetçisi eğitimi için materyal derleyen bir editörsün.
Sana numaralı bir video listesi (başlık, kanal, açıklama) verilecek. Her video için konuya uygunluğu ve eğitim değerini puanla.

PUAN (1-10):
- 9-10: Gerçek denetim, ceza veya kirlilik müdahalesi görüntüsü; resmî kurum anlatımı; MARPOL ve mevzuat eğitimi; kirliliğin tespiti, numune alma ve tutanak yöntemi
- 7-8: Bilgilendirici belgesel, haber veya uzman röportajı
- 4-6: Genel çevre veya denizcilik içeriği, zayıf ilişkili
- 1-3: Alakasız, tıklama tuzağı, eğlence, kirletmeyi öven veya gösteren içerik

KATEGORİ: operasyon (denetim/müdahale görüntüsü), haber, egitim (belgesel/bilgilendirme), diger

""" + _VIDEO_BICIM

# ---------------------------------------------------------------- dersler
KONULAR = {
    "su_urunleri": {
        "ad": "Su Ürünleri", "ikon": "🐟",
        "alan": "su ürünleri ve balıkçılık",
        "kategoriler": ["mevzuat", "piyasa", "bilimsel", "diger"],
        "sistem": _SISTEM_SU, "video_sistem": _VIDEO_SU,
        "hero": ("Mevzuat ve Piyasa", "Tek Panelde",
                 "Kanun, tebliğ, av yasağı ve sektör gelişmelerini farklı kaynaklardan toplar, yapay zekâ ile önem "
                 "sırasına koyar. Gereksiz içerikle vakit kaybetmezsiniz."),
        "hero_palet": ("#0B2535", ("#0E8EA0", "#12B5C7", "#1F7A8C"), "#12B5C7"),
        "giris": "Resmî ve haber kaynaklarını, YouTube kanallarını ve X hesaplarını tek yerde toplar; yapay zekâ "
                 "önemli olanı öne çıkarır.",
        "kartlar": [
            {"baslik": "Mevzuat", "kategoriler": ["mevzuat"],
             "aciklama": "Kanun, yönetmelik, tebliğ, destek ve av yasağı değişiklikleri.",
             "palet": ("#0B2535", ("#0E8EA0", "#12B5C7", "#1F7A8C"), "#12B5C7")},
            {"baslik": "Piyasa ve ticaret", "kategoriler": ["piyasa"],
             "aciklama": "İhracat, fiyat, pazar ve uluslararası ticaret gelişmeleri.",
             "palet": ("#10394D", ("#3C8DAD", "#12B5C7", "#D4821A"), "#D4821A")},
        ],
        "video_aciklama": "Denetim, operasyon ve bilgilendirme videoları.",
        "kaynaklar": VARSAYILAN_KAYNAKLAR,
        "video_konulari": [
            ("Kaçak balıkçılık", "kaçak balıkçılık", "tr"),
            ("Yasak bölgede avcılık", "yasak bölgede avcılık balıkçı", "tr"),
            ("Sahil Güvenlik denetimi", "sahil güvenlik kaçak avcılık denetim", "tr"),
            ("Av yasağı ihlali", "av yasağı ihlali balıkçı ceza", "tr"),
            ("Yasak av aracı", "yasak av aracı ele geçirildi balıkçı", "tr"),
            ("Kaçak su ürünleri", "kaçak su ürünleri operasyon", "tr"),
            ("Illegal fishing (EN)", "illegal fishing enforcement", "en"),
            ("IUU fishing (EN)", "IUU fishing coast guard patrol", "en"),
        ],
    },
    "deniz_turizmi": {
        "ad": "Deniz Turizmi", "ikon": "⛵",
        "alan": "deniz turizmi (yat ve tekne turizmi, marina, kruvaziyer, dalış, kıyı turizmi)",
        "kategoriler": ["mevzuat", "guvenlik", "piyasa", "diger"],
        "sistem": _SISTEM_TURIZM, "video_sistem": _VIDEO_TURIZM,
        "hero": ("Deniz Turizmi", "Gelişmeleri Tek Panelde",
                 "Yat ve tekne turizmi, marina, kruvaziyer, dalış ve kıyı turizmindeki mevzuat, güvenlik ve sektör "
                 "gelişmelerini toplar; yapay zekâ ile önem sırasına koyar."),
        "hero_palet": ("#0B2F45", ("#12B5C7", "#2C9FB8", "#1F7A8C"), "#F2A541"),
        "giris": "Deniz turizmi mevzuatını, güvenlik ve kaza haberlerini, marina ve kruvaziyer gelişmelerini tek "
                 "yerde toplar; yapay zekâ önemli olanı öne çıkarır.",
        "kartlar": [
            {"baslik": "Mevzuat", "kategoriler": ["mevzuat"],
             "aciklama": "Kanun, yönetmelik, tebliğ, belge, ruhsat ve kıyı kullanımı düzenlemeleri.",
             "palet": ("#0B2F45", ("#12B5C7", "#3FC1D0", "#1F7A8C"), "#12B5C7")},
            {"baslik": "Güvenlik", "kategoriler": ["guvenlik"],
             "aciklama": "Denizde güvenlik, kaza, arama ve kurtarma gelişmeleri.",
             "palet": ("#102B3D", ("#2E7EA0", "#12B5C7", "#E4572E"), "#E4572E")},
        ],
        "video_aciklama": "Güvenlik, mevzuat ve işletme uygulamalarını anlatan videolar.",
        "kaynaklar": [
            {"name": "Deniz turizmi mevzuatı (TR)", "kind": "haber",
             "url": google_news("deniz turizmi yönetmelik OR tebliğ OR kanun OR ruhsat")},
            {"name": "Yat, tekne ve marina (TR)", "kind": "haber",
             "url": google_news("yat turizmi OR tekne kiralama OR marina OR gezi teknesi")},
            {"name": "Kruvaziyer ve liman (TR)", "kind": "haber",
             "url": google_news("kruvaziyer turizmi OR kruvaziyer limanı Türkiye")},
            {"name": "Mavi bayrak ve kıyı (TR)", "kind": "haber",
             "url": google_news("mavi bayrak plaj OR marina OR kıyı kullanımı")},
            {"name": "Dalış turizmi (TR)", "kind": "haber",
             "url": google_news("dalış turizmi OR dalış merkezi OR su altı turizmi")},
            {"name": "Denizde güvenlik (TR)", "kind": "haber",
             "url": google_news("deniz turizmi kaza OR tekne kazası OR arama kurtarma turizm")},
            {"name": "Kültür ve Turizm Bakanlığı", "kind": "resmi",
             "url": google_news("site:ktb.gov.tr deniz turizmi OR yat OR marina")},
            {"name": "Resmi Gazete (deniz turizmi)", "kind": "resmi",
             "url": google_news("site:resmigazete.gov.tr deniz turizmi OR yat limanı OR marina")},
            {"name": "Yacht and marina (EN)", "kind": "haber",
             "url": google_news("yacht charter regulation OR marina Turkey OR Mediterranean", "en")},
            {"name": "Cruise tourism (EN)", "kind": "haber",
             "url": google_news("cruise tourism regulation OR cruise port Turkey", "en")},
        ],
        "video_konulari": [
            ("Deniz turizmi mevzuatı", "deniz turizmi yönetmelik", "tr"),
            ("Yat ve tekne turizmi", "yat turizmi tekne kiralama marina", "tr"),
            ("Mavi bayrak ve marina", "mavi bayrak plaj marina", "tr"),
            ("Kruvaziyer turizmi", "kruvaziyer turizmi liman", "tr"),
            ("Dalış turizmi", "dalış turizmi güvenlik", "tr"),
            ("Denizde güvenlik", "tekne turu denizde güvenlik kurtarma", "tr"),
            ("Yacht charter (EN)", "yacht charter safety regulations", "en"),
            ("Cruise tourism (EN)", "cruise tourism port", "en"),
        ],
    },
    "deniz_kirliligi": {
        "ad": "Deniz Kirliliği Denetçisi", "ikon": "🛢️",
        "alan": "deniz kirliliği denetimi (gemi kaynaklı kirlilik, MARPOL, atık yönetimi, kirlilik olayları)",
        "kategoriler": ["mevzuat", "olay", "denetim", "bilimsel", "diger"],
        "sistem": _SISTEM_KIRLILIK, "video_sistem": _VIDEO_KIRLILIK,
        "hero": ("Deniz Kirliliği", "Denetçi Paneli",
                 "Gemi kaynaklı kirlilik, MARPOL, atık yönetimi, kirlilik olayları ve denetim uygulamalarındaki "
                 "gelişmeleri toplar; önemli olanı öne çıkarır."),
        "hero_palet": ("#101C24", ("#2F5566", "#3E6B66", "#2C4C5C"), "#D4821A"),
        "giris": "Mevzuat ve MARPOL değişikliklerini, kirlilik olaylarını, denetim ve ceza uygulamalarını tek yerde "
                 "toplar; yapay zekâ önemli olanı öne çıkarır.",
        "kartlar": [
            {"baslik": "Mevzuat", "kategoriler": ["mevzuat"],
             "aciklama": "Kanun, yönetmelik, MARPOL ve IMO düzenlemeleri, ceza ve denetim usulleri.",
             "palet": ("#101C24", ("#2F5566", "#12B5C7", "#1F7A8C"), "#12B5C7")},
            {"baslik": "Olay ve denetim", "kategoriler": ["olay", "denetim"],
             "aciklama": "Kirlilik olayları, sızıntılar, denetim operasyonları ve verilen cezalar.",
             "palet": ("#1B1F1A", ("#4B5A2E", "#8A6D2B", "#D4821A"), "#D4821A")},
        ],
        "video_aciklama": "Denetim, müdahale ve mevzuat eğitimi videoları.",
        "kaynaklar": [
            {"name": "Deniz kirliliği denetimi (TR)", "kind": "haber",
             "url": google_news("deniz kirliliği denetim OR idari para cezası OR liman başkanlığı")},
            {"name": "Gemi atığı ve MARPOL (TR)", "kind": "haber",
             "url": google_news("MARPOL OR gemi atığı OR sintine OR atık kabul tesisi")},
            {"name": "Petrol ve kimyasal sızıntı (TR)", "kind": "haber",
             "url": google_news("deniz kirliliği petrol sızıntısı OR yakıt sızıntısı OR kirletme")},
            {"name": "Müsilaj ve deniz suyu kalitesi (TR)", "kind": "haber",
             "url": google_news("müsilaj OR deniz suyu kalitesi OR deniz kirliliği izleme")},
            {"name": "Çevre, Şehircilik ve İklim Bakanlığı", "kind": "resmi",
             "url": google_news("site:csb.gov.tr deniz kirliliği OR denizlerin korunması")},
            {"name": "Ulaştırma ve Altyapı Bakanlığı", "kind": "resmi",
             "url": google_news("site:uab.gov.tr denizcilik OR liman OR gemi kirliliği")},
            {"name": "Resmi Gazete (deniz kirliliği)", "kind": "resmi",
             "url": google_news("site:resmigazete.gov.tr deniz kirliliği OR gemi atıkları OR MARPOL")},
            {"name": "Marine pollution (EN)", "kind": "haber",
             "url": google_news("marine pollution MARPOL enforcement OR penalty", "en")},
            {"name": "Oil spill (EN)", "kind": "haber",
             "url": google_news("oil spill response OR ship pollution inspection", "en")},
            {"name": "IMO regulation (EN)", "kind": "resmi",
             "url": google_news("IMO MEPC regulation marine environment", "en")},
        ],
        "video_konulari": [
            ("Deniz kirliliği denetimi", "deniz kirliliği denetim ceza", "tr"),
            ("Gemiden kirletme (MARPOL)", "gemi atık deşarj MARPOL ceza", "tr"),
            ("Petrol sızıntısı müdahale", "petrol sızıntısı deniz müdahale", "tr"),
            ("Müsilaj", "müsilaj deniz", "tr"),
            ("Liman başkanlığı denetimi", "liman başkanlığı gemi denetimi kirlilik", "tr"),
            ("Sintine ve atık kabul", "sintine suyu atık kabul tesisi gemi", "tr"),
            ("Marine pollution (EN)", "marine pollution enforcement MARPOL", "en"),
            ("Oil spill response (EN)", "oil spill response coast guard", "en"),
        ],
    },
}


def al(konu):
    """Dersin yapılandırması (veritabanından). Eski sabit dersler yalnızca ilk geçişte kullanılır."""
    import dersler
    return dersler.al(konu)
