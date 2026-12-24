"""Selected SI property points from U.S. government technical reports."""

_STEEL = {
    "publisher": "National Institute of Standards and Technology",
    "title": "Physical Properties of Structural Steels (NCSTAR 1-3E)",
    "year": 2005,
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/NCSTAR/ncstar1-3e.pdf",
    "licence": "U.S. government work (public domain in the U.S.)",
    "attribution": "Stephen W. Banovic, Christopher N. McCowan and William E. Luecke",
}
_STRENGTH = {
    **_STEEL,
    "title": "Mechanical Properties of Structural Steel (NCSTAR 1-3D)",
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/NCSTAR/ncstar1-3d.pdf",
    "attribution": "William E. Luecke et al.",
    "location": "Table 6-6, p. 142",
}
_TRANSPORT = {
    "publisher": "National Bureau of Standards",
    "title": "Thermal Conductivity of Aluminum, Copper, Iron, and Tungsten for Temperatures from 1 K to the Melting Point (NBSIR 84-3007)",
    "year": 1984,
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir84-3007.pdf",
    "licence": "U.S. government work (public domain in the U.S.)",
    "attribution": "J. G. Hust and A. B. Lankford",
}
_STAINLESS = {
    **_TRANSPORT,
    "title": "Update of Thermal Conductivity and Electrical Resistivity of Electrolytic Iron, Tungsten, and Stainless Steel (SP 260-90)",
    "url": "https://www.nist.gov/system/files/documents/2016/10/06/SP260-90.PDF#page=69",
    "location": "Table 4.3, p. 56",
}
_TYPE_304 = {
    **_TRANSPORT,
    "title": "Thermal Conductivity and Electrical Resistivity of a Sample of AISI Type 304 Stainless Steel (NBS Report 9869)",
    "year": 1968,
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/RPT/nbsreport9869.pdf#page=16",
    "attribution": "D. R. Flynn",
    "location": "p. 12",
}
_TYPE_316 = {
    **_TRANSPORT,
    "title": "Thermal Conductivity of a Sample of Type 316 Stainless Steel (NBS Report 7818)",
    "year": 1963,
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/RPT/nbsreport7818.pdf#page=9",
    "attribution": "T. W. Watson and H. E. Robinson",
    "location": "Table 2, p. 5",
}
_CRYOGENIC = {
    "publisher": "NASA",
    "title": "Strain-Cycling Fatigue Behavior of Ten Structural Metals Tested in Liquid Helium (4 K), in Liquid Nitrogen (78 K), and in Ambient Air (300 K) (NASA TN D-7532)",
    "year": 1974,
    "url": "https://ntrs.nasa.gov/citations/19740008106",
    "licence": "U.S. government work (public domain in the U.S.)",
    "attribution": "Alfred J. Nachtigall",
    "location": "Tables II and III, pp. 15–16",
}

# Exact definitions: K = degrees Celsius + 273.15; 1 ksi = 1000 lbf/in².
_CELSIUS_OFFSET = 273.15
_KSI = 1000 * 0.45359237 * 9.80665 / 0.0254**2
_CONDUCTIVITY = "thermal_conductivity"

# Material, property, SI unit, conditions, source, (temperature in K, value).
PROPERTIES = (
    ("structural_steel", "thermal_expansion", "1/K",
     "Mean linear expansion coefficient relative to 20 °C, NIST structural steel model",
     {**_STEEL, "location": "Table 7-1, p. 115"},
     tuple((t + _CELSIUS_OFFSET, value) for t, value in
           ((25, 7.79e-6), (50, 8.01e-6), (75, 8.24e-6), (100, 8.45e-6),
            (125, 8.67e-6), (150, 8.88e-6), (175, 9.09e-6), (200, 9.29e-6),
            (225, 9.49e-6), (250, 9.68e-6), (275, 9.87e-6), (300, 1.01e-5),
            (325, 1.02e-5), (350, 1.04e-5), (375, 1.06e-5), (400, 1.08e-5),
            (425, 1.09e-5), (450, 1.11e-5), (475, 1.13e-5), (500, 1.14e-5),
            (525, 1.16e-5), (550, 1.17e-5), (575, 1.19e-5), (600, 1.20e-5),
            (625, 1.21e-5), (650, 1.23e-5), (675, 1.24e-5), (700, 1.25e-5)))),
    ("low_alloy_steel_a242", "yield_strength", "Pa",
     "Recovered Laclede truss steel, static value corrected to zero strain rate", _STRENGTH,
     ((20 + _CELSIUS_OFFSET, 59 * _KSI),)),
    ("low_alloy_steel_a242", "tensile_strength", "Pa",
     "Recovered Laclede truss steel, static value corrected to zero strain rate", _STRENGTH,
     ((20 + _CELSIUS_OFFSET, 77.8 * _KSI),)),
    ("stainless_steel_srm_735", _CONDUCTIVITY, "W/(m K)", "NBS austenitic stainless steel reference material",
     _STAINLESS, ((200, 12.20), (250, 13.31), (300, 14.32), (400, 16.16), (500, 17.78), (600, 19.23))),
    ("stainless_steel_304", _CONDUCTIVITY, "W/(m K)", "Plate specimen, heat treatment unreported", _TYPE_304,
     tuple((t + _CELSIUS_OFFSET, k) for t, k in
           ((-20, 13.9), (0, 14.3), (20, 14.8), (40, 15.2), (60, 15.7), (80, 16.2), (100, 16.7),
            (120, 17.1), (140, 17.7), (150, 17.9)))),
    ("stainless_steel_316", _CONDUCTIVITY, "W/(m K)", "Fully annealed bar specimen", _TYPE_316,
     tuple((t + _CELSIUS_OFFSET, k * 100) for t, k in
           ((90, 0.149), (130, 0.155), (170, 0.162), (210, 0.168), (250, 0.174), (290, 0.181),
            (330, 0.187), (370, 0.193), (410, 0.199), (450, 0.205), (490, 0.211), (530, 0.218),
            (570, 0.224), (610, 0.230), (650, 0.236), (690, 0.243), (730, 0.249), (770, 0.256),
            (810, 0.262), (850, 0.269)))),
    ("stainless_steel_316", "specific_heat", "J/(kg K)", "Smoothed NBS drop-calorimetry data",
     {**_TRANSPORT, "title": "Enthalpy and Specific Heat of Nine Corrosion-Resistant Alloys at High Temperatures",
      "year": 1961, "url": "https://nvlpubs.nist.gov/nistpubs/jres/65C/jresv65Cn1p65_A1b.pdf",
      "attribution": "Thomas B. Douglas and Andrew C. Victor", "location": "Table 5"},
     tuple((t + _CELSIUS_OFFSET, cp * 4184) for t, cp in
           ((0, .110), (25, .1122), (50, .1142), (100, .1177), (200, .1234), (300, .1282),
            (400, .1325), (500, .1364), (600, .1402), (700, .1438), (800, .1472), (900, .151)))),
    ("copper_rrr_100", _CONDUCTIVITY, "W/(m K)", "Residual resistivity ratio (RRR) 100",
     {**_TRANSPORT, "location": "Table 2.4.1, p. 28"},
     ((200, 407), (250, 401), (300, 397), (400, 391), (500, 385), (600, 379))),
    ("aluminum_rrr_100", _CONDUCTIVITY, "W/(m K)", "Annealed aluminum, residual resistivity ratio (RRR) 100",
     {**_TRANSPORT, "location": "Table 3.4.1, p. 97"},
     ((200, 234), (250, 233), (300, 234), (400, 237), (500, 235), (600, 230))),
    ("copper_iacs", "density", "kg/m3", "Density adopted for copper of 100% IACS conductivity",
     {**_TRANSPORT, "title": "Thermocouple Materials (NBS Monograph 40)", "year": 1962,
      "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/MONO/nbsmonograph40.pdf#page=34",
      "attribution": "F. R. Caldwell", "location": "p. 28"},
     ((20 + _CELSIUS_OFFSET, 8.89 * 1000),)),
    ("copper_nbs_calorimetry", "specific_heat", "J/(kg K)", "Copper specimen from NBS calorimetry",
     {**_TRANSPORT, "publisher": "Bureau of Standards", "title": "Copper (Circular 73, second edition)", "year": 1922,
      "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/circ/nbscircular73e2.pdf#page=36",
      "attribution": "U.S. Bureau of Standards", "location": "p. 28, section (d)"},
     # Linear equation sampled at its endpoints. NIST SP 811 B.9 gives 4.18190 J per cal20.
     tuple((t + _CELSIUS_OFFSET, (0.0917 + 0.000048 * (t - 25)) * 4181.90) for t in (0, 50))),
)

# Table III temperatures are liquid helium, liquid nitrogen and ambient air respectively.
PROPERTIES += tuple(
    (material, prop, "Pa", conditions, _CRYOGENIC,
     tuple((t, v * scale) for t, v in zip((4, 78, 300), values)))
    for material, conditions, columns in (
        ("inconel_718", "Solution annealed and aged",
         ((1848.5, 1514.8, 1304.0), (1572.1, 1285.2, 1110.1), (210.9, 212.3, 204.1))),
        ("titanium_ti6al4v", "Vacuum annealed",
         ((1861.6, 1572.0, 1008.7), (1789.2, 1517.5, 951.5), (119.6, 118.2, 109.2))),
    )
    for (prop, scale), values in zip(
        (("tensile_strength", 1e6), ("yield_strength", 1e6), ("elastic_modulus", 1e9)), columns
    )
)

_SALT_IMMERSION = {
    **_TRANSPORT,
    "title": "Corrosion Rates of Ferrous Alloys (Fe-Cr and Fe-Cr-Si) Measured by Polarization Technique",
    "year": 1962,
    "url": "https://nvlpubs.nist.gov/nistpubs/jres/66c/jresv66cn3p245_a1b.pdf#page=4",
    "attribution": "W. J. Schwerdtfeger",
    "location": "Table 2, pp. 247–248",
}
_DURATION = 65 * 86400
_AREA = 0.3048**2 / 6

# Table 2 actual mass loss (mg), averaged over the total exposed area and duration.
CORROSION = tuple(
    {"material": f"fe_cr_{specimen.lower()}", "specimen": specimen, "chromium_mass_fraction": chromium / 100,
     "medium": "aqueous_sodium_chloride", "concentration_mass_fraction": 0.03,
     "conditions": "Complete immersion in an open vat of city water with added sodium chloride",
     "temperature": 20 + _CELSIUS_OFFSET,
     "temperature_range": [(t - 32) * 5 / 9 + _CELSIUS_OFFSET for t in (64, 72)],
     "duration": _DURATION, "duration_range": [_DURATION, _DURATION],
     "rate": mass * 1e-6 / (_AREA * _DURATION), "unit": "kg/(m2 s)", "source": _SALT_IMMERSION}
    for specimen, chromium, mass in (
        ("1A", 0, 1630), ("2A", 0.6, 1555), ("3A", 1.6, 1500), ("4A", 2.0, 1685),
        ("5A", 4.1, 1580), ("6A", 6.8, 1470), ("7A", 9.0, 1800), ("8A", 11.4, 2025),
        ("9A", 14.3, 510), ("10A", 18.3, 255),
    )
)
