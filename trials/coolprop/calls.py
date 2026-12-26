"""The calls of `browser_calls.mjs`, and their values from native CoolProp: `python calls.py > calls.json` (T1325)."""

import json


def calls(CP):
    """For every fluid: boiling point at 1 atm, density and heat capacity of the liquid just below it, boiling pressure and density near Tc."""
    for fluid in sorted(CP.FluidsList()):
        yield fluid, "T_boil", ("T", "P", 101325.0, "Q", 0, fluid)
        yield fluid, "P_triple", ("PTRIPLE", fluid)
        Tc = CP.PropsSI("Tcrit", fluid)
        for x in (.6, .8, .95, .99):
            yield fluid, f"P_sat {x} Tc", ("P", "T", x * Tc, "Q", 0, fluid)
            yield fluid, f"D_liquid {x} Tc", ("D", "T", x * Tc, "Q", 0, fluid)
        yield fluid, "Cp 1.1 Tc 1.5 Pc", ("CPMOLAR", "T", 1.1 * Tc, "P", 1.5 * CP.PropsSI("pcrit", fluid), fluid)


def value(CP, arguments):
    try:
        return CP.PropsSI(*arguments)
    except ValueError:
        return None


if __name__ == "__main__":
    import CoolProp.CoolProp as CP

    print(json.dumps([[fluid, name, arguments, value(CP, arguments)] for fluid, name, arguments in calls(CP)]))
