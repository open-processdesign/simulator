"""Aqueous salt solubility from USGS Journal of Research 6(6), p. 703, Table 1.

Rows are temperature in degrees Celsius and experimental mass percent of
anhydrous salt in solution. Equal temperatures are replicates.
"""

SOURCE = {
    "publisher": "U.S. Geological Survey",
    "title": "Solubility of Highly Soluble Salts in Aqueous Media - Part 1, "
             "NaCl, KCl, CaCl2, Na2SO4, and K2SO4 Solubilities to 100 degrees C",
    "year": 1978,
    "url": "https://pubs.usgs.gov/journal/1978/vol6issue6/report.pdf#page=11",
    "license": "Public domain in the United States (U.S. government work)",
    "attribution": "Robert W. Potter II and Michael A. Clynne",
    "table": "Table 1, p. 703",
}
SOLUTE = {"name": "sodium chloride", "cas": "7647-14-5", "molar_mass_kg_mol": 0.05844,
          "source_url": "https://pubchem.ncbi.nlm.nih.gov/compound/5234"}
SOLVENT = {"name": "water", "cas": "7732-18-5", "molar_mass_kg_mol": 0.018015,
           "source_url": "https://pubchem.ncbi.nlm.nih.gov/compound/962"}
MEASUREMENTS = (
    (17.62, 26.18, "halite"),
    (28.64, 26.34, "halite"),
    (28.64, 26.36, "halite"),
    (28.77, 26.40, "halite"),
    (28.86, 26.40, "halite"),
)


# Table 1 experimental columns, grouped by anhydrous solute and solid phase.
SOLUTES = {
    SOLUTE["cas"]: (SOLUTE, MEASUREMENTS),
}
for cas, name, mass, cid, phases in (
    ("7447-40-7", "potassium chloride", 0.07455, 4873, {
        "sylvite": ((25.42, 26.40), (29.78, 26.96), (29.79, 26.96), (29.88, 26.99), (30.06, 27.03),
                    (39.94, 28.50), (40.98, 28.61), (50.49, 30.00), (61.28, 31.40), (72.44, 32.71), (83.18, 33.91)),
    }),
    ("7778-80-5", "potassium sulfate", 0.17426, 24507, {
        "K2SO4": ((25.84, 10.76), (40.86, 12.88), (53.02, 14.44), (67.49, 16.10), (80.74, 17.52), (92.55, 18.57)),
    }),
    ("10043-52-4", "calcium chloride", 0.11098, 5284359, {
        "CaCl2·6H2O": ((9.13, 38.96), (12.75, 39.87), (22.28, 43.12), (28.16, 47.15)),
        "CaCl2·4H2O": ((33.54, 50.37), (35.15, 50.94), (38.64, 52.23), (42.62, 54.20), (44.81, 55.47)),
        "CaCl2·2H2O": ((49.37, 56.03), (61.81, 56.85), (68.63, 57.28), (85.85, 58.69), (97.65, 59.75)),
    }),
    ("7757-82-6", "sodium sulfate", 0.14204, 24436, {
        "Na2SO4·10H2O": ((19.93, 16.02), (22.56, 19.01), (24.76, 21.55), (25.77, 22.99), (27.20, 24.97),
                         (28.62, 27.06), (31.08, 31.00), (31.69, 31.85), (32.16, 32.86), (32.27, 32.90), (32.30, 33.03)),
        "Na2SO4": ((32.48, 33.03), (34.26, 32.90), (39.48, 32.47), (42.85, 32.11), (45.34, 31.85),
                   (48.81, 31.55), (57.48, 31.00), (57.55, 31.14), (63.62, 30.68), (76.95, 30.13), (93.30, 29.73)),
    }),
):
    SOLUTES[cas] = (
        {"name": name, "cas": cas, "molar_mass_kg_mol": mass,
         "source_url": f"https://pubchem.ncbi.nlm.nih.gov/compound/{cid}"},
        tuple((t, w, phase) for phase, rows in phases.items() for t, w in rows),
    )
