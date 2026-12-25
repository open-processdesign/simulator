"""Two dense phases without a gas (T1293).

At high pressure `thermo` calls both phases of a mixture like carbon dioxide and water liquids, because the lighter one is denser than
at its critical point. The vapour of the flash is then empty. A phase above its pseudo-critical temperature (Kay's rule, Σ x_i T_c,i) is
a dense gas, the same rule that the engine uses for a single phase: `as_gas` makes it the gas of the state. Two real liquids stay as they are.
"""

from __future__ import annotations

from typing import Any


def two_liquids(state: Any) -> bool:
    return getattr(state, "gas", None) is None and len(getattr(state, "liquids", None) or ()) == 2


def as_gas(state: Any) -> Any:
    liquids = list(getattr(state, "liquids", None) or ())
    if getattr(state, "gas", None) is not None or len(liquids) < 2:
        return state
    from thermo import EquilibriumState

    dense = [k for k, phase in enumerate(liquids) if state.T > sum(x * T for x, T in zip(phase.zs, state.constants.Tcs))]
    if len(dense) != 1:
        return state
    order = dense + [k for k in range(len(liquids)) if k not in dense]
    out = EquilibriumState(state.T, state.P, state.zs, gas=liquids[order[0]], liquids=[liquids[k] for k in order[1:]], solids=[],
                           betas=[state.betas[k] for k in order], flash_specs=state.flash_specs, flash_convergence=state.flash_convergence,
                           constants=state.constants, correlations=state.correlations, settings=state.settings, flasher=state.flasher)
    if len(liquids) > 2:
        out.liquid0 = out.liquid_bulk  # both together, as in `phase_split`
    return out
