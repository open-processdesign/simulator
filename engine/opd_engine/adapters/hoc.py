"""Hayden & O'Connell, Ind. Eng. Chem. Process Des. Dev. 14 (1975), 209–216.

Effective pair parameters AFTER angle averaging, including diagonal pairs.
SI: epsilon_over_k in K, sigma in m. Shape, reduced dipole and association
are dimensionless. See also https://escholarship.org/uc/item/2d2148bx §3.3.
Second virial pressure expansion only. No implicit pair combining rule.
"""
from math import exp, expm1, fsum, isfinite, isclose, pi

R = 8.31446261815324


def second_virial(T, epsilon_over_k, sigma, shape, reduced_dipole, association):
    if (not all(map(isfinite, (T, epsilon_over_k, sigma, shape, reduced_dipole, association)))
            or min(T, epsilon_over_k, sigma) <= 0 or min(reduced_dipole, association) < 0):
        raise ValueError("Invalid HOC pair or temperature")
    a = epsilon_over_k / T
    t = a - 1.6 * shape
    mu = reduced_dipole
    polar = mu if mu < .04 else max(0., mu - .25)
    free = .94 - 1.47*t - .85*t**2 + 1.015*t**3
    free -= polar * (.75 - 3*t + 2.1*t**2 + 2.1*t**3)
    bound = -(.3 + .05*mu) * exp((1.99 + .2*mu**2)*a)
    if association >= 4.5:
        raise ValueError("Carboxylic acid chemical theory is outside this virial model")
    u, v = 650, 300
    chemical = -exp(association * (u/(epsilon_over_k + v) - 4.27)) * expm1(1500*association/T)
    scale = (2*pi/3) * 6.02214076e23 * sigma**3
    return {key: scale * value for key, value in
            (("free", free), ("bound", bound), ("chemical", chemical),
             ("total", free + bound + chemical))}


def vapor(temperature, pressure, fractions, pairs):
    """One record per unordered pair with zero-based i,j and effective parameters."""
    y = fractions
    if (not isfinite(pressure) or pressure < 0 or not y or any(x < 0 for x in y)
            or not isclose(fsum(y), 1., abs_tol=1e-10)):
        raise ValueError("Invalid pressure or vapor composition")
    n = len(y)
    table = {}
    for record in pairs:
        row = dict(record)
        i, j = row.pop("i"), row.pop("j")
        if not (isinstance(i, int) and isinstance(j, int) and 0 <= i <= j < n) or (i,j) in table:
            raise ValueError("Expected unique upper triangular pair indices")
        table[i,j] = second_virial(temperature, **row)
    if len(table) != n*(n+1)//2:
        raise ValueError("Every pure and cross pair is required")
    partial = [fsum(y[j]*table[min(i,j), max(i,j)]["total"] for j in range(n)) for i in range(n)]
    b = fsum(x*v for x, v in zip(y, partial))
    scale = pressure/(R*temperature)
    z = 1 + b*scale
    if z <= 0 or not isfinite(z):
        raise ValueError("Nonphysical second virial state")
    return {"B_m3_mol": b, "Z": z, "ln_phi": [(2*v-b)*scale for v in partial],
            "pairs": [{"i": i, "j": j, **terms} for (i,j), terms in table.items()],
            "abs_Bp_RT": abs(b*scale)}
