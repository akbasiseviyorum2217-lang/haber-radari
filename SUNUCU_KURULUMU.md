# Ders İçerik Takip Uygulaması'nı sunucuya kurma (telefondan 7/24 erişim)

Uygulama bilgisayarınızda değil, internetteki küçük bir sunucuda çalışır. Telefonlar adresi açar, ana ekrana ekler.
Bilgisayarınızın açık olması gerekmez.

## 1. Neye ihtiyacınız var
- **Bir sunucu (VPS):** Ubuntu 22.04/24.04, en az 1 GB RAM (2 GB rahat). Hetzner, DigitalOcean, Contabo gibi
  sağlayıcılarda ayda birkaç dolar/avro tutar (güncel fiyata bakın). Oracle Cloud'un "Always Free" planı da ücretsiz
  olabilir ama kayıt süreci zordur ve kart ister.
- **Bir alan adı:** HTTPS için gerekir (telefona kurma özelliği HTTPS olmadan çalışmaz). Ücretsiz seçenek:
  duckdns.org'da hesap açıp `ornek.duckdns.org` gibi bir ad alın ve sunucunun IP adresine yönlendirin.

## 2. Sunucuya Docker kurun (bir kez)
Sunucuya SSH ile bağlanıp:

    curl -fsSL https://get.docker.com | sh

## 3. Dosyaları yükleyin
Zip'i sunucuya kopyalayıp açın (ör. WinSCP ile ya da `scp sut-haber-takip-v15.zip kullanici@SUNUCU_IP:~`), sonra:

    sudo apt install -y unzip
    unzip sut-haber-takip-v15.zip && cd sut-haber-takip

## 4. `.env` dosyasını oluşturun
Bilgisayarınızdaki `.env` dosyasının aynısını kullanabilirsiniz (GEMINI_API_KEY vb.) ve şunları ekleyin:

    ALAN_ADI=ornek.duckdns.org
    KAYIT_KODU=kendinizin-belirledigi-bir-kod

`KAYIT_KODU` önemlidir: internete açık olduğu için kodu bilmeyen kimse hesap açamaz. Kodu yalnızca öğretmenlere verin.

## 5. Başlatın

    sudo docker compose up -d --build

Birkaç dakika sonra `https://ornek.duckdns.org` adresini açın. **İlk kayıt olan kişi yönetici olur**, bu yüzden ilk hesabı
siz açın. Verileriniz sunucuda `veri/` klasöründe tutulur.

Eski bilgisayarınızdaki verileri taşımak için `haberler.db` dosyasını sunucudaki `veri/` klasörüne kopyalayıp
`sudo docker compose restart` yapın.

## 6. Telefona kurun
- **iPhone:** Safari ile adresi açın → Paylaş düğmesi → **Ana Ekrana Ekle**. (Chrome değil, Safari kullanın.)
- **Android:** Chrome ile adresi açın → ⋮ menüsü → **Uygulamayı yükle** (veya Ana ekrana ekle).

Bir kez giriş yaptıktan sonra uygulama 30 gün boyunca parola sormaz.

## Günlük işler
- Güncelleme: yeni zip'i açıp dosyaları üzerine kopyalayın, `sudo docker compose up -d --build`.
- Yedek: `veri/haberler.db` dosyasını arada bir bilgisayarınıza indirin.
- Loglar: `sudo docker compose logs -f tarayici` (otomatik tarama), `... logs -f panel`.
- Otomatik tarama panelden bağımsız `tarayici` servisi tarafından yapılır; ayarlar panelin Ayarlar sekmesindedir.
- Güvenlik duvarında yalnızca 22, 80 ve 443 numaralı bağlantı noktalarını açık tutun.
