"""Selected packing data for Stichlmair hydraulics, SI.

Galvan Lopez & Rocha, Procesos de Separacion, packing table (ap, epsilon,
C1, C2, C3), after Stichlmair, Bravo & Fair, Gas Sep. Purif. 3 (1989) 19.
https://es.scribd.com/document/555801763/
Geometric factor a/epsilon^3 is not the empirical GPDC or Robbins factor.
Actual vendor construction and wetting must be checked separately.
"""
_ROWS = {
    "pall-35": (35, 139, .773, 33, 7, 1.4),
    "berl-15": (15, 300, .561, 32, 6, .9),
    "intalox-25": (25, 183, .732, 32, 7, 1.0),
    "torus-50": (50, 120, .75, 10, 8, .75),
    "raschig-35": (35, 126, .773, 48, 8, 2.15),
}


def packing_record(name):
    if not isinstance(name, str) or name not in _ROWS:
        raise ValueError("Unknown packing identifier")
    mm, a, eps, c1, c2, c3 = _ROWS[name]
    return {"id": name, "source": "https://es.scribd.com/document/555801763/",
            "licence": "Numerical facts only, no open licence stated",
            "basis": "tabulated_geometry_and_fitted_constants",
            "scope": "listed_type_and_nominal_size_only",
            "units": {"specific_area": "1/m", "packing_size": "m", "voidage": "1",
                      "c1": "1", "c2": "1", "c3": "1"},
            "geometric_factor_per_m": a/eps**3,
            "settings": {"specific_area": a, "voidage": eps, "packing_size": mm/1000,
                         "c1": c1, "c2": c2, "c3": c3}}


def packings():
    return [packing_record(name) for name in _ROWS]
