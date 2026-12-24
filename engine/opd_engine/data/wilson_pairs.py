"""Wilson parameters fitted here, in place of a set of ChemSep that is wrong away from 1 atm (T1323).

Ethanol and water: ChemSep has the energies of one fit at 1 atm, with a_ij fixed at the ratio of the liquid volumes. They give a heat of mixing
that moves the azeotrope the wrong way with pressure. The four parameters here are fitted to 45 measured points at 13.15, 19.71 and 32.86 kPa
(doi:10.1016/j.fluid.2011.06.009) and five at 101.3 kPa (doi:10.1016/j.jct.2013.08.020), both from NIST ThermoML, 307 to 360 K; mean
deviation 0.14 K and 0.005 in the vapour (ChemSep: 0.58 K and 0.012). Above 360 K they are extrapolated.
"""

SOURCE = "Fit to ThermoML 2011, 2014"
#: (CAS i, CAS j): a_ij, a_ji, b_ij, b_ji (K) of Λ_ij = exp(a_ij + b_ij/T).
FITTED = {("64-17-5", "7732-18-5"): (-1.2743, -0.3891, -105.996, 63.587)}


def find(cas_i: str | None, cas_j: str | None) -> dict[str, tuple[float, float]] | None:
    """{"wilson_a": (ij, ji), "wilson_b": (ij, ji)} of a pair in either order."""
    if (cas_i, cas_j) in FITTED:
        a, b, c, d = FITTED[cas_i, cas_j]
        return {"wilson_a": (a, b), "wilson_b": (c, d)}
    if (cas_j, cas_i) in FITTED:
        a, b, c, d = FITTED[cas_j, cas_i]
        return {"wilson_a": (b, a), "wilson_b": (d, c)}
    return None
