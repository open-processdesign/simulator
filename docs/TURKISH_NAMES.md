# Turkish component names

The component search knows 150 components by their Turkish names (T1308, D705). The names are in `web/src/data/turkish_names.json`, the first one of each row for display. They are matched by CAS number, never by the English name, and are used by the search and the lists of the Components page only: flowsheet files keep the English name and the id made from it.

A name is listed only if one of these sources, all read on 26 December 2026, gives it for the CAS number of the row. Differences in capitals, spaces, hyphens and brackets were levelled, and u was written ü where the source leaves the dots out (*Butanon*). A new name needs a source of the same kind.

| Code | Source |
|---|---|
| A | Regulation on health and safety in work with chemicals (Resmî Gazete 28733, 12 August 2013), annex 1, occupational exposure limits; [copy](https://www.isguvenligi.net/wp-content/uploads/mevzuat/2013-kimy.pdf) |
| B | Turkish Food Codex, plastics in contact with food, lists of substances; [copy](https://sepa.org.tr/wp-content/uploads/2020/03/Gida-Maddeleri-ile-Temasta-Bulunan-Plastik.pdf) |
| C | List of dangerous substances, annex 2 of the regulation on their classification and labelling; [copy](https://www.crad.com.tr/UPLOAD/URUN/FILES/Ek_2TehlikeliMaddelerListesi-201706014.pdf) |
| D | Regulation on the inventory and control of chemicals, annex 1; [copy](https://www.egetest.com.tr/dokuman/K%C4%B0MYASALLARIN%20ENVANTER%C4%B0%20VE%20KONTROL%C3%9C%20HAKKINDA%20Y%C3%96NETMEL%C4%B0K%20EKLER%C4%B0.pdf) |
| E | Regulation on soil pollution, annexes; [ministry](https://webdosya.csb.gov.tr/db/cygm/icerikler/tkksdy-ekler-20180201144911.pdf) |
| F | Regulation on the quality of surface water, annex 5 (10 August 2016); [copy](https://www.isgcevre.com/files/mevzuat/61669_1_EK--5-YERUSTU-SU-KUTLELERINDE-BAZI-PARAMETRELER-ICIN-CEVRESEL-KALITE-STANDARTLARI-VE-KULLANIM-MAKSATLARI-(2).pdf) |
| G | Regulation on cosmetics, annex II; [agency](https://titck.gov.tr/storage/Archive/2023/contentFile/Kozmetik%20%C3%9Cr%C3%BCnler%20Y%C3%B6netmeli%C4%9Fi_42da2b01-a4f1-405c-a083-6667d2e038ea.pdf) |
| H | International Chemical Safety Cards in Turkish, [ILO and WHO](https://chemicalsafety.ilo.org/dyn/icsc/showcard.listcards3?p_lang=tr) |
| I | Catalogue of chemicals for schools, [Ministry of National Education](https://daym.meb.gov.tr/meb_iys_dosyalar/2017_10/12094750_001-KYMYA_Ynternet.pdf) |
| J | Product lists of two traders, for everyday names: [Detsan](https://www.detsankimya.com.tr/urunler/5/end-striyel-kimyasallar), [Grohn](https://grohn.com.tr/tr/kimyasallar) |

Where a source is plainly wrong it was not followed: some lists write *hidrojen sülfit* and *karbon disülfit* for the sulfides, and one card calls acetylene *etilen*.

Left out, because no source gave the name for exactly this component: *fosfor* (7723-14-0 appears only as red phosphorus), *diazot monoksit* (10024-97-2), *ispirto* (denatured, not pure ethanol), *kabartma tozu* (a mixture, not pure sodium bicarbonate), *epsom tuzu* (the heptahydrate, given for the anhydrous salt), *alçı taşı* and *jips* (10101-41-4), *kaya tuzu* (listed without a CAS number).

| CAS | Component | Turkish names | Source |
|---|---|---|---|
| 7732-18-5 | water | Su; saf su; destile su | B D J |
| 67-56-1 | methanol | Metanol; metil alkol | A B H |
| 64-17-5 | ethanol | Etanol; etil alkol | B H I |
| 71-23-8 | 1-propanol | 1-Propanol; n-propil alkol; propil alkol | B H |
| 67-63-0 | isopropanol | İzopropil alkol; izopropanol; 2-propanol | B H |
| 71-36-3 | 1-butanol | 1-Bütanol; n-bütanol; n-bütil alkol; bütil alkol | B H |
| 78-83-1 | 2-methyl-1-propanol | İzobütanol; izobütil alkol | H |
| 78-92-2 | 2-butanol | 2-Bütanol; sek-bütil alkol | H I |
| 75-65-0 | tert-butanol | tert-Bütanol; tert-bütil alkol | H |
| 108-93-0 | cyclohexanol | Siklohekzanol | H |
| 100-51-6 | benzyl alcohol | Benzil alkol | B |
| 107-21-1 | ethylene glycol | Etilen glikol; monoetilen glikol; glikol | A B I J |
| 57-55-6 | 1,2-propanediol | Propilen glikol; monopropilen glikol; 1,2-propandiol | B J |
| 111-46-6 | diethylene glycol | Dietilen glikol | B J |
| 112-27-6 | triethylene glycol | Trietilen glikol | B |
| 56-81-5 | glycerol | Gliserin; gliserol | B I J |
| 74-82-8 | methane | Metan | H |
| 74-84-0 | ethane | Etan | H |
| 74-98-6 | propane | Propan | H |
| 106-97-8 | butane | Bütan; n-bütan | B H |
| 75-28-5 | isobutane | İzobütan | H |
| 109-66-0 | pentane | Pentan | A B |
| 78-78-4 | isopentane | İzopentan | A B |
| 110-54-3 | hexane | Hekzan; n-hekzan | A J |
| 142-82-5 | heptane | Heptan; n-heptan | A |
| 111-65-9 | octane | Oktan; n-oktan | H |
| 540-84-1 | 2,2,4-trimethylpentane | İzooktan; 2,2,4-trimetilpentan | H |
| 124-18-5 | decane | Dekan; n-dekan | H |
| 287-92-3 | cyclopentane | Siklopentan | H |
| 110-82-7 | cyclohexane | Siklohekzan | A |
| 108-87-2 | methylcyclohexane | Metilsiklohekzan | H |
| 110-83-8 | cyclohexene | Siklohekzen | H |
| 74-85-1 | ethene | Etilen; eten | B H |
| 115-07-1 | propene | Propilen; propen | B H |
| 106-98-9 | 1-butene | 1-Büten | B |
| 115-11-7 | isobutene | İzobüten | B |
| 106-99-0 | 1,3-butadiene | 1,3-Bütadien; bütadien | B G |
| 78-79-5 | isoprene | İzopren | B |
| 74-86-2 | acetylene | Asetilen; etin | B H |
| 71-43-2 | benzene | Benzen | E F G |
| 108-88-3 | toluene | Toluen; metilbenzen | A E H |
| 95-47-6 | o-xylene | o-Ksilen; orto-ksilen | A E H |
| 108-38-3 | m-xylene | m-Ksilen | A E |
| 106-42-3 | p-xylene | p-Ksilen | A |
| 100-41-4 | ethylbenzene | Etilbenzen | A E |
| 100-42-5 | styrene | Stiren; vinilbenzen | B E F |
| 98-82-8 | cumene | Kümen; izopropilbenzen | A F |
| 91-20-3 | naphthalene | Naftalin | A E F I |
| 92-52-4 | biphenyl | Bifenil; difenil | F H |
| 120-12-7 | anthracene | Antrasen | E F H |
| 108-95-2 | phenol | Fenol | A B E I |
| 95-48-7 | o-cresol | o-Krezol; o-kresol | B E |
| 108-39-4 | m-cresol | m-Krezol; m-kresol | B E |
| 106-44-5 | p-cresol | p-Krezol; p-kresol | B E |
| 98-95-3 | nitrobenzene | Nitrobenzen | A E F |
| 62-53-3 | aniline | Anilin | H |
| 108-90-7 | chlorobenzene | Klorobenzen; monoklorobenzen | A E |
| 65-85-0 | benzoic acid | Benzoik asit | B E I |
| 100-52-7 | benzaldehyde | Benzaldehit | B |
| 98-86-2 | acetophenone | Asetofenon | H |
| 110-86-1 | pyridine | Piridin | A E |
| 109-99-9 | tetrahydrofuran | Tetrahidrofuran | A B |
| 123-91-1 | 1,4-dioxane | 1,4-Dioksan; dioksan | A G |
| 98-01-1 | 2-furaldehyde | Furfural | H |
| 110-02-1 | thiophene | Tiyofen | H |
| 80-62-6 | methyl methacrylate | Metil metakrilat | A |
| 50-00-0 | formaldehyde | Formaldehit | B I J |
| 75-07-0 | acetaldehyde | Asetaldehit | B |
| 67-64-1 | acetone | Aseton; dimetil keton; 2-propanon | A B E J |
| 78-93-3 | 2-butanone | Metil etil keton; etil metil keton; bütanon; MEK | A J |
| 108-94-1 | cyclohexanone | Siklohekzanon | A E J |
| 108-10-1 | 4-methyl-2-pentanone | Metil izobütil keton; MIBK | H |
| 64-18-6 | formic acid | Formik asit; karınca asidi | A B J |
| 64-19-7 | acetic acid | Asetik asit; sirke asidi; etanoik asit | A B J |
| 79-09-4 | propionic acid | Propiyonik asit; propionik asit | A B H |
| 79-10-7 | acrylic acid | Akrilik asit | B J |
| 57-11-4 | stearic acid | Stearik asit | B D J |
| 124-04-9 | adipic acid | Adipik asit | B J |
| 108-24-7 | acetic anhydride | Asetik anhidrit | B |
| 108-31-6 | maleic anhydride | Maleik anhidrit | B J |
| 79-20-9 | methyl acetate | Metil asetat | H |
| 141-78-6 | ethyl acetate | Etil asetat | H J |
| 123-86-4 | butyl acetate | Bütil asetat | J |
| 108-05-4 | vinyl acetate | Vinil asetat | A E |
| 60-29-7 | diethyl ether | Dietil eter | A I J |
| 115-10-6 | dimethyl ether | Dimetil eter | A |
| 1634-04-4 | tert-butyl methyl ether | Metil tersiyer bütil eter; MTBE | A E |
| 75-21-8 | oxirane | Etilen oksit | B G |
| 75-56-9 | propylene oxide | Propilen oksit | B |
| 75-01-4 | ethene, chloro- | Vinil klorür | B E |
| 75-09-2 | dichloromethane | Diklorometan; metilen klorür | E F I J |
| 67-66-3 | chloroform | Kloroform; triklorometan | A E F |
| 56-23-5 | carbon tetrachloride | Karbon tetraklorür | F G |
| 74-87-3 | chloromethane | Klorometan | E |
| 107-06-2 | 1,2-dichloroethane | 1,2-Dikloroetan | E F |
| 79-01-6 | trichloroethylene | Trikloroetilen | E F |
| 127-18-4 | tetrachloroethylene | Tetrakloroetilen; perkloroetilen | E G J |
| 75-05-8 | acetonitrile | Asetonitril | A G |
| 107-13-1 | acrylonitrile | Akrilonitril | B E |
| 68-12-2 | n,n-dimethylformamide | N,N-Dimetilformamid; dimetilformamid | A |
| 67-68-5 | dimethyl sulfoxide | Dimetil sülfoksit; DMSO | H |
| 872-50-4 | 1-methyl-2-pyrrolidinone | N-Metil-2-pirolidon | A |
| 74-89-5 | methylamine | Metilamin; monometilamin | H |
| 124-40-3 | dimethylamine | Dimetilamin | A G |
| 109-89-7 | diethylamine | Dietilamin | A |
| 121-44-8 | triethylamine | Trietilamin | A |
| 141-43-5 | ethanolamine | Monoetanolamin; 2-aminoetanol | A B J |
| 111-42-2 | diethanolamine | Dietanolamin | J |
| 102-71-6 | triethanolamine | Trietanolamin | J |
| 107-15-3 | ethylenediamine | Etilendiamin | B |
| 302-01-2 | hydrazine | Hidrazin | C G |
| 7664-41-7 | ammonia | Amonyak | A B C J |
| 124-38-9 | carbon dioxide | Karbondioksit; karbon dioksit | A B D |
| 630-08-0 | carbon monoxide | Karbon monoksit | B C G |
| 1333-74-0 | hydrogen | Hidrojen | C |
| 7782-44-7 | oxygen | Oksijen | C |
| 7727-37-9 | nitrogen | Azot; azot gazı | D |
| 7440-37-1 | argon | Argon | D |
| 7440-59-7 | helium | Helyum | D |
| 10028-15-6 | ozone | Ozon | H |
| 7782-50-5 | chlorine | Klor | A B |
| 7726-95-6 | bromine | Brom | A G |
| 7647-01-0 | hydrochloric acid | Hidrojen klorür; hidroklorik asit; tuz ruhu | A B I J |
| 10035-10-6 | hydrogen bromide | Hidrojen bromür | A |
| 74-90-8 | hydrogen cyanide | Hidrojen siyanür; hidrosiyanik asit | C G |
| 7783-06-4 | hydrogen sulfide | Hidrojen sülfür | H |
| 7446-09-5 | sulfur dioxide | Kükürt dioksit; sülfür dioksit | H J |
| 7446-11-9 | sulfur trioxide | Kükürt trioksit | H |
| 10102-43-9 | nitric oxide | Azot monoksit | A |
| 10102-44-0 | nitrogen dioxide | Azot dioksit | C |
| 7697-37-2 | nitric acid | Nitrik asit; kezzap | A C I J |
| 75-15-0 | carbon disulfide | Karbon disülfür | C |
| 75-44-5 | phosgene | Fosgen; karbonil klorür | A C |
| 7439-97-6 | mercury | Cıva; civa | E F |
| 7704-34-9 | sulfur | Kükürt; sülfür | B I J |
| 7664-93-9 | Sulfuric acid | Sülfürik asit | A B I J |
| 1310-73-2 | Sodium hydroxide | Sodyum hidroksit; kostik soda; kostik | B C I J |
| 1310-58-3 | Potassium hydroxide | Potasyum hidroksit; potas kostik; kostik potas | B I J |
| 471-34-1 | Calcium carbonate | Kalsiyum karbonat; kalsit | H J |
| 1305-62-0 | Calcium hydroxide | Kalsiyum hidroksit; sönmüş kireç | B H I |
| 7647-14-5 | Sodium chloride | Sodyum klorür | I J |
| 7447-40-7 | Potassium chloride | Potasyum klorür | I J |
| 12125-02-9 | Ammonium chloride | Amonyum klorür; nişadır | I J |
| 7757-79-1 | Potassium nitrate | Potasyum nitrat; güherçile | I J |
| 6484-52-2 | Ammonium nitrate | Amonyum nitrat | H |
| 7757-82-6 | Sodium sulfate | Sodyum sülfat | H J |
| 7783-20-2 | Ammonium sulfate | Amonyum sülfat | J |
| 497-19-8 | Sodium carbonate | Sodyum karbonat; soda külü | C I J |
| 144-55-8 | Sodium bicarbonate | Sodyum bikarbonat; karbonat | I J |
| 10043-52-4 | Calcium chloride | Kalsiyum klorür | H J |
