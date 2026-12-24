"""Published kinetics and provenance for the reaction library."""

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
