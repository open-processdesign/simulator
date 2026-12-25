"""Selected SI property points from U.S. government technical reports.

The equations of the NIST pages, reports and papers are evaluated here at round temperatures inside the range they
were fitted to, so that a reader sees points, and `material_properties` treats every record alike (D801).
"""

from math import exp, log10

_NBS = {
    "publisher": "National Bureau of Standards",
    "year": 1984,
    "licence": "U.S. government work (public domain in the U.S.)",
    "attribution": "J. G. Hust and A. B. Lankford",
}
_STAINLESS = {
    **_NBS,
    "title": "Update of Thermal Conductivity and Electrical Resistivity of Electrolytic Iron, Tungsten, and Stainless Steel (SP 260-90)",
    "url": "https://www.nist.gov/system/files/documents/2016/10/06/SP260-90.PDF#page=69",
    "location": "Table 4.3, p. 56",
}
_TYPE_304 = {
    **_NBS,
    "title": "Thermal Conductivity and Electrical Resistivity of a Sample of AISI Type 304 Stainless Steel (NBS Report 9869)",
    "year": 1968,
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/RPT/nbsreport9869.pdf#page=16",
    "attribution": "D. R. Flynn",
    "location": "p. 12",
}
_TYPE_316 = {
    **_NBS,
    "title": "Thermal Conductivity of a Sample of Type 316 Stainless Steel (NBS Report 7818)",
    "year": 1963,
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/RPT/nbsreport7818.pdf#page=9",
    "attribution": "T. W. Watson and H. E. Robinson",
    "location": "Table 2, p. 5",
}
_SPECIFIC_HEAT_316 = {
    **_NBS,
    "title": "Enthalpy and Specific Heat of Nine Corrosion-Resistant Alloys at High Temperatures (J. Res. NBS 65C, 65)",
    "year": 1961,
    "url": "https://nvlpubs.nist.gov/nistpubs/jres/65C/jresv65Cn1p65_A1b.pdf",
    "attribution": "Thomas B. Douglas and Andrew C. Victor",
    "location": "Equation 8 and Table 5",
}
_METALS = {
    **_NBS,
    "title": "Thermal Conductivity of Aluminum, Copper, Iron, and Tungsten for Temperatures from 1 K to the Melting Point (NBSIR 84-3007)",
    "url": "https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nbsir84-3007.pdf",
}
_STEEL_IN_FIRE = {
    "publisher": "NIST",
    "year": 2011,
    "licence": "U.S. government work (public domain in the U.S.)",
    "attribution": "William E. Luecke, Stephen W. Banovic and J. David McColskey",
    "title": "High-Temperature Tensile Constitutive Data and Models for Structural Steels in Fire (NIST TN 1714)",
    "url": "https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.1714.pdf",
}


def _cryogenic(title: str, page: str) -> dict:
    return {
        "publisher": "NIST",
        "year": 2018,
        "licence": "U.S. government work (public domain in the U.S.)",
        "attribution": "NIST, Material Measurement Laboratory",
        "title": f"Cryogenic Material Properties: {title}",
        "url": f"https://trc.nist.gov/cryogenics/materials/{page}",
        "location": "Curve fit equations and coefficients",
    }


_NIST_304 = _cryogenic("304 Stainless", "304Stainless/304Stainless_rev.htm")
_NIST_316 = _cryogenic("316 Stainless", "316Stainless/316Stainless_rev.htm")
_NIST_9NI = _cryogenic("Nickel Steel (Fe-9.0 Ni)", "NickelSteel/NickelSteel_Fe9.0Ni)_rev.htm")
_NIST_6061 = _cryogenic("6061-T6 Aluminum", "6061%20Aluminum/6061_T6Aluminum_rev.htm")
_NIST_5083 = _cryogenic("5083 Aluminum", "5083%20Aluminum/5083Aluminum_rev.htm")
_NIST_718 = _cryogenic("Inconel 718", "Iconel%20718/Inconel718_rev.htm")
_NIST_TI64 = _cryogenic("Ti 6Al 4V", "Ti6Al4V/Ti6Al4V_rev.htm")
_CELSIUS_OFFSET = 273.15
_CONDUCTIVITY = "thermal_conductivity"
_SPECIFIC_HEAT = "specific_heat"
_MODULUS = "elastic_modulus"
_EXPANSION = "thermal_expansion"
_YIELD_RATIO = "yield_strength_ratio"
_FIT = "Curve fit to published measurements"
_FROM_293 = "Mean coefficient between this temperature and 293 K, curve fit"


def _powers_of_log(top: int, *coefficients: float) -> tuple[tuple[float, float], ...]:
    """log10 y = a + b·log10 T + c·(log10 T)² + …, from 60 K up to the end of the fit."""
    return tuple((T, 10 ** sum(a * log10(T) ** n for n, a in enumerate(coefficients))) for T in range(60, top + 1, 20))


def _modulus(top: int, *coefficients: float) -> tuple[tuple[float, float], ...]:
    """E = a + bT + cT² + dT³ + eT⁴ in GPa, returned in Pa."""
    return tuple((T, 1e9 * sum(a * T**n for n, a in enumerate(coefficients))) for T in (*range(60, 281, 20), top))


def _expansion(*coefficients: float) -> tuple[tuple[float, float], ...]:
    """10⁵·(L − L293)/L293 = a + bT + cT² + dT³ + eT⁴, returned as a mean coefficient (L/L293 − 1)/(T − 293 K)."""
    return tuple((T, 1e-5 * sum(a * T**n for n, a in enumerate(coefficients)) / (T - 293)) for T in range(60, 241, 20))



# Material, property, SI unit, conditions, source, (temperature in K, value).
PROPERTIES = (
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
    # cp = 0.12754 + 3.024e-5·t − 4.81/(t + 273.15) in cal/(g °C), t in °C; 1 cal = 4.184 J.
    ("stainless_steel_316", _SPECIFIC_HEAT, "J/(kg K)", "Ingot sample as received, drop calorimeter", _SPECIFIC_HEAT_316,
     tuple((t + _CELSIUS_OFFSET, 4184 * (0.12754 + 3.024e-5 * t - 4.81 / (t + _CELSIUS_OFFSET)))
           for t in (0, 25, 50, 100, 200, 300, 400, 500, 600, 700, 800, 900))),
    ("copper", _CONDUCTIVITY, "W/(m K)", "Annealed, residual resistivity ratio 100", {**_METALS, "location": "Table 2.4.1"},
     ((200, 407), (250, 401), (300, 397), (400, 391), (500, 385), (600, 379), (700, 372), (800, 365), (900, 359),
      (1000, 352), (1100, 347), (1200, 341), (1300, 337))),
    ("aluminum", _CONDUCTIVITY, "W/(m K)", "Annealed, residual resistivity ratio 100", {**_METALS, "location": "Table 3.4.1"},
     ((200, 234), (250, 233), (300, 234), (400, 237), (500, 235), (600, 230))),
    # A later NIST model (TN 1907) gives 5 % less at 400 °C and a third less at 700 °C: no values above 400 °C.
    ("structural_steel", _MODULUS, "Pa", "Generic structural steel", {**_STEEL_IN_FIRE, "location": "Equation 6 and Table 3"},
     tuple((t + _CELSIUS_OFFSET, 1e9 * (206.0 - 4.326e-2 * t - 3.502e-5 * t**2 - 6.592e-8 * t**3)) for t in range(0, 401, 50))),
    ("structural_steel", _YIELD_RATIO, "1", "Generic structural steel, part of the yield strength at 20 °C that is left; residual standard deviation 0.08",
     {**_STEEL_IN_FIRE, "location": "Equation 1 and Table 3"},
     tuple((t + _CELSIUS_OFFSET, exp(-0.5 * ((t - 20) / 590) ** 5.708 - 0.5 * (t - 20) / 919)) for t in range(300, 751, 50))),
    ("stainless_steel_304", _CONDUCTIVITY, "W/(m K)", _FIT, _NIST_304,
     _powers_of_log(300, -1.4087, 1.3982, 0.2543, -0.6260, 0.2334, 0.4256, -0.4658, 0.1650, -0.0199)),
    ("stainless_steel_304", _SPECIFIC_HEAT, "J/(kg K)", _FIT, _NIST_304,
     _powers_of_log(300, 22.0061, -127.5528, 303.647, -381.0098, 274.0328, -112.9212, 24.7593, -2.239153)),
    ("stainless_steel_304", _MODULUS, "Pa", _FIT, _NIST_304,
     _modulus(293, 2.100593e2, 1.534883e-1, -1.617390e-3, 5.117060e-6, -6.154600e-9)),
    ("stainless_steel_304", _EXPANSION, "1/K", _FROM_293, _NIST_304,
     _expansion(-2.9554e2, -3.9811e-1, 9.2683e-3, -2.0261e-5, 1.7127e-8)),
    ("stainless_steel_316", _SPECIFIC_HEAT, "J/(kg K)", _FIT, _NIST_316,
     _powers_of_log(300, -1879.464, 3643.198, 76.70125, -6176.028, 7437.6247, -4305.7217, 1382.4627, -237.22704, 17.05262)),
    ("stainless_steel_316", _MODULUS, "Pa", _FIT, _NIST_316,
     _modulus(294, 2.079488e2, 7.394241e-2, -9.627200e-4, 2.845560e-6, -3.240800e-9)),
    ("nickel_steel_9", _CONDUCTIVITY, "W/(m K)", _FIT, _NIST_9NI,
     _powers_of_log(300, -0.0712785, -3.48735, 10.6547, -12.9153, 8.89066, -3.51482, 0.743643, -0.0657884)),
    ("nickel_steel_9", _SPECIFIC_HEAT, "J/(kg K)", _FIT, _NIST_9NI,
     _powers_of_log(300, 15503.108, -37280.377, 26788.417, 7010.0877, -22731.651, 15386.526, -5175.7968, 896.97274, -64.055866)),
    ("nickel_steel_9", _MODULUS, "Pa", _FIT, _NIST_9NI,
     _modulus(298, 2.05335e2, 1.74835e-2, -3.65760e-4, 8.71545e-7, -7.78130e-10)),
    ("nickel_steel_9", _EXPANSION, "1/K", _FROM_293, _NIST_9NI, _expansion(-2.104e2, -5.699e-2, 5.072e-3, -1.381e-5, 1.897e-8)),
    ("aluminum_6061_t6", _CONDUCTIVITY, "W/(m K)", _FIT, _NIST_6061,
     _powers_of_log(300, 0.07918, 1.0957, -0.07277, 0.08084, 0.02803, -0.09464, 0.04179, -0.00571)),
    ("aluminum_6061_t6", _SPECIFIC_HEAT, "J/(kg K)", _FIT, _NIST_6061,
     _powers_of_log(300, 46.6467, -314.292, 866.662, -1298.3, 1162.27, -637.795, 210.351, -38.3094, 2.96344)),
    ("aluminum_6061_t6", _MODULUS, "Pa", _FIT, _NIST_6061,
     _modulus(295, 7.771221e1, 1.030646e-2, -2.924100e-4, 8.993600e-7, -1.070900e-9)),
    ("aluminum_6061_t6", _EXPANSION, "1/K", _FROM_293, _NIST_6061, _expansion(-4.1277e2, -3.0389e-1, 8.7696e-3, -9.9821e-6)),
    ("aluminum_5083", _CONDUCTIVITY, "W/(m K)", _FIT, _NIST_5083,
     _powers_of_log(300, -0.90933, 5.751, -11.112, 13.612, -9.3977, 3.6873, -0.77295, 0.067336)),
    ("aluminum_5083", _MODULUS, "Pa", _FIT, _NIST_5083,
     _modulus(295, 8.083212e1, 1.061708e-2, -3.016100e-4, 7.561340e-7, -6.994800e-10)),
    ("inconel_718", _CONDUCTIVITY, "W/(m K)", _FIT, _NIST_718,
     _powers_of_log(260, -8.28921, 39.4470, -83.4353, 98.1690, -67.2088, 26.7082, -5.7205, 0.51115)),
    ("inconel_718", _EXPANSION, "1/K", _FROM_293, _NIST_718, _expansion(-2.368e2, -2.120e-1, 5.497e-3, -6.882e-6)),
    ("titanium_6al_4v", _CONDUCTIVITY, "W/(m K)", _FIT, _NIST_TI64,
     _powers_of_log(300, -5107.8774, 19240.422, -30789.064, 27134.756, -14226.379, 4438.2154, -763.07767, 55.796592)),
    ("titanium_6al_4v", _EXPANSION, "1/K", _FROM_293, _NIST_TI64, _expansion(-1.711e2, -2.140e-1, 4.807e-3, -7.111e-6)),
)
