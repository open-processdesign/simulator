"""Published kinetics and provenance for the reaction library.

Every number stands as printed, in `published_units`; `kinetics_library` converts. The constant of a rate or of an adsorption
term at T is A exp(−Ea/RT) or K0 exp(−dH/RT), so a source that prints A exp(B/RT) is stored with Ea = −B. `ln_k` = a + b/T for
partial pressures in bar. A bound that the source does not give is None.
"""

from math import exp, log

_SOURCE = {
    "publisher": "MDPI (Energies)",
    "title": ("A Simple Pseudo-Homogeneous Reversible Kinetic Model for the "
              "Esterification of Different Fatty Acids with Methanol in the Presence of Amberlyst-15"),
    "year": 2018,
    "url": "https://www.mdpi.com/1996-1073/11/7/1843",
    "license": "CC BY 4.0",
    "attribution": "Mauro Banchero and Giuseppe Gozzelino",
    "location": "Table 1 (Amberlyst-15, lauric acid), sections 2.2–2.3 and figures 5, 7 and 8",
}
_CAS_SOURCE = {
    "publisher": "US EPA",
    "title": "Inert Ingredients ordered alphabetically by Chemical Name",
    "year": 2004,
    "url": "https://www.epa.gov/sites/default/files/2016-05/documents/alphacomplete.pdf",
    "license": "US government public domain",
    "attribution": "US Environmental Protection Agency",
    "location": "CAS column for fatty acids, their methyl esters, methyl alcohol and water",
}

KINETICS = ({
    "id": "lauric_acid_methanol_amberlyst_15",
    "components": {"143-07-7": "lauric acid", "67-56-1": "methanol",
                   "111-82-0": "methyl laurate", "7732-18-5": "water"},
    "stoichiometry": {"143-07-7": -1, "67-56-1": -1, "111-82-0": 1, "7732-18-5": 1},
    "phase": "liquid",
    "rate_law": "reversible_arrhenius_power_law",
    "basis": "concentration",
    "per": "catalyst_mass",
    "forward": {"orders": {"143-07-7": 1, "67-56-1": 1}, "A": 0.164, "Ea": 36.5e3},
    "reverse": {"orders": {"111-82-0": 1, "7732-18-5": 1}, "A": 0.134, "Ea": 36.6e3},
    "published_units": {"A": "m^6/(kmol s kg_cat)", "Ea": "kJ/kmol"},
    "validity": {"temperature": [343.15, 383.15], "pressure": None, "concentration": None},
    "conditions": "Dry hydrogen-form resin, 7 wt% of acid. The cited lauric acid profiles use a 1:1 feed.",
    "catalyst": "Amberlyst-15",
    "solvent": "No added solvent",
    "uncertainty": None,
    "source": _SOURCE,
    "cas_source": _CAS_SOURCE,
},)

# Table 1, Amberlyst-15 rows only. The four coefficients have the same units.
_ADDITIONAL_ESTERS = (
    ("myristic", "544-63-8", "124-10-7", 3.06, 44.0e3, 4.84, 43.9e3),
    ("palmitic", "57-10-3", "112-39-0", 4.22, 45.4e3, 7.93, 45.5e3),
    ("stearic", "57-11-4", "112-61-8", 20.0, 50.1e3, 41.1, 49.9e3),
)

KINETICS += tuple({
    **KINETICS[0],
    "id": f"{acid}_acid_methanol_amberlyst_15",
    "components": {acid_cas: f"{acid} acid", "67-56-1": "methanol",
                   ester_cas: f"methyl {acid.removesuffix('ic')}ate", "7732-18-5": "water"},
    "stoichiometry": {acid_cas: -1, "67-56-1": -1, ester_cas: 1, "7732-18-5": 1},
    "forward": {"orders": {acid_cas: 1, "67-56-1": 1}, "A": forward_a, "Ea": forward_ea},
    "reverse": {"orders": {ester_cas: 1, "7732-18-5": 1}, "A": reverse_a, "Ea": reverse_ea},
    "conditions": "Dry hydrogen-form resin, 7 wt% of acid. Figure 7 shows 1:1 feed profiles.",
    "source": {**_SOURCE, "location": f"Table 1 (Amberlyst-15, {acid} acid), sections 2.2–2.3 and figure 7"},
} for acid, acid_cas, ester_cas, forward_a, forward_ea, reverse_a, reverse_ea in _ADDITIONAL_ESTERS)

_CAS_CHEMICALS = {
    "publisher": "Caleb Bell and contributors",
    "title": "chemicals: identifier database",
    "year": 2024,
    "url": "https://github.com/CalebBell/chemicals",
    "license": "MIT",
    "attribution": "Caleb Bell and contributors",
    "location": "chemicals.identifiers",
}
_MDPI = {"license": "CC BY 4.0"}
_LN10 = log(10)

CO, CO2, H2, H2O, CH4, CH3OH, NH3, N2 = ("630-08-0", "124-38-9", "1333-74-0", "7732-18-5", "74-82-8", "67-56-1", "7664-41-7", "7727-37-9")
_NAMES = {CO: "carbon monoxide", CO2: "carbon dioxide", H2: "hydrogen", H2O: "water", CH4: "methane", CH3OH: "methanol", NH3: "ammonia", N2: "nitrogen"}


def _gas(key, stoichiometry, orders, A, Ea, unit, source, conditions, catalyst, temperature=None, pressure=None, equilibrium=None, adsorption=None, uncertainty=None):
    """A gas-phase law in partial pressures per mass of catalyst. The terms are (K0, unit, dH, orders)."""
    named = [*stoichiometry, *orders, *(c for term in (adsorption[0] if adsorption else ()) for c in term[3])]
    record = {
        "id": key,
        "components": {c: _NAMES[c] for c in dict.fromkeys(named)},
        "stoichiometry": stoichiometry,
        "phase": "gas",
        "rate_law": "langmuir_hinshelwood" if adsorption else "arrhenius_power_law",
        "basis": "partial_pressure",
        "per": "catalyst_mass",
        "forward": {"orders": orders, "A": A, "Ea": Ea},
        "published_units": {"A": unit, "Ea": "J/mol"},
        "validity": {"temperature": temperature, "pressure": pressure, "concentration": None},
        "conditions": conditions,
        "catalyst": catalyst,
        "solvent": None,
        "uncertainty": uncertainty,
        "source": source,
        "cas_source": _CAS_CHEMICALS,
    }
    if equilibrium:
        record["equilibrium"] = {"ln_k": equilibrium}
    if adsorption:
        terms, exponent = adsorption
        record["adsorption"] = {"terms": [{"K0": K0, "unit": u, "dH": dH, "orders": n} for K0, u, dH, n in terms], "exponent": exponent}
    return record


# Methanol from CO2, and the reverse shift beside it: the model of Vanden Bussche and Froment (1996). The two sets have the same
# pre-exponential factors; Mignard and Pritchard changed the energies to reach higher pressures. log10 K is printed for bar in the first
# source and for kPa in the second (3066/T − 14.592 = 3066/T − 10.592 − 4). The first prints 1 − K2 Q with log10 K2 = 2.029 − 2073/T, which
# has the sign turned round: this is the constant of the reverse shift itself, as the second source and the formation data say.
_METHANOL_K, _REVERSE_SHIFT_K = {"a": -10.592 * _LN10, "b": 3066 * _LN10}, {"a": 2.029 * _LN10, "b": -2073 * _LN10}
_MAKES_METHANOL, _REVERSE_SHIFT = {CO2: -1, H2: -3, CH3OH: 1, H2O: 1}, {CO2: -1, H2: -1, CO: 1, H2O: 1}
_ON_COPPER = {
    "vanden_bussche": ((1.07, -36696.0, "mol/(s kg_cat bar^2)"), (1.22e10, 94765.0, "mol/(s kg_cat bar)"), ((0.499, "bar^-0.5"), (6.62e-11, "bar^-1")), [453.15, 553.15], [15e5, 51e5], {
        **_MDPI, "publisher": "MDPI (Entropy)", "title": "Entropy Generation Rate Minimization for Methanol Synthesis via a CO2 Hydrogenation Reactor", "year": 2019,
        "url": "https://doi.org/10.3390/e21020174", "attribution": "Penglei Li, Lingen Chen, Shaojun Xia and Lei Zhang, after Vanden Bussche and Froment (1996)", "location": "Equations 3–8, Table 2 and section 2.2"}),
    "mignard": ((3.852e-4, -40000.0, "kmol/(h kg_cat kPa^2)"), (4.392e8, 98084.0, "kmol/(h kg_cat kPa)"), ((4.99e-2, "kPa^-0.5"), (6.62e-13, "kPa^-1")), None, [None, 75e5], {
        **_MDPI, "publisher": "MDPI (Membranes)", "title": "Membrane-Assisted Methanol Synthesis Processes and the Required Permselectivity", "year": 2021,
        "url": "https://doi.org/10.3390/membranes11080596", "attribution": "Homa Hamedi, Torsten Brinkmann and Sergey Shishatskiy, after Mignard and Pritchard (2008)", "location": "Equations 4–8, Table 1 and section 3"}),
}
for _who, (_methanol, _shift, (_hydrogen, _water), _T, _P, _source) in _ON_COPPER.items():
    _terms = ((3453.38, "1", 0.0, {H2O: 1, H2: -1}), (*_hydrogen, -17197.0, {H2: 0.5}), (*_water, -124119.0, {H2O: 1}))
    _note = "Methanol and carbon monoxide form side by side: give the reactor both reactions of this set."
    KINETICS += (
        _gas(f"methanol_from_carbon_dioxide_{_who}", _MAKES_METHANOL, {CO2: 1, H2: 1}, *_methanol, _source, _note, "Cu/ZnO/Al2O3", _T, _P, _METHANOL_K, (_terms, 3)),
        _gas(f"reverse_water_gas_shift_{_who}", _REVERSE_SHIFT, {CO2: 1}, *_shift, _source, _note, "Cu/ZnO/Al2O3", _T, _P, _REVERSE_SHIFT_K, (_terms, 1)),
    )

# Steam reforming after Xu and Froment (1989). Equation 9 prints 30.144 for the constant of reforming; equation 11 is its product with the
# shift constant of equation 10 and gives 26.078 + 4.036 = 30.114, which is used here.
_REFORMING = {**_MDPI, "publisher": "MDPI (Membranes)", "title": "Development of a Multichannel Membrane Reactor with a Solid Oxide Cell Design", "year": 2023,
              "url": "https://doi.org/10.3390/membranes13020120", "attribution": "Hong Huang, Ziyue Guo, Remzi Can Samsun and co-authors, after Xu and Froment (1989)", "location": "Equations 6–13, Tables 1 and 2",
              "note": "Equation 9 prints 30.144; equations 10 and 11 give 30.114, which is used."}
_ON_NICKEL = (((6.65e-4, "bar^-1", -38300.0, {CH4: 1}), (8.23e-5, "bar^-1", -70700.0, {CO: 1}), (6.12e-9, "bar^-1", -82900.0, {H2: 1}), (1.77e5, "1", 88700.0, {H2O: 1, H2: -1})), 2)
KINETICS += tuple(_gas(key, nu, orders, A, Ea, unit, _REFORMING, "Three reactions run side by side: give the reactor all three. The feed needs a little hydrogen.", "Ni/MgAl2O4", equilibrium=K, adsorption=_ON_NICKEL)
                  for key, nu, orders, A, Ea, unit, K in (
    ("methane_steam_reforming_nickel", {CH4: -1, H2O: -1, CO: 1, H2: 3}, {CH4: 1, H2O: 1, H2: -2.5}, 1.17e15, 240100.0, "mol bar^0.5/(s kg_cat)", {"a": 30.114, "b": -26830.0}),
    ("water_gas_shift_nickel", {CO: -1, H2O: -1, CO2: 1, H2: 1}, {CO: 1, H2O: 1, H2: -1}, 5.43e5, 67100.0, "mol/(s kg_cat bar)", {"a": -4.036, "b": 4400.0}),
    ("methane_to_carbon_dioxide_nickel", {CH4: -1, H2O: -2, CO2: 1, H2: 4}, {CH4: 1, H2O: 2, H2: -3.5}, 2.83e14, 243900.0, "mol bar^0.5/(s kg_cat)", {"a": 26.078, "b": -22430.0}),
))

KINETICS += (_gas(
    "ammonia_decomposition_ruthenium", {NH3: -1, N2: 0.5, H2: 1.5}, {NH3: 1.410, H2: -1.176}, 2.10e-3, 60500.0, "mol/(s g_cat Pa^0.234)",
    {**_MDPI, "publisher": "MDPI (Membranes)", "title": "Combined Reaction System for NH3 Decomposition and CO2 Methanation Using Hydrogen Permeable Membrane Reactor in 1D Model Analysis", "year": 2024,
     "url": "https://doi.org/10.3390/membranes14120273", "attribution": "Putri Permatasari, Haruka Goto, Manabu Miyamoto and co-authors", "location": "Equation 1, section 3.1 and Table 1"},
    "Temkin–Pyzhev form without the reverse reaction, measured at 1 atm. The orders come from earlier studies. The feed needs a little hydrogen.",
    "Ru/Ba/γ-Al2O3", [623.15, 723.15], [101325.0, 101325.0]),)


def _liquid(key, components, orders_back, A, Ea, unit, **more):
    """a + b → c + d in a liquid, of second order, with the rate per volume."""
    a, b, c, d = components
    record = {"id": key, "components": components, "stoichiometry": {a: -1, b: -1, c: 1, d: 1}, "phase": "liquid", "basis": "concentration", "per": "volume",
              "rate_law": "reversible_arrhenius_power_law" if orders_back else "arrhenius_power_law", "forward": {"orders": {a: 1, b: 1}, "A": A, "Ea": Ea},
              "published_units": {"A": unit, "Ea": "J/mol"}, "cas_source": _CAS_CHEMICALS, **more}
    if orders_back:
        record["reverse"] = {"orders": {c: 1, d: 1}, "A": orders_back, "Ea": Ea}
    return record


KINETICS += (
    _liquid("ethyl_acetate_sodium_hydrogen_sulfate", {"64-17-5": "ethanol", "64-19-7": "acetic acid", "141-78-6": "ethyl acetate", H2O: "water"}, 0.17, 0.68, 45280.0, "m^3/(mol s)",
            validity={"temperature": None, "pressure": None, "concentration": None}, conditions="Liquid with 2 % of sodium hydrogen sulfate as the catalyst; the constants hold for this amount.",
            catalyst="NaHSO4", solvent=None, uncertainty=None,
            source={**_MDPI, "publisher": "MDPI (Entropy)", "title": "Dynamic Model for a Uniform Microwave-Assisted Continuous Flow Process of Ethyl Acetate Production", "year": 2018,
                    "url": "https://doi.org/10.3390/e20040241", "attribution": "Yuanyuan Wu, Tao Hong, Zhengming Tang and Chun Zhang", "location": "Equations 8–10"}),
    # The source prints k at 298 K and Ea; A follows from them and returns its k at 308 K, 10.643, within 0.1 %.
    _liquid("ethyl_acetate_saponification", {"141-78-6": "ethyl acetate", "1310-73-2": "sodium hydroxide", "127-09-3": "sodium acetate", "64-17-5": "ethanol"}, None,
            6.864 * exp(33480.0 / (8.314462618 * 298.0)), 33480.0, "dm^3/(mol min)",
            validity={"temperature": [298.0, 308.0], "pressure": None, "concentration": [19.6, 49.0]}, conditions="Water with 0.02 to 0.05 mol/dm³ of both reactants. A follows from k = 6.864 dm³/(mol min) at 298 K and Ea.",
            catalyst=None, solvent="Water", uncertainty="1 to 3 % from literature values, as the source reports",
            source={"publisher": "Hindawi (Journal of Automated Methods and Management in Chemistry)", "title": "Virtual Instrument for Determining Rate Constant of Second-Order Reaction by pX Based on LabVIEW 8.0", "year": 2009,
                    "url": "https://doi.org/10.1155/2009/849704", "license": "CC BY 3.0", "attribution": "Hu Meng, Jiang-Yuan Li and Yong-Huai Tang", "location": "Table of rate constants at 298 and 308 K"}),
)
