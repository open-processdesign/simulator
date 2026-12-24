"""Reported catalyst facts from three open papers (CC BY 4.0). Each record names its table.

SI conversions use mm to m, wt% to mass fraction, m²/g to m²/kg and °C to K.
Corti et al. report true and bulk densities. Apparent pellet density is missing.
Their tabulated voidage is carried through as the model's reported bed voidage.
"""

_SOURCE = {
    "publisher": "MDPI",
    "title": "Two-Scale Heterogeneous Packed-Bed Reactor Modeling for Chloromethanes Hydrodechlorination over Pd- and Ir-Based Catalysts: From Kinetic Model Identification to Pilot-Scale Reactor Design",
    "year": 2026,
    "url": "https://www.mdpi.com/2227-9717/14/18/2979",
    "licence": "CC BY 4.0",
    "attribution": "Benedetta Corti, Riccardo Bacci Di Capaci, Mariangela Guastaferro, Federica Annunzi, Marco Lancioni, Marco Vaccari and Cristiano Nicolella",
    "locator": "Table 1 and §2.1",
}

CATALYSTS = tuple(
    {
        "id": catalyst_id, "catalyst": name, "reaction": "carbon_tetrachloride_hydrodechlorination",
        "form": form, "particle_diameter": 0.003, "particle_density": None,
        "true_density": true_density, "bulk_density": bulk_density, "voidage": voidage,
        "particle_porosity": porosity, "bet_surface_area": area * 1000,
        "active_mass_fraction": loading / 100, "source": _SOURCE,
        "conditions": {
            "pressure": "atmospheric",
            "validity": {"temperature": [353.15, 433.15], "hydrogen_feed_ratio": [2, 10],
                         "residence_time": [0.2, 0.8]},
        },
    }
    for catalyst_id, name, form, true_density, bulk_density, voidage, porosity, area, loading in (
        ("ir_alumina", "Ir/Al2O3", "cylinders", 4800, 1300, 0.730, 0.0522, 90, 30),
        ("pd_activated_carbon", "Pd/AC", "spheres", 1000, 442, 0.558, 0.584, 1200, 1),
    )
)

_REFORMING = {
    "publisher": "MDPI", "year": 2021, "licence": "CC BY 4.0",
    "title": "Autothermal Reforming of Acetic Acid to Hydrogen and Syngas on Ni and Rh Catalysts",
    "url": "https://www.mdpi.com/2073-4344/11/12/1504",
    "attribution": "Lifita N. Tande, Erik Resendiz-Mora, Valerie Dupont and Martyn V. Twigg",
    "locator": "Table 2 (fresh BET), Figure 2 and §3.1",
}
_METHANATION = {
    "publisher": "MDPI", "year": 2022, "licence": "CC BY 4.0",
    "title": "Biogas Upgrading by CO2 Methanation with Ni-, Ni–Fe-, and Ru-Based Catalysts",
    "url": "https://www.mdpi.com/2073-4344/12/12/1609",
    "attribution": "Andrés Sanz-Martínez, Paul Durán, Víctor D. Mercader, Eva Francés, José Ángel Peña and Javier Herguido",
    "locator": "Tables 1–2 and §§3.1–3.2",
}


def _sample(key, name, reaction, form, size, area, loading, conditions, source):
    return {
        "id": key, "catalyst": name, "reaction": reaction, "form": form,
        "particle_diameter_range": size, "particle_diameter": None, "particle_density": None,
        "true_density": None, "bulk_density": None, "voidage": None, "particle_porosity": None,
        "bet_surface_area": area * 1000, "active_mass_fraction": sum(loading.values()) / 100,
        "active_component_mass_fractions": {species: percent / 100 for species, percent in loading.items()},
        "conditions": conditions, "source": source,
    }


CATALYSTS += tuple(
    _sample(key, name, "acetic_acid_autothermal_reforming", form, size, area, loading,
            {"validity": {"temperature": [843.15, 843.15], "pressure": [100000, 100000]}},
            _REFORMING)
    for key, name, form, size, area, loading in (
        ("atr_ni_al", "Ni-Al", "crushed pellets", [0.000355, 0.001], 4.251, {"NiO": 18}),
        ("atr_ni_caal", "Ni-CaAl", "crushed pellets", [0.000355, 0.001], 24.239, {"NiO": 15}),
        ("atr_rh_al", "Rh-Al", "powder", None, 228.8, {"Rh": 1}),
    )
)
CATALYSTS += tuple(
    _sample(key, name, "carbon_dioxide_methanation", "crushed particles", [0.0001, 0.00025],
            area, loading, {"pressure": "atmospheric", "validity": {
                "temperature": [523.15, 673.15], "hydrogen_feed_ratio": ratio}}, _METHANATION)
    for key, name, area, loading, ratio in (
        ("meth_10ni", "10Ni", 174.5, {"Ni": 10.3}, [4, 4]),
        ("meth_3ru", "3Ru", 190.2, {"Ru": 3.7}, [2, 6]),
        ("meth_nife", "7.5Ni–2.5Fe", 167.4, {"Ni": 7.4, "Fe": 2.1}, [4, 4]),
    )
)
