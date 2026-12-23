"""Build property inputs for components without a CAS number: petroleum cuts and user components."""

from functools import reduce
from operator import add

from fluids.constants import R
from thermo import ChemicalConstantsPackage, PropertyCorrelationsPackage

from ..models import Component
from .user_component import apply_correlations, user_constants


def _petroleum_constants(component: Component) -> ChemicalConstantsPackage:
    cut = component.petroleum
    assert cut is not None
    mw = cut.molar_mass_kg_mol * 1000
    # Lastovka–Shaw needs atoms per molecular weight. Use a paraffin-equivalent carbon number.
    equivalent_carbon = (mw - 2.016) / 14.027
    similarity = (3 * equivalent_carbon + 2) / mw
    zc = cut.critical_pressure_Pa * cut.critical_volume_m3_mol / (R * cut.critical_temperature_K)
    return ChemicalConstantsPackage(
        CASs=[""], names=[component.name], MWs=[mw], Tbs=[cut.mean_boiling_point_K],
        Tcs=[cut.critical_temperature_K], Pcs=[cut.critical_pressure_Pa], Vcs=[cut.critical_volume_m3_mol],
        Zcs=[zc], omegas=[cut.acentric_factor], similarity_variables=[similarity],
    )


def component_packages(components: list[Component]):
    packages = [_petroleum_constants(c) if c.petroleum is not None
                else user_constants(c) if c.user is not None
                else ChemicalConstantsPackage.from_IDs([c.cas])[0] for c in components]
    constants = reduce(add, packages)
    props = PropertyCorrelationsPackage(constants)
    apply_correlations(components, props)
    return constants, props
