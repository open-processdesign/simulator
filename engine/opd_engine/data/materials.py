"""Selected SI property points from U.S. government technical reports."""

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
_CELSIUS_OFFSET = 273.15
_CONDUCTIVITY = "thermal_conductivity"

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
)
