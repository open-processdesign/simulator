"""Critical constants that replace wrong first choices of `chemicals` (T372).

An audit of the 1,347 components of the index (Tc/Tb, Pc Vc/(R Tc) and the boiling point that Peng-Robinson
gives) found three. Phenanthrene had 0.869 K, a slip of the unit in the IUPAC table of the library. Diphenylamine had 931 K and 8.14 MPa,
against 817 K and 3.18 MPa in two other tables and 826 K and 3.5 MPa from the method of Joback. Maleic acid
had 620 K, below 1.1 times its boiling point; two other tables have 773 K.
CAS number: (Tc in K, Pc in Pa, acentric factor); from the Yaws table of `chemicals`, which also agrees with
its table of Piña-Martinez et al. (AIChE J. 2021, e17518) in Tc and Pc.
"""

CRITICAL: dict[str, tuple[float, float, float]] = {
    "85-01-8": (869.0, 2.90e6, 0.471),  # phenanthrene
    "122-39-4": (817.0, 3.18e6, 0.53),  # diphenylamine
    "110-16-7": (773.0, 4.99e6, 0.998),  # maleic acid
}

# Normal boiling points in K that replace wrong ones: the library took values measured in vacuum. They are the temperatures at which
# the measured vapour pressures (Landolt-Boernstein collection in `chemicals`) reach 1 atm; those data end at 563, 463, 537 and 578 K.
BOILING: dict[str, float] = {
    "556-69-4": 563.2,  # octadecamethyloctasiloxane, not 426
    "102-36-3": 516.0,  # 3,4-dichlorophenyl isocyanate, not 386
    "107-50-6": 537.0,  # tetradecamethylcycloheptasiloxane, not 427
    "556-71-8": 599.0,  # octadecamethylcyclononasiloxane, not 461
}
