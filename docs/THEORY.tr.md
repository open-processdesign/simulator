# Kuram kılavuzu

Motorun ne hesapladığı; varsayımları, sınırları ve kaynaklarıyla. [English](THEORY.md). Bu bölüm ısı, yoğunluk ve taşınım özelliklerini ve veriye uydurulan denklemleri kapsar. Diğer bölümler: [faz dengesi](THEORY_PHASE_EQUILIBRIUM.tr.md), [üniteler](THEORY_UNITS.tr.md). Her denklemin hangi sayılarla karşılaştırıldığı [VALIDATION.md](VALIDATION.md) dosyasındadır.

Simgeler: $T$ sıcaklık, $P$ basınç, $R$ gaz sabiti, $x_i$, $w_i$ mol ve kütle kesirleri, $M$ mol kütlesi, $V$ molar hacim, $\rho_r = V_c/V$ indirgenmiş yoğunluk.

## Aktivite modellerinde sıvının entalpisi ve entropisi

Sıvının üstünde ideal gaz kullanan yöntemlerde geçerlidir: IDEAL, NRTL, Wilson, UNIQUAC, UNIFAC ve benzerleri (`adapters/liquid_enthalpy.py`).

$$h_i^L(T) = h_i^{ig}(T_a) - \Delta h_i(T_a) + \int_{T_a}^{T} c_{p,i}^L\,dT \qquad s_i^L(T) = s_i^{ig}(T_a, P_i^{sat}) - \frac{\Delta h_i(T_a)}{T_a} + \int_{T_a}^{T} \frac{c_{p,i}^L}{T}\,dT$$

- $T_a$ normal kaynama noktası, $\Delta h_i$ oradaki buharlaşma ısısıdır. Clausius–Clapeyron denkleminden %10'dan fazla ayrılırsa yerine $\Delta h_i = R T_a^2\, d\ln P_i^{sat}/dT$ alınır.
- Karışıma aktivite modelinin fazlalık entalpisi eklenir.
- 0,9 $T_c$ üstünde ideal gaza uzaklık sabit kalır. Henry yasasına uyan çözünenler $h^{ig} - R T^2\, d\ln H/dT$ değerini korur.

**Sınırlar.** Buhar ideal gaz kalır, yani entalpisi basınçla değişmez: 15–30 bar'da ısıtma yükünün yüzde birkaçı. Kübik durum denklemleri sıvıyı kendi sapma fonksiyonlarından alır; sıvı suyun ısı kapasitesi %8 (PR) ile %25 (tcPR) arası yüksek çıkar ve uygulama bunu söyler. Yalnız su için IF97 kullanın.

## Isı kapasitesi, kritik nokta ve kaynama noktası

`thermo` ve `chemicals` kütüphanelerinin denklem ve tabloları belirli bir sırayla kullanılır; *Özellik verileri* ekranı kullanılan denklemi, kaynağını, aralığını ve tahmin olup olmadığını gösterir. Yanlış ilk seçimler değiştirilir (`data/correlation_methods.py`, `data/critical_points.py`). Veri yoksa sıvının ısı kapasitesi, gazınki ile Rowlinson ve Poling düzeltmesinin toplamıdır:

$$\frac{c_p^L - c_p^{ig}}{R} = 1.586 + \frac{0.49}{1-T_r} + \omega\left[4.2775 + \frac{6.3\,(1-T_r)^{1/3}}{T_r} + \frac{0.4355}{1-T_r}\right]$$

Veriye göre ortanca hata %3; bileşenlerin %90'ı %15 içinde.

## Oluşum entalpisi ve Gibbs enerjisi

298,15 K ve 1 bar'da ideal gaz değerleri kaynaklar arasında karşılaştırılır. Gaz değeri yoksa sıvının ölçülmüş değerleri kullanılır:

$$\Delta_f H^{ig} = \Delta_f H^{L} + \Delta h \qquad S^{ig} = S^{L} + \frac{\Delta h}{T} + R\ln\frac{P^{sat}}{1\ \text{bar}}$$

Tahminler (Joback, yapı) en son gelir ve sonuçlarda tahmin diye belirtilir.

## Basınç altındaki sıvının yoğunluğu

Doymuş hacim bileşenin denkleminden, basınç etkisi 10 bar'dan itibaren Thomson, Brobst ve Hankinson denkleminden gelir (AIChE J. 28 (1982) 671). Durum denklemleri gazın hacmini verir; sıvıda bağıntı kullanılır.

## Viskozite

- **Gaz:** düşük basınçta Brokaw karışım kuralı (NASA TN D-4496, 1968); her bileşenin polarlık parametresi $\delta = 1940\,\mu^2/(V_b T_b)$, polar olmayan gazlarda sıfır. Basınç altında (Jossi, Stiel ve Thodos, AIChE J. 8 (1962) 59):

$$\left[(\mu-\mu^\circ)\,\xi + 1\right]^{1/4} = 1.0230 + 0.23364\rho_r + 0.58533\rho_r^2 - 0.40758\rho_r^3 + 0.093324\rho_r^4$$

  $0.1 < \rho_r < 3$ ve polar olmayan gazlar için; 0,1'in altında artık terim $\rho_r$ ile orantılı azalır.
- **Sıvı:** $\ln\mu = \sum x_i \ln\mu_i$, basınç Lucas denklemiyle (su dışında). **Sınır:** alkol, asit ya da glikollü su bu kuralın verdiğinden çok daha viskozdur; 25 °C'de %40 etanolde üç kat (T1272).

## Isı iletkenliği

- **Gaz:** Lindsay ve Bromley çarpanlarıyla Wassiljewa denklemi (Ind. Eng. Chem. 42 (1950) 1508); basınç altında Stiel ve Thodos artık terimi (AIChE J. 10 (1964) 26).
- **Sıvı:** iki bileşende Filippov denklemi, daha fazlasında $k^{-2} = \sum w_i k_i^{-2}$; basınç DIPPR 9G ile. Karışımlar ölçümle karşılaştırılmadı.

## Yüzey gerilimi

Winterfeld, Scriven ve Davis kuralı. Alkol, karboksilik asit ya da ketonlu suda Tamura, Kurata ve Odani denklemi (J. Phys. Chem. 59 (1955) 1180): $\sigma^{1/4} = \psi\,\sigma_w^{1/4} + (1-\psi)\,\sigma_o^{1/4}$; $\psi$, yüzeyin suyla kaplı payıdır. Etanol–suda %10 içinde.

## Veriye uydurulan denklemler

*Veriden özellik denklemi* aracı $\sum (r_k)^2$ toplamını en aza indirir; $r_k$ göreli sapma, mutlak sapma ya da verilen belirsizliğe bölünmüş sapmadır. $J$, $r$'nin türevleri ve $n-p$ serbestlik derecesi olmak üzere:

$$s^2 = \frac{\sum r_k^2}{n-p} \qquad \mathrm{cov} = s^2 (J^TJ)^{-1} \qquad \theta_i \pm t_{0.975,\,n-p}\sqrt{\mathrm{cov}_{ii}}$$

Studentlaştırılmış sapması %1 düzeyinde Student sınamasını geçemeyen nokta aykırıdır (Bonferroni); sapmaları %1 düzeyinde Wald ve Wolfowitz dizi sınamasını geçemeyen denklemin biçimi yanlıştır. **Sınır:** aralıklar doğrusal yaklaşımdır ve bütün noktaların ortak hatasını kapsamaz.
