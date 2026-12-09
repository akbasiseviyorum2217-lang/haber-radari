# Telefondan erişim (ngrok, ücretsiz)

Bilgisayarınız açık ve internete bağlı olmalı. Ücretsiz planın sınırları: ayda 1 GB veri, ayda 20 bin istek ve
ilk açılışta bir uyarı sayfası (aşağıya bakın). Güncel koşullar için ngrok.com/pricing sayfasına bakın.

## 1. Bir kez yapılacaklar
1. ngrok.com adresinden ücretsiz hesap açın.
2. Windows için ngrok'u kurun: komut satırında `winget install ngrok.ngrok` (olmazsa ngrok.com/download'dan indirin).
3. ngrok panelinde (dashboard.ngrok.com) **Your Authtoken** değerini kopyalayın ve komut satırında:

       ngrok config add-authtoken KOPYALADIGINIZ_DEGER

4. Dashboard'daki **Domains** sayfasında size verilen sabit adres (`....ngrok-free.app`) görünür. Not edin.
5. `.env` dosyasına `KAYIT_KODU=bir-kod` ekleyin (adres internete açık olacak; kodu yalnızca öğretmenlere verin).

## 2. Her kullanımda
1. `baslat.bat` ile paneli başlatın.
2. `ngrok_ac.bat` dosyasına çift tıklayın. Pencere açık kalmalı.
3. Telefondan sabit adresi açın. İlk girişte ngrok bir uyarı sayfası gösterir: **Visit Site** düğmesine basın
   (7 günde bir tekrar çıkar). Sonra Ders İçerik Takip Uygulaması açılır.

## 3. Telefona uygulama olarak ekleyin
- **iPhone:** Safari ile adresi açın → Paylaş → **Ana Ekrana Ekle**.
- **Android:** Chrome ile adresi açın → ⋮ → **Uygulamayı yükle** (veya Ana ekrana ekle).

İlk girişten sonra 30 gün parola sormaz.

## Otomatik başlatma
Windows+R → `shell:startup`; açılan klasöre `baslat_gizli.vbs` ve `ngrok_ac.bat` dosyalarının kısayollarını koyun.
Ayrıca bilgisayarın uykuya geçmemesi için `powercfg /change standby-timeout-ac 0` komutunu (ayrı satırda, yönetici
komut satırında) çalıştırın.
