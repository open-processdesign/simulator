# Kuram kılavuzu: üniteler

Akış şemasındaki her ünitenin ne hesapladığı, neyi varsaydığı ve nerede geçerli olmadığı. [English](THEORY_UNITS.md). Diğer bölümler: [ısı ve taşınım özellikleri](THEORY.tr.md), [faz dengesi](THEORY_PHASE_EQUILIBRIUM.tr.md). Çözülmüş bir ünitede *Hesabı göster* bu denklemleri sizin sayılarınızla gösterir. Ünitelerin yayımlanmış örneklere göre durumu [VALIDATION.md](VALIDATION.md) dosyasındadır.

Simgeler: $F$ molar debi, $z_i$ mol kesri, $n_i = Fz_i$, $h$, $s$ molar entalpi ve entropi, $Q$ prosese verilen ısı (alınıyorsa negatif), $W$ mil işi, $\eta$ verim, $\nu$ stokiyometri katsayısı, $\xi$ tepkime ilerlemesi.

## Her ünite için geçerli olanlar

$$\sum_{in} n_i + \sum_r \nu_{ir}\xi_r = \sum_{out} n_i \qquad\qquad \sum_{in} F h + Q + W = \sum_{out} F h$$

- Kararlı hâl. Kinetik ve potansiyel enerji, enerji denkliğine girmez.
- Ünitenin bir girdisi yoksa çevreye ısı kaybı yoktur.
- Çıkışlar kendi sıcaklık ve basınçlarında faz dengesindedir ([faz dengesi](THEORY_PHASE_EQUILIBRIUM.tr.md)).
- Reaktörlerde entalpi elementlerden sayılır, 298,15 K'de ideal gazla $h + \sum z_i\,\Delta h^\circ_{f,i}$; tepkime ısısı böylece denkliğin içindedir.

Geri döngülü bir akış şeması ünite ünite çözülür. Döngüyü kapatan akımlar (kesme akımları) tahmin edilir ($x$) ve hesaplanır ($g(x)$); ikisi aynı olana kadar sürer. Her değişken için Wegstein adımı, $q$ −5 … 0 aralığında:

$$x_{k+1} = q\,x_k + (1-q)\,g_k \qquad q = \frac{s}{s-1} \qquad s = \frac{g_k-g_{k-1}}{x_k-x_{k-1}}$$

Bunun yerine doğrudan yerine koyma, Broyden veya Newton yöntemi seçilebilir. Döngünün içindeki bir akıma tam durum verirseniz döngü orada kesilir ve sizin değerlerinizden başlar.

## Akımlar ve basit üniteler

- **Besleme** (`feed`), **Ürün** (`product`): besleme; basınç, debi, bileşim ve sıcaklık ya da buhar oranı ister. Ürün yalnız akımı bitirir.
- **Karıştırıcı** (`mixer`): adyabatik, $F h = \sum F_jh_j$. Basınç verilmezse çıkış en düşük giriş basıncını alır.
- **Ayırıcı** (`splitter`): her çıkış girişle aynı hâldedir; sonuncusu kalanı alır.
- **Bileşen ayırıcı** (`component_splitter`): her bileşenin verilen payı üstten çıkar. **Sınır:** bu ayırmanın mümkün olup olmadığına bakmaz.
- **Isıtıcı / Soğutucu** (`heater`): çıkış sıcaklığı, buhar oranı veya ısı yükü; $Q = F(h_{out}-h_{in})$.
- **Vana** (`valve`): $h_{out} = h_{in}$.
- **Filtre** (`filter`): katının ve sıvının verilen payları keke gider; buharsız tek sıvı faz.

## Faz ayırıcılar

- **Flaş** (`flash`): buhar ve tek sıvı dengede; sıcaklık, basınç, ısı yükü ve buhar oranından ikisi verilir.
- **Dekantör** (`decanter`), **Üç fazlı flaş** (`three_phase_flash`): kararlılık testiyle bulunan iki sıvı, ya da buhar ve iki sıvı. Yoğun sıvı ağır çıkışa gider; tek sıvı varsa o da. Flaşa sıcaklık, ısı yükü ya da buhar oranı verilir.

**Sınırlar.** Ayrılma tamdır: damlacık sürüklenmesi ve çökelme süresi yoktur. Kabın boyutunu *Analiz* ekranında hesaplayın.

## Pompalar, kompresörler ve genleştiriciler

$$W_{pump} = \frac{F V^L\Delta P}{\eta} \qquad W_{comp} = \frac{F\,(h_s-h_{in})}{\eta_s} \qquad W_{exp} = -\eta_s F\,(h_{in}-h_s) \qquad s(P_{out},T_s) = s_{in}$$

- **Pompa** (`pump`): girişteki hacmiyle sıkıştırılamaz sıvı.
- **Kompresör** (`compressor`), **Genleştirici** (`expander`): izentropik verim $\eta_s$; $h_s$ özellik yönteminden gelir, yani gerçek gazı da kapsar.
- **Politropik kompresör** (`polytropic_compressor`): gerçek gaz boyunca $dh/d\ln P = PV/\eta_p$ integrali.
- **Çok kademeli kompresör** (`multistage_compressor`): eşit basınç oranlı $(P_{out}/P_{in})^{1/N}$ kademeler ve aralarında soğutma.
- **Eğrili pompa** (`rated_pump`): pompanın eğrisi $H(Q)$, $\eta(Q)$; başka hızda benzerlik yasaları $Q\propto n$, $H\propto n^2$. Eldeki NPSH $(P_{in}-P_{bubble})/(\rho g)$; hız yükü içinde değildir.
- **Haritalı kompresör** (`rated_compressor`): makinenin haritası, giriş gazına göre düzeltilir ve dışına çıkılmaz. Surge çizgisinin altında makine çizgide çalışır, fazla gaz soğutularak geri döner.

**Sınırlar.** Mekanik ve motor kayıpları $\eta$ içinde değildir. Harita ve eğri, girilen veri kadar iyidir.

## Borular, vanalar ve kollektörler

**Boru kesiti** (`pipe`) hattı sabit entalpide dilimlere böler. Tek fazda Darcy–Weisbach ve Colebrook sürtünme katsayısı kullanılır:

$$\Delta P = f\,\frac{L}{D}\,\frac{\rho v^2}{2} + \rho g\,\Delta z + \sum K\,\frac{\rho v^2}{2} \qquad\qquad \frac{1}{\sqrt f} = -2\log_{10}\left(\frac{\varepsilon/D}{3.7}+\frac{2.51}{Re\sqrt f}\right)$$

- İki fazda: seçilmezse Beggs ve Brill (1973); isteğe bağlı Lockhart–Martinelli, Friedel, Müller-Steinhagen–Heck veya Chisholm.
- Bağlantı elemanları: Hooper'ın 2-K veya Darby'nin 3-K yöntemi, girişteki yoğunluk ve hızla.
- **Kontrol vanası (Kv)** (`rated_valve`): IEC 60534-2-1. Sıvı $\Delta P = F_L^2(P_1 - F_FP_v)$ değerinde boğulur, $F_F = 0.96-0.28\sqrt{P_v/P_c}$; gaz $x = F_\gamma x_T$ değerinde.
- **Hatlı kollektör** (`line_manifold`): çıkışlar verilen basınçlara giden hatlardır; debi, hepsi kollektör basıncından başlayacak şekilde paylaşılır.

**Sınırlar.** Boru boyunca ısı kaybı yoktur. Kinetik enerji değişimi basınç düşüşüne girmez; ses hızına yakın gazda kullanmayın. İki fazlı bağıntılar kolayca %30 yanılır.

## Isı değiştiriciler

$$Q = F_h(h_{h,in}-h_{h,out}) = F_c(h_{c,out}-h_{c,in}) \qquad\qquad UA = \sum_k\frac{\Delta Q_k}{\Delta T_{lm,k}} \qquad \Delta T_{lm} = \frac{\Delta T_1-\Delta T_2}{\ln(\Delta T_1/\Delta T_2)}$$

- **Isı değiştirici** (`heat_exchanger`): eşit ısı yüklü bölgeler; her kabarcık ve çiy noktasında bir sınır vardır, böylece yoğuşma ve kaynama izlenir. Geometri verilirse gövde-borulu değiştiricidir: boru tarafı Dittus–Boelter, Gnielinski veya laminer akış, gövde tarafı Kern yöntemi, geçiş düzeltmesi Bowman, Mueller ve Nagle.
- **Çok akımlı ısı değiştirici** (`multistream_exchanger`): en çok üç sıcak ve üç soğuk akım bileşik eğrilerde toplanır; $UA$ ve en küçük yaklaşım eğrilerin arasından bulunur.
- **Havalı soğutucu** (`air_cooler`): çapraz akışta yüksek kanatlı borular, hava tarafı Briggs ve Young; boru demetini boyutlandırır veya genişliği verilen demeti değerlendirir.
- **Yakıtlı fırın** (`fired_heater`): hava fazlasıyla tam yanma; baca gazının ve gövdenin kaybı verimi düşürür.
- **Çok etkili buharlaştırıcı** (`multi_effect_evaporator`): bütün etkilerin denklikleri eşit alanla birlikte çözülür; buhar IF97'den, çözeltinin kaynama noktası yükselmesiyle.

**Sınırlar.** Kern yöntemi yaklaşık %20–30 içinde doğrudur ve kaçak akımları içermez. Duvardaki viskozite düzeltilmez. Çok akımlı değiştiricide bir tarafın akımları her yerde aynı sıcaklıktadır.

## Dönüşümü veya dengesi verilen reaktörler

- **Dönüşüm reaktörü** (`conversion_reactor`): $\xi_r = X_r\,n_{key}/(-\nu_{key})$, tepkimeler sırayla.
- **Verim reaktörü** (`yield_reactor`): beslemenin kütlesi başına her ürünün kütlesi; bir element denk değilse uyarır.
- **Denge reaktörü** (`equilibrium_reactor`): her tepkime için, gazda $a_i = f_i/P^\circ$ ve sıvıda $f_i/f_i^{pure}$ ile,

$$\sum_i\nu_{ir}\ln a_i = \ln K_r(T) = -\frac{\Delta G_r^\circ(T)}{RT}$$

- **Gibbs reaktörü** (`gibbs_reactor`): verilen sıcaklık ve basınçta, her elementin miktarı korunarak Gibbs enerjisi en düşük bileşim (Gordon ve McBride, 1994):

$$\min_{n}\ \sum_i n_i\left(\frac{g_i^\circ}{RT} + \ln\frac{n_iP}{\sum_j n_j\,P^\circ}\right)\qquad \sum_i a_{ei}n_i = b_e$$

**Sınırlar.** Gibbs reaktöründe gaz idealdir ve yalnız akış şemasındaki bileşenler vardır: listede olmayan ürün oluşamaz. Katı karbon yoktur.

## Kinetikli reaktörler

Üslü Arrhenius yasası; isteğe bağlı ters tepkime ve adsorpsiyon terimleri. $C_i$ yerine kısmi basınç da kullanılabilir:

$$r = \frac{k_0e^{-E_a/RT}\prod_iC_i^{n_i} - k_0'e^{-E_a'/RT}\prod_iC_i^{n_i'}}{\left(1+\sum_jK_j\prod_iC_i^{n_{ij}}\right)^m}$$

Denge sabiti $K$ verilirse pay $k\prod_iC_i^{n_i}\,(1-Q/K)$ olur. Mertebeler ve enerjiler negatif olabilir; adsorpsiyon adımlarını hız sabitinde toplayan yayımlanmış denklemlerde böyledir. Mertebesi negatif olan madde yoksa denklemin değeri de yoktur, bu yüzden beslemede bulunmalıdır.

- **CSTR (sürekli karıştırmalı)** (`cstr`): çıkışın hâlinde $n_{i,out} = n_{i,in} + V\sum_r\nu_{ir}r_r$.
- **Piston akışlı reaktör (PFR)** (`pfr`): $dn_i/dV = \sum_r\nu_{ir}r_r$; verilen ısı yükü hacme eşit dağıtılır.
- **Dolgulu yataklı reaktör** (`packed_bed_reactor`): soğutuculu borularda piston akış ve Ergun basınç düşüşü. Tek tepkimede film ve gözenekler de hesaba katılabilir; Thiele modülü $\phi$ ile $\eta = \frac{1}{\phi}\left(\coth3\phi-\frac{1}{3\phi}\right)$:

$$-\frac{dP}{dz} = \frac{150\,\mu(1-\varepsilon)^2u}{\varepsilon^3d_p^2} + \frac{1.75\,(1-\varepsilon)\rho u^2}{\varepsilon^3d_p}$$

- **Akışkan yataklı reaktör** (`fluidised_bed_reactor`): Kunii ve Levenspiel'in kabarcıklı yatağı, birinci dereceden tek tepkime, tek sıcaklık.
- **Damlatmalı yataklı reaktör** (`trickle_bed_reactor`): gazdan gelen reaktan çözünür ve katalizörde birinci dereceden tepkimeye girer.
- **Gaz–sıvı reaktörü** (`gas_liquid_reactor`): van Krevelen ve Hoftijzer'in artırma faktörüyle film kuramı, $Ha = \sqrt{kC_BD_A}/k_L$.

**Sınırlar.** İdeal karışma veya ideal piston akış; eksenel ve radyal dağılım yoktur. Hız sabitleri sizindir: ölçüldükleri aralığın dışında sonuç bir tahmindir. Dolgulu ve damlatmalı yatakların etkinliği zamanla düşebilir; bütün yatakta aynı kabul edilir.

## Kolonlar

**Kısa yol kolonu** (`shortcut_column`) (Fenske, Underwood, Molokanov biçimiyle Gilliland, Kirkbride); ağır anahtara göre sabit bağıl uçuculuk $\alpha$:

$$N_{min} = \frac{\ln\left[\frac{r_{LK}}{1-r_{LK}}\frac{r_{HK}}{1-r_{HK}}\right]}{\ln\alpha_{LK}} \qquad \sum_i\frac{\alpha_iz_i}{\alpha_i-\theta} = 1-q \qquad R_{min}+1 = \sum_i\frac{\alpha_ix_{D,i}}{\alpha_i-\theta}$$

Ayrıntılı kolonlar her $j$ kademesinde bileşen denkliğini, Murphree verimiyle $E$ dengeyi, kesirlerin toplamını ve enerji denkliğini çözer (MESH):

$$l_{ij}+v_{ij} = l_{i,j-1}+v_{i,j+1}+f_{ij} \qquad y_{ij} = E\,K_{ij}x_{ij}+(1-E)\,y_{i,j+1} \qquad L_jh^L_j+V_jh^V_j = L_{j-1}h^L_{j-1}+V_{j+1}h^V_{j+1}+F_jh_{F,j}+Q_j$$

- **Distilasyon kolonu** (`distillation_column`): Wang ve Henke'nin kabarcık noktası yöntemi (1966), tek basınç ve ideal kademeler.
- **Genel kolon (kademeli)** (`stage_column`): bütün denklemler Newton yöntemiyle birlikte (Naphtali ve Sandholm, 1971); kondenser ve kaynatıcı isteğe bağlı, verim ve tepsi veya dolgu basınç düşüşüyle. Aynı değerlerdeki birden çok kararlı hal, istenirse bir belirtimin eğrisi dönüm noktalarından geçirilerek bulunur (Keller, 1977).
- **Reaktif damıtma** (`reactive_column`): aynısı, seçilen kademelerin sıvısında tepkimelerle.
- **Hız esaslı kolon** (`rate_based_column`): gerçek tepsiler veya dolgu dilimleri. Kütle ve ısı iki filmden Maxwell–Stefan denklemleriyle geçer; yalnız ara yüzey dengededir. Katsayılar: elek tepside AIChE yöntemi, rastgele dolguda Onda, düzenli dolguda Bravo, Rocha ve Fair.

$$y_i - y_i^I = \sum_k\frac{w_kN_i-w_iN_k}{g^V_{ik}}$$

- **Absorber** (`absorber`), **Sıyırıcı** (`stripper`): verilen tek sıcaklık ve basınçta ters akışlı denge kademeleri. Soğurma sıvıyı ısıtıyorsa `stage_column` kullanın.
- **Sıvı–sıvı ekstraktörü** (`liquid_liquid_extractor`): aynısı, iki sıvıyla.

**Sınırlar.** Kısa yol yöntemi azeotroplarda ve ideallikten çok sapan karışımlarda yanlıştır. Bütün kolonlar kademe başına tek sıvı hesaplar ve sıvı ayrılacaksa uyarır. Hız esaslı kolonda sürüklenme ve filmde tepkime yoktur.

## Katılar

Katılar bir tane boyutu tablosu taşır; ünite her boyut sınıfını ayrı işler, böylece her sınıfın kütlesi korunur.

- **Siklon** (`gas_cyclone`): Lapple oranları; tutulan pay $1/\left(1+(d_{50}/d)^2\right)$; basınç düşüşü sekiz hız yükü.
- **Torbalı filtre** (`bag_filter`): $\Delta P = (S_e+K_2CV\theta)V$; $C$ toz yükü, $\theta$ temizlemeler arası süre. Verim girilir.
- **Elektrostatik çöktürücü** (`electrostatic_precipitator`): Deutsch, tutulmayan pay $e^{-wA/Q}$.
- **Hidrosiklon** (`hydrocyclone`): kesme boyutu, debi bölünmesi ve keskinlik için Plitt denklemleri.
- **Santrifüj** (`sedimenting_centrifuge`): dönen kapta Stokes çökelmesi, borulu veya diskli.
- **Koyulaştırıcı** (`thickener`): Coe ve Clevenger, çökelme deneyinizden $A = \max_iQC\,(1/C_i-1/C_u)/u_i$.
- **Yıkama koyulaştırıcıları** (`washing_thickeners`): ideal karışan kademeler; katı sabit bir sıvı kütlesi taşır.
- **Kırıcı** (`crusher`): enerji Bond ile $W = 10W_i\left(1/\sqrt{P_{80}}-1/\sqrt{F_{80}}\right)$ (boyutlar µm), Rittinger veya Kick ile; boyutlar Gates, Gaudin ve Schuhmann dağılımı.
- **Bilyalı değirmen** (`ball_mill`): karışan tanklarda birinci dereceden kırılma, $p_i(1+S_i\tau) = f_i+\tau\sum_{j<i}b_{ij}S_jp_j$.
- **Elek** (`screen`): açıklıktan geçme olasılığı, keskinliğiyle kesme boyutu veya sizin tablonuz.

**Sınırlar.** Katı başına tek yoğunluklu küreler; topaklanma yok, değirmenler dışında kırılma yok. Bilyalı değirmenin sabitleri tek bir laboratuvar değirmeninindir; kendi değerlerinizi girin.

## Kristalizatörler ve kurutucular

- **Kristalizatör** (`solution_crystallizer`): ana çözelti, girdiğiniz çözünürlük tablosuna göre doygundur; hidratlar çözücü de alır. Karışan kapta boyutlar: $x = L/(G\tau)$ boyutundan ince olan pay $1-e^{-x}\left(1+x+\frac{x^2}{2}+\frac{x^3}{6}\right)$.
- **Döner kurutucu** (`rotary_dryer`): aktarım birimleri $\ln\frac{T_{in}-T_s}{T_{out}-T_s}$, $U a = 237\,G^{0.67}/d$.
- **Tünel kurutucu** (`tunnel_dryer`), **Kesikli kurutucu** (`batch_dryer`): kritik neme kadar sabit hız $h(T_g-T_s)/\lambda$, sonra denge nemine doğrusal azalma.
- `evaporator`, `crystallizer`: `PITZER` ile tuz çözeltisi dengesi; tek sıcaklık ve verilen buharlaşan su; tuzların ve hidratlarının kristalleri, pH, ısı. Aynı yöntemde bir karıştırıcı, beslemelerinin entalpisinde nötrleştirir ve çökeltir; `flash`, verilen sıcaklıkta ya da ısı yükünde CO₂, NH₃ ve buharı çözeltiden ayırır.

**Sınırlar.** Kuruma eğrileri sizin malzemenizin deneyinden gelir. İnce tane çözünmesi ve boyuta bağlı büyüme yoktur.

## Membranlar ve adsorpsiyon

- **Gaz membranı** (`gas_membrane`): sabit geçirgenlikle akı $J_i = Q_i\,(x_iP_F-y_iP_P)$; karışık, çapraz, ters veya paralel akış.
- **Ters ozmoz** (`reverse_osmosis`): su $J = A(\Delta P-\Delta\pi)$, tuz $Jc_p = B(c_m-c_p)$, duvardaki derişim film kuramından, $\pi = \varphi RT\sum\nu_ic_i$.
- **Adsorpsiyon yatakları** (`adsorption_beds`): sırayla çalışan yataklar; doğrusal itici kuvvet ve yarışmalı izotermlerle sabit yatak; sıcaklıkla veya basınçla rejenerasyon.

$$\frac{\partial\bar q_i}{\partial t} = k_i\,(q_i^*-\bar q_i)$$

- **Dondurma tamburu** (`freeze_out_drum`): gaz, en çok iki sıvı ve saf katılar eşit fugasitede, $f_i^{akışkan} = f_i^{katı}$. Kuru buz süblimleşme basıncından (Span ve Wagner), öteki katılar $\ln\frac{f^{katı}}{f^{sıvı}} = -\frac{\Delta h_{erime}}{R}\left(\frac{1}{T}-\frac{1}{T_m}\right)$ bağıntısından bulunur. Katı, kendi çıkışından kuru olarak ve kendi entalpisiyle ayrılır; arkasındaki ısıtıcı bu yüzden erime ya da süblimleşme ısısını da verir.

**Sınırlar.** Geçirgenlik basınçla veya diğer gazlarla değişmez. Yatak adsorpsiyonda izotermaldir ve rejenerasyon dengeye ulaşır; bu en iyi durumdur.

## Kaynaklar

Seader, Henley ve Roper, *Separation Process Principles*, 3. baskı (2011). Smith, Van Ness, Abbott ve Swihart, *Introduction to Chemical Engineering Thermodynamics*, 8. baskı (2018). Fogler, *Elements of Chemical Reaction Engineering*. Levenspiel, *Chemical Reaction Engineering*, 3. baskı (1999). Kern, *Process Heat Transfer* (1950). Sinnott, *Coulson and Richardson's Chemical Engineering*, cilt 6. EPA *Air Pollution Control Cost Manual*, 6. baskı. Taylor ve Krishna, *Multicomponent Mass Transfer* (1993). Her ünitenin dosyası kendi kaynaklarını yazar: `engine/opd_engine/unit_models/` ve `engine/opd_engine/adapters/`.
