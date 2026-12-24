"""Enthalpies, entropies and densities of pure fluids from their reference equations of state.

Read on 24 December 2026 from Wolfram ThermodynamicData (Wolfram Research), which evaluates the published
multiparameter equations (water: IAPWS-95, carbon dioxide: Span and Wagner, ...). Its value for water at
300 K and 0.5 MPa is 113.02 kJ/kg, as in the NIST WebBook. The engine uses cubic equations, IF97 or GERG and
none of these numbers. Units: Pa, K, J/kg, kg/m³. Only differences of enthalpy are compared.
"""

MOLAR_MASS = {"water": 18.01528, "nitrogen": 28.0134, "methane": 16.04246, "carbon dioxide": 44.0095, "propane": 44.09562,
              "benzene": 78.11184, "toluene": 92.13842, "ethane": 30.06904, "hydrogen": 2.01588, "isobutane": 58.1222,
              "ammonia": 17.03052}
CAS = {"water": "7732-18-5", "nitrogen": "7727-37-9", "methane": "74-82-8", "carbon dioxide": "124-38-9", "propane": "74-98-6",
       "benzene": "71-43-2", "toluene": "108-88-3", "ethane": "74-84-0", "hydrogen": "1333-74-0", "isobutane": "75-28-5",
       "ammonia": "7664-41-7"}

# fluid, P, T1, T2, h1, h2
HEATING = [
    ("water", 5e5, 300, 400, 113021.9, 533126.9),
    ("water", 5e5, 300, 450, 113021.9, 2805471.5),  # evaporates
    ("nitrogen", 1e6, 300, 500, 309227.3, 520085.5),
    ("methane", 3e6, 250, 400, 763783.9, 1135370.0),
    ("carbon dioxide", 2e6, 300, 450, 488360.1, 637782.5),
    ("ethane", 1e6, 280, 400, 615284.3, 857932.8),
    ("hydrogen", 3e6, 300, 500, 3971163.3, 6871464.5),
    ("propane", 1.5e6, 300, 360, 270143.6, 712496.9),  # evaporates
    ("isobutane", 5e5, 290, 350, 239486.9, 680953.4),  # evaporates
    ("benzene", 101325, 300, 400, -96819.1, 458461.2),  # evaporates
    ("ammonia", 1e6, 280, 350, 375250.8, 1768894.5),  # evaporates
    ("toluene", 2e5, 300, 370, -154933.1, -27110.7),
]
# fluid, P1, T1, P2, h1, h at P2 and the entropy of the inlet, density of the inlet
COMPRESSION = [
    ("nitrogen", 1e5, 300, 3e5, 311196.4, 426125.0, 1.12328),
    ("nitrogen", 1e6, 300, 3e6, 309227.3, 424644.3, 11.2488),
    ("methane", 3e6, 300, 6e6, 885577.7, 997230.7, 20.2995),
    ("carbon dioxide", 5e5, 300, 1.5e6, 503696.3, 572170.7, 9.04556),
    ("propane", 2e5, 300, 8e5, 630611.5, 711155.9, 3.65173),
    ("ethane", 1e6, 300, 2.5e6, 652905.4, 727086.9, 13.0666),
    ("hydrogen", 2e6, 300, 5e6, 3966644.0, 5286285.9, 1.59761),
    ("water", 1e6, 500, 3e6, 2891218.3, 3166816.1, 4.53229),
]
EXPANSION = [
    ("nitrogen", 5e6, 450, 1e6, 464764.1, 291569.0, 36.7155),
    ("methane", 6e6, 350, 3e6, 986353.3, 876367.9, 34.7404),
    ("carbon dioxide", 4e6, 450, 1e6, 629696.2, 531524.7, 49.2704),
    ("ethane", 3e6, 400, 1e6, 834210.1, 729784.4, 29.7547),
    ("water", 4e6, 700, 5e5, 3277486.5, 2766329.8, 12.9846),
]
PUMPING = [
    ("water", 1e5, 300, 5e6, 112653.7, 117565.3, 996.556),
    ("toluene", 1e5, 300, 3e6, -155011.5, -151644.8, 860.512),
    ("propane", 1.5e6, 300, 4e6, 270143.6, 275210.4, 491.064),
    ("benzene", 1e5, 300, 2e6, -96820.1, -94641.9, 871.710),
]
# fluid, P1, T1, P2, T2 and density at P2 and the enthalpy of the inlet
THROTTLING = [
    ("methane", 6e6, 280, 2e6, 259.817, 15.7376),
    ("carbon dioxide", 5e6, 320, 1e6, 276.187, 20.5481),
    ("nitrogen", 1e7, 300, 1e6, 283.637, 11.9156),
    ("hydrogen", 1e7, 300, 1e6, 303.000, 0.795548),  # warms
    ("ethane", 3e6, 320, 5e5, 291.968, 6.45811),
    ("propane", 1.5e6, 310, 3e5, 258.974, 19.3377),  # flashes
    ("ammonia", 1.5e6, 305, 3e5, 263.926, 16.1424),  # flashes
    ("water", 1e6, 450, 1e5, 372.756, 4.00347),  # flashes
]


def component(fluid):
    return [{"id": "f", "name": fluid.capitalize(), "cas": CAS[fluid]}]
