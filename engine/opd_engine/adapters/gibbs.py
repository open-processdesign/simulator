"""Isothermal ideal-gas equilibrium by constrained Gibbs minimization.

Gordon and McBride, NASA RP-1311 Part I (1994), section 2.3.
https://ntrs.nasa.gov/citations/19950013764
"""

import math

import numpy as np

from .equilibrium import P_REF, R_GAS, EquilibriumError, standard_gibbs


def equilibrium_flows(th, feed_moles, T: float, P: float) -> list[float]:
    """Equilibrium molar flows with preserved atom totals and the supplied species set."""
    from scipy.linalg import null_space
    from scipy.optimize import LinearConstraint, minimize
    from scipy.special import xlogy

    counts = th.constants.atomss
    if any(not atoms for atoms in counts):
        raise EquilibriumError("gibbs_missing_formula")

    total = sum(feed_moles)
    feed = np.asarray(feed_moles) / total
    elements = sorted({element for counts_by_atom in counts for element in counts_by_atom})
    atoms = np.array([[counts_by_atom.get(element, 0) for counts_by_atom in counts]
                      for element in elements], dtype=float)
    totals = atoms @ feed
    # Species containing any element absent from the feed must remain at zero.
    allowed = np.all(atoms[totals == 0] == 0, axis=0)
    initial = feed[allowed]
    balance = atoms[:, allowed]
    directions = null_space(balance)
    if not directions.shape[1]:
        return list(feed_moles)

    index = np.flatnonzero(allowed)
    reduced_g = np.array([standard_gibbs(th, i, T) / (R_GAS * T) for i in index])
    reduced_g += math.log(P / P_REF)

    # Moving along an elemental null-space direction preserves every atom balance.
    def objective(extents):
        amounts = np.maximum(initial + directions @ extents, 0.0)
        y = amounts / amounts.sum()
        return float(amounts @ reduced_g + xlogy(amounts, y).sum())

    def gradient(extents):
        amounts = np.maximum(initial + directions @ extents, 0.0)
        y = np.maximum(amounts / amounts.sum(), 1e-15)
        return directions.T @ (reduced_g + np.log(y))

    solution = minimize(objective, np.zeros(directions.shape[1]), jac=gradient, method="SLSQP",
                        constraints=[LinearConstraint(directions, -initial, np.inf)],
                        options={"ftol": 1e-13, "maxiter": 300})
    amounts = initial + directions @ solution.x
    result = np.zeros_like(feed)
    result[allowed] = np.maximum(amounts, 0.0)
    if (not solution.success or np.min(amounts) < -1e-9 or
            not np.allclose(atoms @ result, totals, rtol=1e-8, atol=1e-10)):
        raise EquilibriumError("gibbs_not_converged")
    return (total * result).tolist()
