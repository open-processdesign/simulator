# Kuram kılavuzu: faz dengesi

Her özellik yönteminin bir karışımın fazlarını nasıl bulduğu, neyi varsaydığı ve nerede geçerli olmadığı. [English](THEORY_PHASE_EQUILIBRIUM.md). Diğer bölümler: [ısı ve taşınım özellikleri](THEORY.tr.md), [üniteler](THEORY_UNITS.tr.md). Denetimlerin sayıları [VALIDATION.md](VALIDATION.md) dosyasındadır.

Simgeler: $z_i, x_i, y_i$ toplamın, sıvının ve buharın mol kesirleri, $K_i = y_i/x_i$, $\beta$ buhar oranı, $f_i$ fugasite, $\varphi_i$ fugasite katsayısı, $\gamma_i$ aktiflik katsayısı, $P_i^{sat}$ buhar basıncı, $T_{r}=T/T_c$, $\omega$ asentrik faktör, $k_{ij}$ ikili etkileşim parametresi.

## Flaş hesabı

Dengede her bileşenin fugasitesi iki fazda aynıdır, $f_i^L = f_i^V$. İki biçim kullanılır:

$$K_i = \frac{\gamma_i(T,x)\,P_i^{sat}(T)}{P} \qquad\text{veya}\qquad K_i = \frac{\varphi_i^L(T,P,x)}{\varphi_i^V(T,P,y)}$$

Birincisi (değiştirilmiş Raoult yasası) aktiflik modellerinindir ve ideal gaz kullanır; ikincisi hâl denklemlerinindir. Buhar oranı Rachford–Rice denkleminden bulunur:

$$\sum_i \frac{z_i\,(K_i-1)}{1+\beta\,(K_i-1)} = 0$$

- Verilenler $T$ ve $P$, $P$ ve $\beta$, $T$ ve $\beta$ ya da $P$ ile entalpi veya entropi olabilir.
- Bir sıvının ikiye ayrılıp ayrılmadığı Michelsen'in teğet düzlem ölçütüyle sınanır (Fluid Phase Equilib. 9 (1982) 1). Deneme bileşimleri saf bileşenlerin yakınından başlar:

$$\ln W_i = \ln x_i + \ln\varphi_i(x) - \ln\varphi_i\!\left(\frac{W}{\sum_j W_j}\right) \qquad \text{kararsız, eğer } \sum_i W_i > 1$$

- İki sıvı fazı `decanter`, `three_phase_flash` ve `liquid_liquid_extractor` hesaplar. Diğer üniteler tek sıvı hesaplar; kolonlar bu sıvının ayrılacağı yerde uyarır.

- Saf katılar (`solid_flash`) aynı aramaya katılır. $i$ bileşeninin katısı, fugasitesine bir üst sınır koyar: $f_i \le f_i^S(T,P)$. $E_i=\sum_j \beta_j/\varphi_{ij}$ akışkan fazlar $j$ üzerindendir; $\beta_j \ge 0$ miktarları şu dışbükey fonksiyonu en küçük yapar (Michelsen, Comput. Chem. Eng. 18 (1994) 545; katılar burada eklendi):

$$Q = \sum_j \beta_j + \sum_i q_i, \qquad q_i = \begin{cases} -z_i \ln E_i & E_i \ge z_i P/f_i^S \\ \text{teğeti, eğimi } -f_i^S/P & \text{altında} \end{cases}$$

  Katı miktarı $z_i - E_i f_i^S/P$ olur. Kuru buz için $f^S$ süblimleşme basıncından, öteki katılar için $\ln(f^S/f^L) = -\frac{\Delta h_{fus}}{R}\left(\frac1T-\frac1{T_m}\right)$ bağıntısından bulunur.

**Sınırlar.** İdeal gazlı aktiflik modelleri, basıncın sıvıya etkisini (Poynting düzeltmesi) ve buharın ideallikten sapmasını hesaba katmaz. Çoğu karışımda bu, yaklaşık 10 bar'a kadar küçüktür. Buharda çift oluşturan asitlerde (formik, asetik) 1 bar'da bile küçük değildir.

## Hangi yöntem

| Karışım | Yöntem |
|---|---|
| Benzer moleküller, düşük basınç | `IDEAL` |
| Hidrokarbonlar ve hafif gazlar, her basınç | `PR`, `SRK`; yoğunluk için `TCPR`; doğal gaz için `GERG2008` |
| Polar sıvılar, yaklaşık 10 bar altı | `NRTL`, `UNIQUAC`; iki sıvı faz yoksa `WILSON` da olur |
| Verisi olmayan polar sıvılar | `UNIFAC_DORTMUND`, `UNIFAC` |
| Yüksek basınçta polar karışımlar, polar sıvıda gazlar | `PSRK`, `CPA`, `PCSAFT`, `PRSV` |
| Yalnız su ve buhar | `IAPWS97` |
| Suda tuzlar | `PITZER` |

## İdeal karışım

`IDEAL`: Raoult yasası, $K_i = P_i^{sat}/P$. Buhar basınçları veri bankasından gelir (*Özellik verileri* ekranı denklemi ve kaynağı gösterir). Bir bileşenin kritik sıcaklığının üstünde buhar basıncı bir uzatmadır; gazlar için Henry yasasını veya bir hâl denklemini kullanın.

## Kübik hâl denklemleri

`PR` (Peng ve Robinson, 1976) ve `SRK` (Soave, 1972):

$$P = \frac{RT}{V-b} - \frac{a\,\alpha(T)}{V(V+b)+b(V-b)} \qquad\qquad P = \frac{RT}{V-b} - \frac{a\,\alpha(T)}{V(V+b)}$$

$$\alpha = \left[1+\kappa(\omega)\left(1-\sqrt{T_r}\right)\right]^2 \qquad a = \sum_i\sum_j x_i x_j \sqrt{a_i a_j}\,(1-k_{ij}) \qquad b = \sum_i x_i b_i$$

- $k_{ij}$ şu sırayla alınır: sizin değeriniz; ChemSep tablosu; E-PPR78 gruplarından 298,15 K'de tahmin (Qian, Jaubert ve Privat, 2013); sıvısı, yayımlanmış $k_{ij}$ değeriyle (Rehner, Bardow ve Gross, 2023) PC-SAFT'a en yakın olan değer (su hariç); yoksa uyarıyla 0. ChemSep ve E-PPR78 değerleri SRK için dönüştürülür (Jaubert ve Privat, 2010).
- `PRSV` (Stryjek ve Vera, 1986) bir sabit ($\kappa_1$) ekler: $\kappa = \kappa_0(\omega) + \kappa_1(1+\sqrt{T_r})(0.7-T_r)$. Sabit burada $T_r$ = 0,5–0,95 arasında veri bankasının buhar basınçlarına uydurulur; $T_c$ değeri 25 °C'nin altında olan gazlarda 0'dır.
- `TCPR` (Le Guennec, Privat ve Jaubert, 2016) Twu'nun alfa fonksiyonunu kullanır ve hacmi kaydırır, $V = V_{PR} - c$; böylece $T_r$ = 0,8'de doymuş sıvının hacmi ölçülen hacim olur. Kaydırma faz dengesini değiştirmez.

**Sınırlar.** `PR` ve `SRK` sıvı hacimleri çoğu zaman %5–15 yanlıştır (`TCPR` kullanın). Tek bir $k_{ij}$, su veya alkolün hidrokarbonla dengesini iki sıvıda birden veremez; `CPA` kullanın. Karışımın kritik noktası yakınında bütün kübik denklemler duyarsızdır.

## Tahmine dayalı Soave–Redlich–Kwong

`PSRK` (Holderbaum ve Gmehling, 1991) SRK'nın karışım kuralını UNIFAC'tan alır; $\alpha_i = a_i/(b_iRT)$ ve $A_1 = -0.64663$:

$$\alpha_m = \sum_i x_i\alpha_i + \frac{1}{A_1}\left[\frac{g^E}{RT} + \sum_i x_i\ln\frac{b}{b_i}\right]$$

Polar sıvılardaki gazlar için de ikili veri gerekmez. **Sınırlar.** Suda hidrojen sülfür için daha az güvenilirdir; her bileşenin grupları bilinmelidir.

## Çok sabitli hâl denklemleri

- `BWRS` (Starling, 1973; Han ve Starling, 1972): basınç, yoğunluğun polinomu ve bir üstel terimdir; on bir sabit $T_c$, kritik yoğunluk ve $\omega$ değerinden gelir. Girilmedikçe $k_{ij}$ 0'dır. Doğal gaz ve yaklaşık oktana kadar hidrokarbonlar için.

$$P = \rho RT + \left(B_0RT - A_0 - \frac{C_0}{T^2} + \frac{D_0}{T^3} - \frac{E_0}{T^4}\right)\rho^2 + \left(bRT - a - \frac{d}{T}\right)\rho^3 + \alpha\left(a+\frac{d}{T}\right)\rho^6 + \frac{c\rho^3}{T^2}(1+\gamma\rho^2)e^{-\gamma\rho^2}$$

- `LKP` (Plöcker, Knapp ve Prausnitz, 1978): basit bir akışkan ile n-oktan arasında karşılık gelen hâller, $Z = Z^{(0)} + \frac{\omega}{\omega^{(r)}}\left(Z^{(r)} - Z^{(0)}\right)$. İki akışkan da karışımın indirgenmiş sıcaklık ve basıncında alınır. Hafif hidrokarbon ve gazlarda entalpisi iyidir. $k_{ij}$ yayımlanmış tablodan gelir; tabloda olmayan hidrokarbon için $T_c V_c$'den tahmin edilir.
- `GERG2008` (Kunz ve Wagner, 2012): doğal gazın referans denklemi, dekana kadar 21 bileşen. Başka bileşen kabul edilmez.
- `IAPWS97`: su ve buhar için endüstriyel denklem. Tek bileşen: su.

**Sınırlar.** `BWRS` ve `LKP`; su, alkol ve birbirine bağlanan diğer moleküller için uygun değildir.

## Bağlanmalı hâl denklemleri

Artık Helmholtz enerjisi $F = A^{res}/(RT)$ bir toplamdır; basınç, fugasite, entalpi ve entropi onun türevleridir, bu yüzden birbiriyle tutarlıdır.

$$F_{\mathrm{PCSAFT}} = F^{chain} + F^{disp} + F^{assoc} + F^{dipole} \qquad F_{\mathrm{CPA}} = F^{SRK} + F^{assoc} \qquad F^{assoc} = \sum_i n_i\sum_{A_i}\left(\ln X_{A_i} - \frac{X_{A_i}}{2} + \frac12\right)$$

$X_A$, bağ yapmamış $A$ uçlarının payıdır.

- `PCSAFT` (Gross ve Sadowski, 2001 ve 2002; dipoller Gross ve Vrabec, 2006) her bileşenin uydurulmuş parametrelerini ister; parametre yoksa hesap yapılmaz.
- `CPA` (Kontogeorgis ve arkadaşları, 1996 ve 1999) kendi kendine bağlanan maddelerin parametrelerini içerir; diğerleri SRK'dır. Bilinen değer yoksa suyla olan $k_{ij}$, 25 °C'deki Henry sabitinden bulunur.

**Sınırlar.** Bağ yapması gereken ama parametresi olmayan bileşen `CPA` içinde uyarıyla SRK olarak alınır.

## Aktiflik modelleri

Hepsinde $\ln\gamma_i$ fazlalık Gibbs enerjisinin türevidir ve sıvının üstünde ideal gaz vardır. Fazlalık entalpisi $h^E = -RT^2\,\partial(g^E/RT)/\partial T$ bağıntısından gelir.

`MARGULES` ve `VANLAAR`: yalnız iki bileşen, sabitler sıcaklıktan bağımsız (karışma ısısı yok):

$$\frac{g^E}{RT} = x_1x_2\,(A_{21}x_1 + A_{12}x_2) \qquad\qquad \frac{g^E}{RT} = \frac{A_{12}A_{21}x_1x_2}{A_{12}x_1 + A_{21}x_2}$$

`WILSON` (1964) ve `NRTL` (Renon ve Prausnitz, 1968):

$$\frac{g^E}{RT} = -\sum_i x_i\ln\sum_j x_j\Lambda_{ij},\quad \Lambda_{ij} = e^{a_{ij}+b_{ij}/T} \qquad\qquad \frac{g^E}{RT} = \sum_i x_i\frac{\sum_j x_j\tau_{ji}G_{ji}}{\sum_k x_kG_{ki}},\quad \tau_{ij} = \frac{b_{ij}}{T},\quad G_{ij} = e^{-\alpha_{ij}\tau_{ij}}$$

`UNIQUAC` (Abrams ve Prausnitz, 1975) moleküllerin büyüklüğünü $r$ ve yüzeyini $q$ kullanır; $\Phi$ ve $\theta$ hacim ve yüzey paylarıdır, $\tau_{ij} = e^{b_{ij}/T}$:

$$\frac{g^E}{RT} = \sum_i x_i\ln\frac{\Phi_i}{x_i} + 5\sum_i q_ix_i\ln\frac{\theta_i}{\Phi_i} - \sum_i q_ix_i\ln\sum_j\theta_j\tau_{ji}$$

- Parametreler: sizin değeriniz; ChemSep tablosu; NIST ThermoML arşivindeki ölçümlere uydurulmuş değer; yoksa diğer modellerden birine, yayımlanmış $k_{ij}$ değeriyle PC-SAFT'a (su hariç) veya UNIFAC'a uydurulmuş tahmin. Sonuç, tahmin edilen çiftleri adıyla bildirir ve bir ayırma, uydurmanın dayandığı ölçümlerin 50 K'den fazla dışındaysa uyarır.
- `WILSON` iki sıvıyı anlatamaz ve iki sıvı fazlı ünitelerde kabul edilmez.

`UNIFAC` ve `UNIFAC_DORTMUND` (değiştirilmiş, etkileşimleri sıcaklığa bağlı) $\gamma_i$ değerini moleküllerin gruplarından ($k$) kurar:

$$\ln\gamma_i = \ln\gamma_i^{C} + \sum_k \nu_k^{(i)}\left(\ln\Gamma_k - \ln\Gamma_k^{(i)}\right)$$

Yayımlanmış tabloda karışımın bir etkileşimi yoksa bütün etkileşimler UNIFAC 2.0'dan alınır (Hayer ve arkadaşları, 2025) ve sonuç bunu söyler.

`REGULAR` (Scatchard ve Hildebrand) yalnız çözünürlük parametresini $\delta$ ve 25 °C'deki sıvı hacmini ister; $\bar\delta$ hacme göre ortalamadır. `FLORY` farklı büyüklükteki moleküllerin karışma entropisini ekler (Flory ve Huggins):

$$RT\ln\gamma_i = V_i(\delta_i-\bar\delta)^2 \qquad\qquad \ln\gamma_i = \ln\frac{V_i}{\bar V} + 1 - \frac{V_i}{\bar V} + \frac{V_i(\delta_i-\bar\delta)^2}{RT}$$

**Sınırlar.** `REGULAR` ve `FLORY` polar olmayan sıvılar içindir. Grup yöntemleri tahmindir: tasarımdan önce azeotropu veya iki sıvıya ayrılmayı ölçümle karşılaştırın. Kaynama verisine uydurulan parametreler sıvı–sıvı ayrılmasını kaçırabilir; tersi de olur.

## Çözünmüş gazlar

Aktiflik modeliyle bir bileşen Henry yasasına uyabilir, $y_iP = x_iH_i$; örneğin suda oksijen:

$$\ln\frac{H_{ij}}{\mathrm{Pa}} = a + \frac{b}{T} + c\ln T + d\,T$$

14 yaygın gazın sudaki sabitleri 0–200 °C arasında IAPWS denklemini izler (Fernández-Prini ve diğerleri, 2003); ötekiler, Sander derlemesiyle (2023) uyuştuğu yerde ChemSep'ten, yoksa Sander'den gelir; diğer çözücülerde Peng–Robinson ile tahmin edilir. **Sınır:** seyreltik çözeltiler, birkaç mol yüzdesi.

## K değerleri

- `KVALUE`: bir $P_0$ basıncında denklem veya tablo olarak sizin $K_i(T)$ değerleriniz; başka basınçta $K = K_0P_0/P$.
- `GRAYSON` (Grayson ve Streed, 1963; Chao ve Seader'in biçimi, 1961): $K_i = \nu_i\gamma_i/\varphi_i^V$. Saf sıvının fugasite katsayısı $\nu_i$; $T_r$, $P_r$ ve $\omega$ değerinden, $\gamma_i$ düzenli çözeltiden, $\varphi_i^V$ Redlich–Kwong'dan gelir. Rafinerideki hidrojen ve hidrokarbonlar için; azot, karbondioksit ve polar bileşenler için değil.

Entalpileri başka bir yöntemden gelir (`IDEAL`, `GRAYSON` için `SRK`) ya da sizin seçtiğinizden. Her akış şemasında entalpi için ayrı bir yöntem seçebilirsiniz. **Sınır:** o zaman ikisi $\Delta h = -RT^2\,\partial\ln K/\partial T$ eşitliğini tam sağlamaz.

## Suda tuzlar

`PITZER`: Pitzer'in iyon etkileşim modeli, Harvie, Møller ve Weare'in (1984) biçimiyle, molalite ölçeğinde; iyon tepkimeleri ve çöken tuzlarla. Debye–Hückel eğimi suyun yoğunluğundan ve dielektrik sabitinden gelir. Aktiflik katsayılarını, ozmotik katsayıyı, pH'ı ve hangi tuzların çöktüğünü hesaplar. **Sınır:** yalnız tablosundaki iyonlar.

Akış şemasında bileşenler, tartılıp konduğu gibi tuzlar, asitler, bazlar ve sulu kristallerdir; iyonlar dengeden çıkar. Aynı çözelti birkaç bileşen takımıyla yazılabilir: HCl ile NaOH, NaCl ile sudur. Motor her zaman aynı iyonları taşıyan $n_k\ge 0$ akışlarından $\sum c_kn_k$ toplamını en küçük yapanı alır; serbest asit ve bazların katsayısı en büyük, çözünmüş gazlarınki daha küçük, tuzlarınki en küçüktür. Böylece nötrleşme ve çökelme, tüketilen ve üretilen bileşenler olarak görünür. Entalpi, 25 °C'deki sıvı sudan ve sonsuz seyreltik iyonlardan sayılır; tepkime ısısı akımların entalpisinin içindedir, ayrı bir terim gerekmez.

Çözeltinin üstündeki gazda buhar, CO₂ ve NH₃ bulunur. Her birinin kısmi basıncı çözeltinin gerektirdiği kadardır: $p_i=m_i\gamma_i/K_i(T)$, $K_i$ mol/(kg Pa) cinsinden; su için $p_w=a_wp_w^{sat}$. Verilen bir gaz hacmi $V$ için gazda $n_i=p_iV/RT$ vardır, kalanı sıvıdadır; $V$ büyüdükçe toplam basınç düşer, bu yüzden akımın basıncını tek bir $V$ verir. Isı yükü verildiğinde bunun yerine buhar miktarı aranır. **Sınırlar:** gaz idealdir (5 bar üzerinde uyarı çıkar); çok amonyağın CO₂ ile karşılaştığı yerde oluşan karbamat hesapta yoktur.

Karnalit (KMgCl₃·6H₂O) gibi bir çift tuz, her kristal gibi, iyonlarının aktiflik çarpımı kendi sabitine ulaşınca çöker. Sıvıda, onu oluşturan tuzlar olarak sayılır. Bileşimi değişen kristaller (katı çözeltiler) hesaplanmaz.
