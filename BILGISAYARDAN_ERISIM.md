# Bilgisayarınızdan telefona açma (ücretsiz, Tailscale Funnel)

Ders İçerik Takip Uygulaması bilgisayarınızda çalışmaya devam eder; Tailscale ona herkese açık, HTTPS'li sabit bir adres verir
(`bilgisayar-adi.xxxx.ts.net`). Telefonda bu adres açılır ve ana ekrana uygulama olarak eklenir.

**Şart:** Bilgisayar açık, internete bağlı ve uykuda olmamalı (ekran kapanabilir). Kapalıyken erişim olmaz.

## 1. Tailscale kurun (bir kez)
1. tailscale.com/download adresinden Windows sürümünü indirip kurun, ücretsiz hesapla giriş yapın.
2. Görev çubuğunda Tailscale simgesi "Connected" göstermeli.

## 2. Bilgisayarın uykuya geçmesini kapatın
Komut satırını (cmd) **Yönetici olarak** açıp:

    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0

Dizüstüyse kapağı kapatınca ne olacağını da Denetim Masası → Güç Seçenekleri'nden "Hiçbir şey yapma" yapın.

## 3. Ders İçerik Takip Uygulaması'nı başlatın ve internete açın
1. `baslat.bat` ile paneli başlatın.
2. `internete_ac.bat` dosyasına **sağ tık → Yönetici olarak çalıştır**. İlk seferde tarayıcıda Tailscale, Funnel'ı
   onaylamanızı ister: onaylayın. Ekranda `https://....ts.net` adresi çıkar; bu sizin adresinizdir.
   Ayar kalıcıdır, Tailscale açıldıkça sürer. Kapatmak için `internetten_kapat.bat`.

## 4. Bilgisayar açılınca her şey kendiliğinden başlasın
Windows+R → `shell:startup` yazın, açılan klasöre `baslat_gizli.vbs` dosyasının kısayolunu koyun.
Tailscale zaten Windows ile birlikte açılır.

## 5. Telefona kurun
- **iPhone:** Safari ile adresi açın → Paylaş → **Ana Ekrana Ekle**.
- **Android:** Chrome ile adresi açın → ⋮ → **Uygulamayı yükle**.
İlk girişten sonra 30 gün parola sormaz.

## Güvenlik
Adres internete açıktır. `.env` dosyanıza mutlaka `KAYIT_KODU=bir-kod` ekleyin ve yalnızca öğretmenlere verin;
aksi halde adresi bulan herkes hesap açabilir. İlk hesabı kendiniz açın (yönetici olur). Hatalı parola denemesinde
geçici kilit vardır.

## Sorun giderme
- Telefon açmıyor: bilgisayarda `tailscale funnel status` komutuyla "Funnel on" yazdığını ve paneli
  `http://localhost:8501` adresinde açabildiğinizi kontrol edin.
- Funnel'ın bant genişliği sınırı vardır ve değiştirilemez; birkaç öğretmenlik kullanım için yeterlidir.
