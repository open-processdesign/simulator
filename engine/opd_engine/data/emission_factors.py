"""Energy-based emission factors transcribed from the tables cited below.

EPA Table 1 gives standing defaults without a single observation year. Its
2025 edition is the lookup year for those factors. Both grid sources have a
2023 data year. UK Table 9 includes net imports and reports weighted totals.
"""

_EPA = {
    "publisher": "U.S. Environmental Protection Agency",
    "title": "Emission Factors for Greenhouse Gas Inventories",
    "edition": "January 15, 2025",
    "url": "https://www.epa.gov/system/files/documents/2025-01/ghg-emission-factors-hub-2025.pdf",
    "licence": "U.S. public domain (17 U.S.C. § 105)",
    "attribution": "U.S. EPA, GHG Emission Factors Hub, January 2025.",
}
_COMBUSTION = {**_EPA, "table": 1, "page": 1}
_US_GRID = {**_EPA, "table": 6, "page": 3, "dataset": "eGRID2023 (January 2025 release)"}
_UK_GRID = {
    "publisher": "Department for Energy Security and Net Zero",
    "title": "2025 Government greenhouse gas conversion factors for company reporting: Methodology paper",
    "edition": "2025",
    "url": "https://assets.publishing.service.gov.uk/media/6846b0870392ed9b784c0187/2025-GHG-CF-methodology-paper.pdf#page=34",
    "licence": "Open Government Licence v3.0",
    "licence_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/",
    "attribution": "Contains public sector information licensed under the Open Government Licence v3.0.",
    "table": 9,
    "page": 34,
    "gwp_reference": "IPCC Fifth Assessment Report (AR5), 100-year GWP, as stated in methodology § 1.7.",
}

# Fuel ID, kg CO2/mmBtu, g CH4/mmBtu, g N2O/mmBtu, all on an HHV basis.
_FUELS = (
    ("natural_gas", 53.06, 1.0, 0.10),
    ("propane", 62.87, 3.0, 0.60),
    ("lpg", 61.71, 3.0, 0.60),
    ("distillate_fuel_oil_no_1", 73.25, 3.0, 0.60),
    ("distillate_fuel_oil_no_2", 73.96, 3.0, 0.60),
    ("distillate_fuel_oil_no_4", 75.04, 3.0, 0.60),
    ("residual_fuel_oil_no_5", 72.93, 3.0, 0.60),
    ("residual_fuel_oil_no_6", 75.10, 3.0, 0.60),
    ("anthracite", 103.69, 11, 1.6),
    ("bituminous_coal", 93.28, 11, 1.6),
    ("sub_bituminous_coal", 97.17, 11, 1.6),
    ("lignite", 97.72, 11, 1.6),
    ("mixed_industrial_coal", 94.67, 11, 1.6),
)

# eGRID region (US is national), lb CO2/MWh, lb CH4/MWh, lb N2O/MWh.
_GRID = (
    ("AKGD", 899.0, 0.086, 0.012),
    ("AKMS", 519.4, 0.026, 0.004),
    ("AZNM", 740.8, 0.041, 0.006),
    ("CAMX", 436.7, 0.025, 0.003),
    ("ERCT", 738.0, 0.043, 0.006),
    ("FRCC", 801.9, 0.042, 0.005),
    ("HIMS", 1122.1, 0.146, 0.022),
    ("HIOA", 1489.4, 0.134, 0.021),
    ("MROE", 1402.0, 0.116, 0.017),
    ("MROW", 920.0, 0.097, 0.014),
    ("NEWE", 537.2, 0.063, 0.008),
    ("NWPP", 631.7, 0.054, 0.008),
    ("NYCW", 974.7, 0.025, 0.003),
    ("NYLI", 1180.7, 0.140, 0.018),
    ("NYUP", 241.0, 0.011, 0.001),
    ("PRMS", 1543.0, 0.077, 0.012),
    ("RFCE", 594.7, 0.036, 0.005),
    ("RFCM", 962.1, 0.082, 0.011),
    ("RFCW", 911.3, 0.071, 0.010),
    ("RMPA", 1036.0, 0.090, 0.013),
    ("SPNO", 861.9, 0.087, 0.012),
    ("SPSO", 891.1, 0.055, 0.008),
    ("SRMV", 739.4, 0.032, 0.004),
    ("SRMW", 1238.3, 0.132, 0.019),
    ("SRSO", 840.9, 0.055, 0.008),
    ("SRTV", 895.7, 0.079, 0.011),
    ("SRVC", 590.2, 0.045, 0.006),
    ("US", 771.5, 0.057, 0.008),
)

GASES = ("CO2", "CH4", "N2O")
FACTORS = (
    *(
        dict(region="US", year=2025, activity=activity, gas=gas, value=value,
             unit=unit, boundary="scope_1_combustion", heating_value_basis="HHV",
             source=_COMBUSTION)
        for activity, *values in _FUELS
        for gas, value, unit in zip(GASES, values, ("kg/mmBtu", "g/mmBtu", "g/mmBtu"))
    ),
    *(
        dict(region=region, year=2023, activity="electricity", gas=gas, value=value,
             unit="lb/MWh", boundary="generation", heating_value_basis=None,
             source=_US_GRID)
        for region, *values in _GRID
        for gas, value in zip(GASES, values)
    ),
    *(
        dict(region="UK", year=2023, activity="electricity", gas="CO2e", value=value,
             unit="kgCO2e/kWh", boundary=boundary, heating_value_basis=None,
             source=_UK_GRID)
        for boundary, value in (("generation", 0.17700), ("transmission_losses", 0.01853))
    ),
)
