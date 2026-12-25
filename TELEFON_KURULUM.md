# Telefondan doğrudan Drive'dan kullanım (kurulum)

Bu yol, bilgisayar kapalıyken de çalışır: telefon Access dosyalarını **kendisi Drive'dan indirir**, okur ve
telefonda saklar. Bilgisayar gerekmez. **Önce `README_KULLANICI.md` sonundaki gizlilik uyarısını okuyun.**

## 1. Güvenlik (başlamadan)
- Hasta kayıtları Google hesabınızdan geçip telefona iner ve telefonda (tarayıcı deposunda) **şifresiz** durur.
  Telefonda ekran kilidi (PIN/parmak izi) ve cihaz şifrelemesi açık olmalı. Kurumunuzun veri sorumlusuna danışın (KVKK).
- Kurum Google hesabı kullanın; Drive klasörünü yalnızca gereken kişilerle paylaşın.
- Telefon kaybolursa: Google hesabınızdan "Üçüncü taraf erişimi"ni kaldırın ve telefonu uzaktan silin.
- Telefondaki **"Verileri sil"** düğmesi tüm yerel veriyi siler (Drive'a dokunmaz).

## 2. Sayfayı yayınlayın (bir kez, sayfada hasta verisi yok)
1. GitHub'da depo → **Settings → Pages**.
2. Source: **Deploy from a branch**; Branch: telefon sayfasının güncel olduğu dal, klasör **`/docs`** → Save.
3. Birkaç dakika sonra adres görünür: `https://onurerturk80.github.io/PatientFinder/`
   (Kendi kullanıcı/depo adınıza göre.) Not: depo özelse Pages ücretli planda çalışır.

## 3. iPhone'da kolay yol: Dosyalar uygulamasından seçme (önerilen)
Google Cloud'da hiçbir ayar gerekmez. iPhone'daki **Dosyalar** uygulamasında Google Drive görünüyorsa bu yol çalışır.
1. Sayfa adresini Safari'de açın. Paylaş düğmesi → **Ana Ekrana Ekle**. Bundan sonra hep ana ekrandaki simgeden açın
   (iPhone, Safari ile ana ekran uygulamasının verilerini ayrı tutar; Safari'de bir hafta kullanılmayan veriyi silebilir).
2. **Dosyaları seç** → açılan pencerede **Göz At** → **Google Drive** → Access klasörü.
3. Sağ üstte **Seç** → alttan **Tümünü Seç** → **Aç**. Dosyalar yıl klasörlerine ayrılmışsa her klasör için tekrarlayın.
   İlk seferde tüm dosyalar (~180 MB) iner: **Wi-Fi'de yapın**. iPhone tek seferde yalnızca bir klasörün içinden
   seçtirir; sayfadaki "Yüklü aylar" satırı hangi yılların eksik kaldığını gösterir.
4. Telefon Drive'ı kendiliğinden izlemez. Her ay yeni dosya geldiğinde **Dosya ekle** ile yalnızca onu seçin.
   Değişen bir dosyayı yeniden seçerseniz eski hali yerine geçer; aynı dosya yeniden seçilirse tekrar okunmaz.
   Drive'dan silinen dosyayı **Yüklü dosyalar** ekranından **Kaldır** ile siz çıkarırsınız.

## 4. İleri düzey: Drive'a doğrudan bağlanma (isteğe bağlı)
Her ay dosya seçmek yerine tek dokunuşla eşitlemek için. Bir kez Google Cloud'da izin tanımlamak gerekir.
1. https://console.cloud.google.com → yeni proje ("HastaGecmisi").
2. **API'ler → Kitaplık → Google Drive API → Etkinleştir.**
3. **OAuth izin ekranı:** Kullanıcı türü *Harici* (kurum hesabıysa *Dahili*), uygulama adı yazın; **Kapsam:**
   `.../auth/drive.readonly`; **Test kullanıcıları:** kendi Google adresinizi ekleyin. (Yayınlamayın, "Test" modunda kalsın.)
4. **Kimlik bilgileri → Kimlik bilgisi oluştur → OAuth istemci kimliği → Web uygulaması.**
   **Yetkili JavaScript kaynağı** olarak yalnızca sayfa adresinin kökünü yazın: `https://onurerturk80.github.io`
5. Sayfada **Google Drive'a doğrudan bağlanın** bölümünü açın, **İstemci Kimliği**'ni ve **Drive klasör bağlantısını** yapıştırıp
   **Kaydet ve eşitle** deyin. Sonraki eşitlemelerde yalnızca yeni/değişen dosyalar iner.
   Not: Google girişi, iPhone'da ana ekrandan açılan sayfalarda bazı iOS sürümlerinde takılabilir; o durumda 3. bölümdeki yolu kullanın.

Eşitlendikten sonra arama internetsiz de çalışır (sayfa açılışı için internet gerekir).

## Sınırlar
- Google "test" modundaki uygulamalarda giriş her eşitlemede yeniden onay isteyebilir; bu beklenen davranıştır.
- Python sürümündeki tüm mantık JavaScript'e taşındı; ikisi aynı örnek dosyalarda aynı sonucu verir. Gerçek dosyalarınızda
  ilk deneme sizindir; okunamayan dosyalar ekranda "Okunamadı:" satırında listelenir.
- Bu yol bilgisayardaki programdan (masaüstündeki "Hasta Geçmişi" simgesi) bağımsızdır. İkisi birlikte de kullanılabilir.
