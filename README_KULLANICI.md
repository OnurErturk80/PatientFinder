# Hasta Geçmişi: bilgisayarda kullanım

## Kurulum (bir kez)
1. Bilgisayarda Python 3 yüklü olmalı (https://www.python.org; kurulumda **"Add python.exe to PATH"** kutusunu işaretleyin).
2. Program klasöründeki **`KURULUM.bat`** dosyasına çift tıklayın. Gerekli bileşenleri kurar (internet gerekir),
   masaüstüne **"Hasta Geçmişi"** kısayolunu ekler ve programı açar.
3. İlk açılışta Access dosyalarınızın klasörünü seçersiniz. Program bu klasörü hatırlar.
   (Daha önce `baslat.bat` ile bir klasör seçtiyseniz o klasör kendiliğinden kullanılır.)

## Günlük kullanım
- Masaüstündeki **Hasta Geçmişi** simgesine çift tıklayın. Siyah pencere açılmaz: program yeni Access dosyalarını tarar
  ve tarayıcıda açılır.
- Program açıkken saatin yanındaki **tepsi simgesinde** (yeşil-mavi kare, beyaz artı) durur. Simge görünmüyorsa
  saatin yanındaki **^** okuna tıklayın.
- Program zaten açıkken simgeye tekrar çift tıklarsanız ikinci bir kopya açılmaz, yalnızca tarayıcı açılır.

**Tepsi menüsü (simgeye sağ tıklayın):**
| Seçenek | Ne yapar |
|---|---|
| Aç | Programı tarayıcıda açar (simgeye çift tıklamak da aynı işi görür) |
| Yeni dosyaları tara | Ay sonunda kaydettiğiniz yeni Access dosyasını içeri alır |
| Telefon erişimi | Aynı Wi-Fi'deki telefondan PIN ile açmayı açar veya kapatır. İlk seferde PIN belirlersiniz |
| Telefonla bağlan (QR) | Telefonun kamerasıyla okutulacak kodu gösterir |
| PIN'i değiştir | Telefon PIN'ini değiştirir; telefonlar yeniden giriş yapar |
| Access klasörünü değiştir… | Başka bir klasör seçer |
| Windows açılışında başlat | Bilgisayar açılınca program tepside hazır bekler (tarayıcı açılmaz) |
| Çıkış | Programı kapatır |

Telefon erişimi açıkken bilgisayarın kendisinden PIN istenmez. PIN yalnızca başka cihazlardan istenir.

## Klasörde değişiklik olursa
Bir şey yapmanız gerekmez. Program her açılışta klasörü tarar; menüdeki **Yeni dosyaları tara** ile hemen de taratabilirsiniz.
- **Yeni dosya:** içeri alınır.
- **Değişen dosya** (ör. ay içinde kayıt eklendi): yeniden okunur, eski hali yerine geçer.
- **Silinen dosya:** kayıtları programdan da çıkarılır. Drive bağlı değilken klasöre ulaşılamazsa hiçbir kayıt silinmez.

## Sorun olursa
- **"Python bulunamadı"**: Python'u "Add python.exe to PATH" kutusu işaretli olarak yeniden kurun, sonra `KURULUM.bat`'ı tekrar çalıştırın.
- **Program açılmıyor ya da hata veriyor**: Hata kaydı `C:\ProgramData\HastaGecmisi\baslatici.log` dosyasındadır.
  Bu dosyada hasta verisi yoktur; destek isterken bu dosyayı gönderebilirsiniz.
- **"Program başka bir pencerede zaten çalışıyor"**: Eski siyah pencere açık kalmıştır. O pencereyi kapatıp simgeye tekrar tıklayın.
- **Kısayol silindiyse**: `KURULUM.bat`'ı tekrar çalıştırın veya klasördeki `HastaGecmisi.pyw` dosyasına çift tıklayın.

## Gizlilik (KVKK)
- Program tamamen bu bilgisayarda çalışır, internete veri göndermez. Access dosyalarına yazmaz, yalnızca okur.
- Aranabilir indeks `C:\ProgramData\HastaGecmisi\` klasöründe durur ve hasta bilgisi içerir. Bu klasörü paylaşmayın, buluta yedeklemeyin.
- Telefon erişimi yalnızca aynı ağdan ve PIN ile çalışır, ama bağlantı şifresizdir (HTTP). Misafir veya ortak Wi-Fi'de açmayın;
  işiniz bitince tepsi menüsünden kapatabilirsiniz.
- Telefonda Drive'dan doğrudan kullanım ayrı bir yoldur; kendi uyarıları için `TELEFON_KURULUM.md` dosyasına bakın.
