# Kullanım kılavuzu

Open Process Design tarayıcınızda çalışır: https://open-processdesign.github.io/simulator/
Sonuçlar eğitim ve ön tasarım içindir; kullanmadan önce doğrulayın.

## 1. Bileşenler
Ad, formül veya CAS numarasıyla arayın ve prosesinizin bileşenlerini ekleyin. Tabloda mol kütlesi ve normal kaynama noktası görünür.

**Veritabanında yok mu?** *Kendi bileşeninizi ekleyin* bölümü bildiğiniz sabitleri alır veya molekülü Joback gruplarından kurar; motorun kullanacağı her değeri kaynağıyla gösterir.

## 2. Termodinamik
Bir özellik yöntemi seçin:
- **İdeal (Raoult)**: düşük basınç, benzer moleküller.
- **Peng–Robinson / SRK**: hidrokarbonlar ve gazlar, yüksek basınçta da.
- **NRTL**: düşük basınçta polar, ideal olmayan sıvılar (alkol–su).
- **Wilson**: tamamen karışan polar sıvılar (alkol–su, aseton–kloroform); iki sıvı fazı tanımlayamaz.
- **UNIQUAC**: NRTL gibi; molekül boyutu ve yüzeyi (r, q) UNIFAC gruplarından, çift başına iki parametre.
- **CPA**: hidrojen bağlı SRK; su, alkoller, glikoller ve asitlerin hidrokarbon ve gazlarla karışımları, yüksek basınçta da; su ile hidrokarbonların karşılıklı çözünürlüğü dahil.
- **PC-SAFT**: bağ ve dipol taşıyan zincir moleküller; 914 bileşenin parametresi var. Sıvı yoğunlukları iyidir. Suda çözünen hidrokarbonları olduğundan az, buhardaki asetik asidi dimersiz verir; bunlar için CPA kullanın. İkisi de kübik denklemlerden yavaştır.

**Önerilen yöntem.** Listenin üstünde uygulama, bileşenlerinize ve basınçlarınıza göre bir yöntem önerir; nedeni ve uyarıları (ör. elektrolitler, su ile hidrokarbonlar, eksik ikili parametreler) gösterilir. Pratik kurallar: hidrokarbonlar ve hafif gazlar → Peng–Robinson; düşük basınçta alkol–su gibi polar sıvılar → NRTL; hafif gazlarla (H₂, CO, CO₂) birlikte polar bileşenler → Peng–Robinson. Seçiminizi asla kendisi değiştirmez; uygulamak için *… kullan* düğmesine basın.

Tablo ikili parametreleri ve kaynağını gösterir (veritabanı, sizin değeriniz veya yok → nötr değer). Kendi değerinizi yazabilirsiniz; "veritabanı değerini kullan" geri alır.

**Çözünmüş gazlar.** NRTL veya Wilson ile, sıvıda yalnızca çözünen gazları işaretleyin; bunlar Henry yasasına uyar. Sudaki sabitler veritabanından gelir.

## 3. Akış şeması
- Paletten üniteleri sürükleyin (veya tıklayın). Akım için bir **çıkışı (sağ)** bir **girişe (sol)** bağlayın.
- Üniteye tıklayınca ayarları sağda **Özellikler** altında görünür; boş bir yere tıklayınca ünite paleti geri gelir. Üniteye veya akıma **çift tıklayınca** ayarları bir pencerede açılır; pencere o ekipmanın özel ayarlarıyla başlar. Üniteye, akıma veya boş şemaya **sağ tıklayınca** menü açılır: ayarlar, sonuçlar, ekipman türü, ünite ekle, kopyala, çoğalt, sil.
- Üstteki **Nasıl tanımlanır** kutusu üniteyi hangi girdilerin tanımladığını söyler; açınca tipik değerler, sık yapılan hatalar ve ders kitabı kaynakları görünür. Beslemeye tıklayıp sıcaklık (veya buhar kesri), basınç, debi ve bileşim girin.
- Paletteki kutunun küçük oku ünitenin ekipman türlerini listeler (örneğin santrifüj, dişli veya pistonlu pompa). Yan paneldeki **Ekipman çizimi**, yerleştirilmiş bir ünitenin türünü ve rengini değiştirir. **Görünüm** sekmesindeki **Semboller** tüm ekipmanın çizim stilini ve renklerini ayarlar. Bu seçimler yalnızca çizimi değiştirir, hesabı değiştirmez.
- Durum noktası: gri = henüz kontrol edilmedi, içi boş yeşil = girdiler tamam, turuncu = eksik var, kırmızı = hata, dolu yeşil = çözüldü.
- Delete veya Backspace seçili ünite ya da akımı siler.

**Birden çok proses.** Dosyalar, örnekler ve paylaşım bağlantıları çizimin üstünde kendi sekmesinde açılır. Uygulama açık kaldıkça her sekme kendi geri alma geçmişini ve sonuçlarını korur; kopyalanan üniteler başka sekmeye yapıştırılabilir. Kitap simgesi örnek kütüphanesini açar. Açık prosesler bu tarayıcıda saklanır ve sayfa yenilenince sonuçları olmadan geri gelir; kalıcı kopya için dosya olarak kaydedin.

**Tasarım hedefleri.** Boş tuval hazır tasarım hedefleri sunar (ikili damıtma, HDA, kümen, DME). *Aç* doğrulanmış bir örnek yükler; hiçbir şey seçili değilken yan panel hedefi, temel spesifikasyonlarını (güncel değerleriyle) ve çalıştırdıktan sonra nelerin kontrol edileceğini gösterir.

## 4. Çalıştır
Komut çubuğundaki **Sonraki giriş** sizi sıradaki eksik girişe götürür; şemanın altındaki **Mesajlar** sekmesi hepsini listeler. **Çalıştır**'a basın: akış şeması açık kalır, sonuçlar altındaki panelde görünür. Akımların yanında hangi değerlerin yazacağını **Görünüm** sekmesinin *Şemada göster* bölümünden seçin.

## 5. Sonuçlar
- Soldaki listede bölümler var: özet, akım tablosu, ünite sonuçları, profiller, denklik kontrolü, hesap adımları, çalışmalar, ısı entegrasyonu, proje ekonomisi ve ödev. Bu çalıştırmada içeriği olmayan bölüm listede görünmez.
- **Özet**, çözümün yakınsayıp yakınsamadığını, toplam beslemeyi, verilen ve çekilen ısıyı, işi, denklik hatalarını, tüm besleme ve ürünleri ve mesajları gösterir. Bir akıma veya mesaja tıklayınca tuvalde ilgili yere gider.
- Akım tablosunda bileşimin altında kütle debisi, hacimsel debi, yoğunluk, entalpi, entropi, ısı kapasitesi, viskozite ve kütle kesirleri yer alır. Entalpi ve entropi, seçilen yöntemin kendi referans durumuna göredir; mutlak değerleri değil farkları karşılaştırın. Tire, özelliğin hesaplanamadığını gösterir; örneğin iki fazlı bir akımın viskozitesi.
- **Denklik kontrolü**, tüm akım şeması ve her ünite için kütle, bileşen ve enerji denkliklerini gösterir. Hatalar sıfıra yakın olmalıdır; bir denklik kapanmazsa uyarı çıkar.
- Kolonlar ve piston akışlı reaktörler profilleri de gösterir (grafik ve tablo).
- **Hesap adımları**, motorun bir üniteyi nasıl çözdüğünü adım adım gösterir: denklem, kullanılan sayılar ve sonuç, ders kitabı kaynaklarıyla. Flaşta K değerlerini ve Rachford–Rice iterasyonlarını görürsünüz. Flaş, ısıtıcı/soğutucu, karıştırıcı ve ayırıcı için var (referans motor).
- Komut çubuğundaki **CSV** sonuçları Excel için kaydeder (Türkçede `;` ve ondalık virgül).
- **PDF** yazdırma penceresini bir raporla açar (proses, özellik yöntemi, motor ve sürümü, akış şeması çizimi, akım tablosu, ünite sonuçları, mesajlar); *PDF olarak kaydet*i seçin. **Word** aynı raporu lab veya tasarım raporunda düzenlemek için `.docx` olarak indirir. İkisi de geçerli dili ve birim setini kullanır.

### Ödevler (hoca modu)

**Deneyin:** [flaş tamburu ödevini](assignments/flash-drum.opd.json) indirip **Dosya → Aç…** ile yükleyin ve istenen tambur sıcaklığını girin. Sonuçlar, buhar debisini ve benzen mol kesrini kontrol eder.
- **Hocalar:** prosesi çözün, sonra Sonuçlar'daki **Ödev** bölümünü açın. Öğrencilerin bulması gereken girdileri işaretleyin (öğrenci dosyasında boş kalır; diğer tüm girdiler kilitlenir), kontrol edilecek sonuçları işaretleyin, toleransı girin (varsayılan %2) ve ödev dosyasını kaydedin ya da linkini kopyalayın. Kendi dosyanızı saklayın: ödev dosyasında beklenen değerler yoktur.
- **Öğrenciler:** ödev, başlığı ve açıklamasıyla üst çubuğun altında görünür. Yalnızca açık girdiler değiştirilebilir. Çalıştır'dan sonra Sonuçlar her kontrol edilen sonucu *tolerans içinde* veya *tolerans dışında* olarak listeler, beklenen değeri asla göstermez.
- Cevaplar dosyayı okuyan birinden gizlenir (yalnızca tuzlanmış bir karma saklanır), ama bu güvenli bir sınav aracı değildir.

## 6. Analiz
Akış şemasının yanında yapılan hesaplar. Soldan bir araç seçin, formu doldurun ve **Hesapla**'ya basın. Her sonucun sayıları **Tablo ve CSV** altındadır.
- **Karışım:** ikili faz diyagramları, özellik yöntemlerinin karşılaştırılması (diyagramlar, azeotroplar ya da akımları ve ısı yükleriyle akış şemasının tamamı), faz zarfı, kalıntı eğrileri, ekstraksiyon kademeleriyle sıvı–sıvı üçgeni, ölçülmüş VLE verisine ikili parametre uydurma ve ASTM D86 veya TBP eğrisinden petrol kesimleri (besleme bileşimiyle birlikte akış şemasına eklenebilir).
- **Ekipman:** McCabe–Thiele, raf ve dolgu hidroliği (ikisi de çözülmüş kolon ister; dolgu yüksekliği girdiğiniz HETP'den veya kütle transferinden gelir), evaporatörler, emniyet vanaları (akış veya yangın), depolama tankları ve boru hatları. Boru hattı aracı çözülmüş bir akımı, bir çelik boyut ve schedule (ASME B36.10M/B36.19M) ya da iç çapı, pürüzlülük için boru malzemesi ve durumunu, yükseklik farkını ve bağlantı elemanlarını (2-K veya 3-K tabloları) alır. Basınç düşüşünün sürtünme, eleman ve statik kısımlarını, çıkış durumunu, iki fazlı akışın rejimini ve erozyon hızını verir. Akış şemasındaki *Boru* ünitesi artık gaz ve iki fazlı akışı ve isteğe bağlı yükseklik farkını da alır; elemanlar dosyada `options.fittings` olarak eklenebilir. Pompa ve sistem eğrisi aracı pompa eğrinizi (debi, basma yüksekliği ve varsa verim ve gereken NPSH), statik yüksekliği, tank basınçlarını ve basma borusunu alır; çalışma noktasını mil gücü ve NPSH payıyla bulur. Devir oranı eğriyi benzerlik yasalarıyla ölçekler. Boru ağı aracı, düğüm (yükseklik, sabit basınç veya ayrılan debi) ve boru satırlarından bir sıvı boru ağının debilerini ve basınçlarını çözer; ekonomik boru çapı aracı, kendi fiyatlarınızla bir schedule'ın tüm boyutlarında pompalama enerjisi ve boru yatırımının yıllık maliyetini karşılaştırır.
- **Ekipman:** McCabe–Thiele, raf ve dolgu hidroliği (ikisi de çözülmüş kolon ister; dolgu yüksekliği girdiğiniz HETP'den veya kütle transferinden gelir; raflarda yerleşim de gösterilir: alanlar, savak ve iniş borusu genişliği, delik sayısı ve aralığı, iniş borusunda kalma süresi), evaporatörler, emniyet vanaları (akış veya yangın), depolama tankları ve boru hatları. Boru hattı aracı çözülmüş bir akımı, bir çelik boyut ve schedule (ASME B36.10M/B36.19M) ya da iç çapı, pürüzlülük için boru malzemesi ve durumunu, yükseklik farkını ve bağlantı elemanlarını (2-K veya 3-K tabloları) alır. Basınç düşüşünün sürtünme, eleman ve statik kısımlarını, çıkış durumunu, iki fazlı akışın rejimini ve erozyon hızını verir. Akış şemasındaki *Boru* ünitesi artık gaz ve iki fazlı akışı ve isteğe bağlı yükseklik farkını da alır; elemanlar dosyada `options.fittings` olarak eklenebilir. Pompa ve sistem eğrisi aracı pompa eğrinizi (debi, basma yüksekliği ve varsa verim ve gereken NPSH), statik yüksekliği, tank basınçlarını ve basma borusunu alır; çalışma noktasını mil gücü ve NPSH payıyla bulur. Devir oranı eğriyi benzerlik yasalarıyla ölçekler.
- **Hız esaslı kolon:** tek beslemeli, çözülmüş bir ayrıntılı kolonun ideal kademeleri yerine rastgele dolgu koyar ve ürünleri kütle transferinden hesaplar. Dolgu yüksekliklerini girin veya ideal kademelere karşılık gelenleri kullanmak için boş bırakın. Gerçek dolgular çoğu zaman hesaplananın yaklaşık iki katı yükseklik ister.
- **Plakalı ısı değiştirici:** faz değişimi olmayan, çözülmüş iki akımlı bir ısı değiştirici alır ve ısı yükünü iki taraftaki basınç düşüşünü sınırınızın altında tutarak aktaran chevron plaka sayısını bulur ya da verdiğiniz plaka sayısını değerlendirir. Plaka boyutu, pres derinliği, chevron açısı, portlar ve kirlenme değiştirilebilir; sonuç alanı, U'yu, fazla tasarımı ve her tarafın hızını, Reynolds sayısını, film katsayısını ve basınç düşüşünü gösterir.
- **Soğutma kulesi:** akış şeması gerektirmez. Dolaşan su, sıcak ve soğuk su sıcaklıkları ve havanın yaş ve kuru termometre sıcaklıklarından hava debisini (en az havanın katı olarak veya verdiğiniz L/G'den), dolgunun Merkel sayısını, buharlaşmayı, sürüklenmeyi, konsantrasyon çevriminize göre blöfü ve takviye suyunu verir; hava entalpisini doyma eğrisiyle birlikte çizer.
- **Basınçlı kap:** akış şeması gerektirmez. İç çap, boy, tasarım basıncı ve malzemenizin izin verilen gerilmesinden ASME VIII Bölüm 1'e göre gövde ve kapak sac kalınlığını (korozyon payı ve kaynak verimiyle), izin verilen çalışma basıncını, hidrostatik test basıncını, boş kütleyi ve hacmi verir. Yetkin bir mühendisin gözden geçirmesi gereken bir ön boyutlandırmadır.
- **Kesikli işlem:** kesikli reaktör ve basit kesikli damıtma.
- **Çalışmalar:** duyarlılık, tasarım hedefleri, formüller ve optimizasyon. Akış şemasına kaydedilir ve her çalıştırmada hesaplanır. Önce akış şemasını bir kez çalıştırın; sonuçları ondan sonra seçilebilir. **Süreç karşılaştırma**, açık süreci başka bir sekme ya da dosyayla yan yana koyar: farklı girdiler ve iki çözüm. **Sürüm geçmişi**, yakınsayan her çalıştırmada ve siz istediğinizde sürecin bir sürümünü saklar; şimdiki durumla karşılaştırabilir, sekmede açabilir ya da ona dönebilirsiniz. Sürümler tarayıcınızda kalır.
- **Belirsizlik:** girdileri belirsizlik aralıklarından seçer, akış şemasını her örnek için çözer, sonuçların yayılımını ve hangi girdinin etkili olduğunu gösterir. Akış şemanız değişmez.
- **Havalı soğutucu ve fırın:** çözülmüş akış şemasından bir ısıtıcı/soğutucu seçin. Havalı soğutucu kanatlı boru alanını, hava debisini ve fan gücünü; fırın yakıtı, havayı, verimi, alev sıcaklığını ve CO₂ salımını verir.
- **Membran ve adsorpsiyon kolonu:** bir gaz akımı seçin. Membran her bileşen için geçirgenlik ister; alanı, süzüntüyü ve kalıntıyı verir. Adsorpsiyon kolonu Langmuir izotermi ve kütle aktarım katsayısı ister; kaçış eğrisini ve süresini verir.
- **Katılar:** kristalizör (verim ve kristal boyutu), filtre (alan veya süre), kesikli kurutucu (kuruma süresi) ve siklon (boyut, verim, basınç düşüşü). Yalnızca siklon çözülmüş bir gaz akımı ister; ötekiler girdiğiniz sayılarla çalışır.
- **Elektrolit çözeltisi:** suda tuzlar, asitler ve bazlar. pH, aktiflik katsayıları, kaynama ve donma noktası ile yoğunluğu, sıcaklığa göre çözünürlüğü ve soğutma ya da buharlaştırmada çöken katıları verir. Akım şemasını kullanmaz.
- **PID kontrol döngüsü:** prosesi kazancı, zaman sabitleri ve ölü zamanıyla tanımlayın, bir ayar kuralı seçin veya kendi değerlerinizi girin; kararlılık paylarını ve ayar noktası ya da yük basamağına yanıtı görün.
- **Dinamik akış şeması:** akımlara kap koyun, seçtiğiniz anda bir girdiyi değiştirin ve sonuçların nasıl değiştiğini görün; PI kontrolörler bir sonucu sabit tutabilir. Ünitelerin kendisi anında tepki verir. Bir değişiklik basamak yerine belirli bir sürede rampa ile yapılabilir; böylece devreye alma ve durdurma bir rampa listesidir. *Sensör, eyleyici, ileri besleme, kaskad, bölünmüş aralık* altında bir kontrolcüye sensör gecikmesi ve ölü zaman, eyleyici gecikmesi ve hız sınırı, ölçülen bir sonuçtan ileri besleme, ayar noktasını değiştiren bir dış döngü (kaskad) veya bölünmüş aralık kontrolü için ikinci bir girdi eklenebilir. Sonuç her çıktının en büyük değişimini, mutlak hatanın integralini, aşmasını ve yerleşme süresini listeler; **CSV olarak dışa aktar** tüm eğrileri kaydeder.
- **Yardımcı akışkan ve maliyet:** her ısı yükü için buhar, soğutma ve elektrik, yıllık maliyet ve CO₂ ile ekipman maliyeti. Bir düğme toplamları Sonuçlar'daki proje ekonomisine aktarır. **Yıllık nakit akışı** inşaat, devreye alma, işletme ve kapanışı izler ve net bugünkü değeri verir. **Karbon ayak izi**, beslemeler için girdiğiniz değerleri, yardımcı akışkanları ve yakılan veya salınan çıkışları toplar; ürünün kilogramı başına verir.
- **Emniyet:** HAZOP çalışması her ünite ve akım için olağan sapmaları açar; nedenleri, sonuçları, önlemleri, yapılacakları ve incelemeyi siz yazarsınız. Altındaki risk matrisi bir örnekle başlar; adlarını, boyutunu ve sınıflarını kuruluşunuzunkilerle değiştirin. Sınırlar ve alarmlar, girdiğiniz tasarım sınırlarını ve alarm ayarlarını son çalıştırmayla karşılaştırır. Emniyet raporu neyin açık kaldığını gösterir ve kaydı yazdırır; emniyet vanası ve tank araçlarındaki bir düğme o boyutlandırmayı da ekler. Kayıt akış şeması dosyasında saklanır ve sonuçları değiştirmez. Girilenleri denetler, tehlikeleri değerlendirmez.

- **Yardımcı akışkan ve maliyet:** her ısı yükü için buhar, soğutma ve elektrik, yıllık maliyet ve CO₂ ile ekipman maliyeti. Bir düğme toplamları Sonuçlar'daki proje ekonomisine aktarır. **Yıllık nakit akışı** inşaat, devreye alma, işletme ve kapanışı izler ve net bugünkü değeri verir. **Vergi, amortisman ve kredi** açılırsa projenin ve özkaynağın vergi sonrası nakit akışları gelir: vergi oranı, zararların nasıl kullanıldığı, doğrusal, azalan bakiyeler, yıl rakamları toplamı veya MACRS amortismanı ve inşaat sırasında çekilen kredi. **En düşük satış fiyatı** açılırsa ürünün hedef getiri oranını sağlayan fiyatı vergi öncesi, vergi sonrası veya özkaynak için hesaplanır. **Karbon ayak izi**, beslemeler için girdiğiniz değerleri, yardımcı akışkanları ve yakılan veya salınan çıkışları toplar; ürünün kilogramı başına verir.
- **Yardımcı akışkan ve maliyet:** her ısı yükü için buhar, soğutma ve elektrik, yıllık maliyet ve CO₂ ile ekipman maliyeti. Bir düğme toplamları Sonuçlar'daki proje ekonomisine aktarır. **Yıllık nakit akışı** inşaat, devreye alma, işletme ve kapanışı izler ve net bugünkü değeri verir. **Karbon ayak izi**, beslemeler için girdiğiniz değerleri, yardımcı akışkanları ve yakılan veya salınan çıkışları toplar; ürünün kilogramı başına verir. **Ekserji analizi** her akımın fiziksel ve kimyasal ekserjisini ve 25 °C'deki nemli havaya göre her ünitenin ekserji dengesini verir: giren, ürünler, kayıplar, her ünitenin yok ettiği ve ekserji verimi. Atılan çıkışları kayıp olarak işaretleyin; ısı, bir sıcaklık girmezseniz yardımcı akışkanının sıcaklığında sınırı geçer.
- **Yeşil metrikler:** her çıkışı ürün, atık veya geri kazanılan olarak işaretleyin; E-faktörü (sulu ve susuz), proses kütle yoğunluğu ve her reaksiyonun atom ekonomisi hesaplanır. Bir ürün bileşeni seçerseniz yalnızca o ürün sayılır, ürün akımının geri kalanı atık olur.
- **Güvenilirlik:** Çözüm kontrolü, her ünitede hangi girdinin eksik ya da fazla olduğunu ve bir geri döngünün çözüme nasıl yaklaştığını gösterir; çözülmezse ipucu verir. Döngüyü Wegstein (varsayılan), doğrudan yerine koyma, Broyden ya da Newton ile deneyebilir. Veri kalitesi hangi sayıların ölçülmüş, girilmiş, tahmin ya da eksik olduğunu ve hangilerinin verisinin sıcaklık aralığı dışında kullanıldığını listeler. Doğrulama Merkezi yayımlanmış örnekleri (ölçümler, CHEMCAD, ders kitapları, buhar tabloları) tarayıcınızda çözer ve her değerin hatasını gösterir. Bilinen farklar açıklanır.
- **Öğrenme:** kısa dersler: tahmin et, kontrol et, karşılaştır.

## Birimler ve dil
Sağ üstte birim seti (SI, Metrik, İngiliz) ve dil (English, Türkçe) seçilir. Dosyalar her zaman SI birimiyle saklanır.

## Tanıtım turu
İlk ziyaretinizde kısa bir tur, bir flaş tamburu örneğinde akış şeması, bileşenler, özellik yöntemi, Çalıştır ve sonuçları gösterir. **Dosya → Tanıtım turunu başlat** turu yeniden açar.

## Dosyalar
**Dosya → Dosya olarak kaydet** prosesinizi `.opd.json` olarak saklar; **Dosya → Aç…** geri yükler. **Dosya → Örnekler** hazır prosesler içerir. Son prosesiniz bu tarayıcıda da tutulur.

**Dosya → Linkle paylaş…** prosesin tamamını bir linke koyar; hesap gerekmez, hiçbir şey yüklenmez. *Salt okunur* (alan kişi inceleyip çalıştırabilir) veya *Düzenlenebilir kopya* seçin. Sonuçlar linkte yoktur; alan kişi Çalıştır'a basar. Salt okunur link açılınca kendi taslağınız korunur; **Düzenlenebilir kopya yap** paylaşılan prosesi taslağınız yapar. Çok büyük proseslerin linki uzun olur: bunun yerine dosyayı gönderin.

## Mevcut üniteler
Besleme, ürün, karıştırıcı, ayırıcı, flaş, ısıtıcı/soğutucu, ısı değiştirici, vana, pompa, kompresör, bileşen ayırıcı, dönüşüm reaktörü, verim reaktörü, CSTR, PFR, denge reaktörü, kısa yol kolonu (FUG), distilasyon kolonu (rigorous). Geri döngüler otomatik çözülür.

**Kütle bazlı besleme.** *Bileşim* altında *Kütle*yi seçerek kütle kesri ve kütle debisi girin. Dosyada mol değerleri saklanır.

**Bileşen ayırıcı ve verim reaktörü.** Ayırıcıya her bileşenin üstten çıkan kesri, verim reaktörüne besleme kg'ı başına oluşan bileşen kg'ı girilir. İkisi de denklikleri kapatır ama ayırmanın veya tepkimenin mümkün olup olmadığını denetlemez.

**Diğer hız denklemleri.** CSTR veya PFR'de tepkimenin altındaki tersinir, katalizör ve adsorpsiyon terimlerini açarak kısmi basınç, kg katalizör başına hız, ters tepkime, denge ve Langmuir–Hinshelwood adsorpsiyonu girin.

**Denge reaktörü.** Tepkime fazını seçin (gaz veya sıvı). K oluşum verilerinden ya da kendi korelasyonunuzdan (ln K = a + b/T + c·ln T, ör. bir makaleden) gelir. Sıvı fazda aktiflikler saf sıvıya göre x·γ'dır; polar karışımlar için NRTL veya UNIQUAC kullanın. Örnek: *MTBE synthesis*.

**Gövde-boru geometrisi.** Isı değiştiricinin yan panelinde *Gövde-boru geometrisi*ni açın; boru sayısı, geçiş, pitch, gövde çapı, şaşırtma aralığı ve kirlilik değerlerini girin. Kern yöntemi film katsayılarını, U'yu, alanı ve iki basınç düşümünü verir (siz vermediyseniz çıkışlara uygulanır). Değiştiriciyi değerlendirmek için ısıl spesifikasyonu boş bırakın; fazla tasarımı görmek için çıkış sıcaklığı veya görev verin. Örnek: *Toluene cooler*.

**Akış yönü.** Isı değiştirici, ayarlarında *Paralel akım* seçilmedikçe ters akımlıdır. Paralel akım tek boru geçişi ister ve soğuk çıkış sıcak çıkıştan daha sıcak olamaz.

**Isı değiştirici bölgeleri.** Değiştirici görevini bölgelere ayırır (varsayılan 10, yan panel → *Bölge analizi*) ve içindeki her kabarcık/çiğ noktasına bir bölge sınırı ekler. UA bölgelerin toplamıdır, *en küçük yaklaşma* iç pinch noktasıdır; Sonuçlar sayfası T–Q ısı eğrilerini çizer. Uçlar sorunsuz görünse bile değiştiricinin içindeki sıcaklık kesişmesi bildirilir. Örnek: *Steam-heated vaporizer*.

**Kısa yol kolonu: kondenser ve basınç düşüşü.** *Kolon basıncı* tepe basıncıdır; *Kolon basınç düşüşü* alt ürünü tepe basıncı + ΔP'ye koyar (ör. tepede 2,0 bar, düşüş 0,1 bar → alt ürün 2,1 bar). Üst ürün çözünmüş hafif gaz (H₂, CH₄) taşıyorsa düşük basınçta kabarcık noktası olmaz ve motor bir *Kondenser sıcaklığı* ister: üst ürün o sıcaklıkta, kısmen buhar olarak çıkar; çıkış gazını ve sıvı ürünü ayırmak için aynı sıcaklıkta bir flaşa bağlayın. Örnek: *HDA benzene plant — CHEMCAD-validated case* (15 numaralı kolon, kondenser 50 °C).

**Distilasyon kolonunda pompalı sirkülasyon.** **Sıvı yan çekiş** çıkışını bir ısıtıcı/soğutucuya, soğutucu çıkışını da kolonun ikinci veya üçüncü besleme girişine bağlayın. Çekiş kademesini ve molar debiyi, dönüş kademesini ve negatif soğutucu yükünü veya daha düşük bir çıkış sıcaklığını girin. Kademeler kondenserden başlayarak sayılır. Geri döngü otomatik çözülür.

**İzotermal absorber ve gaz sıyırıcı.** Sıvı beslemeyi üstten, buhar beslemesini alttan bağlayın. Kademe sayısını ve ortak sıcaklığı girin. Basınç belirtmezseniz kolon daha düşük besleme basıncını kullanır. Sonuçlarda gaz ve sıvı ürünleri, kademe debileri ve sıcaklığı korumak için gereken net ısı yükü görünür.
