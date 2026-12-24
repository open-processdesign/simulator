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
    if not two_liquids(state):
        return state
    from thermo import EquilibriumState

    first, second = state.liquids
    dense = [phase for phase in (first, second) if state.T > sum(x * T for x, T in zip(phase.zs, state.constants.Tcs))]
    if len(dense) != 1:
        return state
    gas, liquid = dense[0], second if dense[0] is first else first
    betas = dict(zip((id(first), id(second)), state.betas))
    return EquilibriumState(state.T, state.P, state.zs, gas=gas, liquids=[liquid], solids=[], betas=[betas[id(gas)], betas[id(liquid)]],
                            flash_specs=state.flash_specs, flash_convergence=state.flash_convergence, constants=state.constants,
                            correlations=state.correlations, settings=state.settings, flasher=state.flasher)
