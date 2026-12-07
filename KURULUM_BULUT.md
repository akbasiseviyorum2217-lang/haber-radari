# Ücretsiz bulut kurulumu (GitHub + Neon + Streamlit Community Cloud)

Sonunda şu yapı çalışır; bilgisayarınız hiç açık olmak zorunda değil:

    GitHub Actions  ──(3 saatte bir tarar, puanlar, Telegram'a bildirir)──▶  Neon (Postgres, veriler burada)
                                                                                  ▲
    Telefonlar  ──▶  Streamlit Community Cloud (arayüz)  ───────────────────────┘

**Bilmeniz gerekenler (dürüst liste)**
- Hepsi ücretsiz katman; koşullar zamanla değişebilir.
- Streamlit Community Cloud'da uygulama 12 saat kimse girmezse uyur; ilk giren "uygulamayı uyandır" düğmesine basar
  (yaklaşık yarım dakika). Veriler Neon'da olduğu için uyku veri kaybettirmez.
- GitHub deposu **herkese açık** olacak. Kodunuzu herkes görür; anahtarlar ve veriler görünmez (aşağıdaki kurallara uyun).
- Streamlit Cloud sayfayı bir çerçeve içinde gösterdiği için, "ana ekrana uygulama olarak ekle" özelliği
  burada tam çalışmayabilir (kısayol olarak eklenir, tam ekran uygulama gibi açılmayabilir). Denemeden bilemiyoruz.

---

## 1. GitHub'a yükleyin
1. github.com'da hesap açın, **New repository** → adı `haber-radari`, **Public** → oluşturun.
2. **Çok önemli:** depoya `.env` ve `haberler.db` dosyaları yüklenmemeli (içlerinde anahtarlarınız ve kullanıcılarınız var).
   Pakette bulunan `.gitignore` dosyası bunları engeller, ama yalnızca `git` ile yüklerseniz.
   Web arayüzüyle sürükle-bırak yüklüyorsanız bu iki dosyayı seçmeyin.
3. Önerilen yol: **GitHub Desktop** uygulamasını kurun → proje klasörünü ekleyin → Commit → Publish repository
   (Public). `.gitignore` sayesinde `.env` ve `*.db` otomatik dışarıda kalır.

## 2. Neon'da veritabanı oluşturun
1. neon.com'da ücretsiz hesap açın (kart istemez). **Create project**: bölge olarak size yakın bir yeri seçin
   (ör. AWS Frankfurt, `eu-central-1`).
2. Panelde **Connect** → bağlantı adresini kopyalayın. `postgresql://kullanici:parola@...neon.tech/neondb?sslmode=require`
   biçimindedir. Bu adres bir parola içerir; kimseyle paylaşmayın, depoya yazmayın.

## 3. Mevcut verilerinizi taşıyın (isteğe bağlı; sıfırdan başlıyorsanız atlayın)
Bilgisayarınızda proje klasöründe, sanal ortam açıkken (`venv\Scripts\activate`), PowerShell'de:

    pip install -r requirements.txt
    $env:DATABASE_URL = "KOPYALADIĞINIZ_ADRES"
    python tasi_postgres.py haberler.db

Kullanıcılar, dersler, haberler, kaynaklar ve videolar aktarılır; parolalar aynen geçerli kalır. Oturumlar aktarılmaz,
herkes bir kez yeniden giriş yapar. Betiği tekrar çalıştırmak güvenlidir.

## 4. Otomatik taramayı kurun (GitHub Actions)
Depoda **Settings → Secrets and variables → Actions**:
- **Secrets** (New repository secret): `DATABASE_URL` (Neon adresi) ve kullandığınız anahtarlar:
  `GEMINI_API_KEY` (veya `GROQ_API_KEY`, `MISTRAL_API_KEY`, `OPENROUTER_API_KEY`), isterseniz `YOUTUBE_API_KEY`,
  `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`, `X_BEARER_TOKEN`.
- **Variables** (isteğe bağlı): `LLM_SAGLAYICI` (ör. `groq`), `LLM_YEDEK`.

Sonra **Actions** sekmesi → **Otomatik tarama** → **Run workflow** ile ilk taramayı elle başlatın ve yeşil tik
çıkana kadar bekleyin. Bundan sonra kendiliğinden her 3 saatte bir çalışır (saat UTC'dir; GitHub birkaç dakika
geciktirebilir). Sıklığı `.github/workflows/tara.yml` içindeki `cron` satırından değiştirebilirsiniz.

Kontrol: Taramadan sonra uygulamada başlıktaki "Son kayıt" saati güncellenir; Ayarlar sekmesindeki tarama geçmişinde
tur görünür. Zamanlanmış çalışmalar durursa Actions sekmesinde "Enable workflow" düğmesine basın
(herkese açık depolarda 60 gün etkinlik olmazsa GitHub kapatır; iş akışı bunu önlemek için gerektiğinde boş bir
işleme ekler).

## 5. Arayüzü yayınlayın (Streamlit Community Cloud)
1. share.streamlit.io → GitHub ile giriş → **Create app** → depoyu seçin, dal `main`, ana dosya `app.py`.
2. **Advanced settings**: Python sürümü `3.12`; **Secrets** kutusuna (TOML biçiminde, tırnaklı):

       DATABASE_URL = "KOPYALADIĞINIZ_ADRES"
       KAYIT_KODU = "kendi-belirlediginiz-kod"
       GEMINI_API_KEY = "..."

   (Ders tasarımını yapan yapay zekâ için anahtar burada da gerekir. Başka sağlayıcı kullanıyorsanız onun anahtarını ve
   `LLM_SAGLAYICI = "groq"` gibi satırı ekleyin.)
3. **Deploy**. Birkaç dakika sonra `https://....streamlit.app` adresiniz hazır olur.
4. İlk açılışta veri taşıdıysanız eski hesabınızla girin. Sıfırdan başladıysanız **ilk kayıt olan yönetici olur**,
   bu yüzden ilk hesabı siz açın. Öğretmenlere adresi ve kayıt kodunu verin.

## 6. Telefonda
Adresi açın. iPhone: Safari → Paylaş → Ana Ekrana Ekle. Android: Chrome → ⋮ → Ana ekrana ekle / Uygulamayı yükle.

---

## Sık karşılaşılan durumlar
- **Panelde "Tarama çalışıyor" hep görünüyor:** Ayarlar sekmesindeki "Takılı kalmış taramayı sıfırla" düğmesine basın.
- **Otomatik taramayı panelden açmayın:** Streamlit Cloud'da zamanlanmış tarama GitHub Actions ile yapılır. Panelde "Bu dersi
  tara" düğmesi elle tarama içindir ve yine çalışır (uygulama uyanıkken).
- **Neon ilk sorguda yavaş:** Ücretsiz planda veritabanı 5 dakika kullanılmazsa uyur, ilk istek birkaç yüz milisaniye daha
  geç gelir (Neon'a göre). Ücretsiz plan sınırı aşılırsa (aylık 100 işlem saati, 1 GB depolama) Neon veritabanını ay sonuna
  kadar durdurur; bu durumda panelden bakıp kullanım düşürülür ya da ücretli plana geçilir.
- **Yedek:** Veriler Neon'da. Ara sıra Neon panelinden dışa aktarım ya da `pg_dump` ile yedek almanız önerilir.

## Telegram bildirimi (yönetici ve öğretmenler)
1. Yönetici BotFather'dan bir bot oluşturur. `TELEGRAM_TOKEN` değerini GitHub Actions secret'ına ve Streamlit Secrets'a ekler.
   Yönetici kendi bildirimi için ayrıca `TELEGRAM_CHAT_ID` ekler ve Ayarlar'dan Telegram anahtarını açar.
2. Her öğretmen **Profilim** sekmesindeki "Telegram bildirimi" bölümünden: botu açıp Başlat'a basar, @userinfobot'tan
   sohbet numarasını alır, numarayı yazıp Kaydet der. Bildirimler yalnızca kendi derslerindeki önemli haberler için,
   kendi telefonuna gelir.
3. Bildirimleri GitHub'daki otomatik tarama gönderir; uygulamada oturum açık olmak zorunda değildir.

## E-posta bildirimi (Gmail)
1. Gönderici Gmail hesabında 2 adımlı doğrulamayı açın, "Uygulama şifreleri"nden 16 harflik bir şifre üretin.
2. `GMAIL_ADRES` (gönderici adres) ve `GMAIL_SIFRE` (16 harflik şifre) değerlerini hem GitHub Actions secret'larına hem Streamlit Secrets'a ekleyin.
3. Her kullanıcı Profilim → Bildirimler bölümünden e-posta adresini yazıp kutuyu işaretler. Her taramada tek bir özet e-posta gelir.
