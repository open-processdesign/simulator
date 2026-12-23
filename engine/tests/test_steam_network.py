"""Steam dispatch balances with independent IF97 states and hand calculations."""

import json
from copy import deepcopy

import pytest

from opd_engine.adapters.steam import SteamFlasher, _MW
from opd_engine.steam_network import optimise_steam_network, steam_network


HP, LP = 1e6, 1e5
WATER_T = 300.0


def saturated(pressure, quality):
    return SteamFlasher().flash(P=pressure, VF=quality)


def enthalpy(state):
    return state.H() / _MW


def boiler(key="B", header="HP", efficiency=0.8, **extra):
    return {"id": key, "header": header, "efficiency": efficiency, "heating_value": 50e6, **extra}


def user(key="U", header="HP", duty=2e6, **extra):
    return {"id": key, "header": header, "duty": duty, "condensate_temperature": WATER_T} | extra


def single_header():
    return {
        "headers": [{"id": "HP", "pressure": HP, "balance": "B"}],
        "boilers": [boiler()],
        "users": [user()],
        "deaerator": {"pressure": HP, "temperature": WATER_T, "makeup_temperature": WATER_T},
    }


def assert_closed(result):
    assert result["ok"], result
    assert result["issues"] == []
    for balance in [*result["headers"].values(), result["deaerator"]]:
        assert balance["mass_residual"] == pytest.approx(0, abs=1e-9)
        assert balance["energy_residual"] == pytest.approx(0, abs=1e-5)
    json.dumps(result, allow_nan=False)


def test_one_header_with_condensate_return_and_blowdown():
    request = single_header()
    request["boilers"][0]["blowdown_share"] = 0.1
    request["users"][0]["return_share"] = 0.75
    result = steam_network(request)
    assert_closed(result)
    # IF97 saturated table at 1 MPa (also used in test_steam.py): hg=2777.12,
    # hf=762.68 kJ/kg. The 300 K feed state at this pressure is 113.49 kJ/kg.
    # Steam = 2000/(2777.12-113.49), feed = steam/0.9, makeup = feed-0.75 steam.
    flow = 2000 / (2777.12 - 113.49)
    blowdown = flow / 9
    fuel_w = 1000 * (2000 + blowdown * (762.68 - 113.49)) / 0.8
    assert result["equipment"]["B"]["flow"] == pytest.approx(flow, rel=2e-5)
    assert result["equipment"]["B"]["blowdown_flow"] == pytest.approx(blowdown, rel=2e-5)
    assert result["totals"]["makeup_flow"] == pytest.approx(flow / 0.9 - 0.75 * flow, rel=2e-5)
    assert result["totals"]["fuel_flow"] == pytest.approx(fuel_w / 50e6, rel=2e-5)


def test_two_headers_throttle_against_constant_enthalpy():
    inlet = saturated(HP, 1)
    outlet = SteamFlasher().flash(P=LP, H=inlet.H())
    water = SteamFlasher().flash(P=LP, T=WATER_T)
    request = single_header()
    request["headers"].append({"id": "LP", "pressure": LP, "temperature": outlet.T, "balance": "L"})
    request["users"] = [user(header="LP")]
    request["letdowns"] = [{"id": "L", "from_header": "HP", "to_header": "LP"}]
    result = steam_network(request)
    assert_closed(result)
    # With no spray, LP receives the full HP enthalpy. Its 2 MW user draws
    # 2 MW divided by the difference between HP steam and LP liquid enthalpy.
    expected = 2e6 / (2777120 - enthalpy(water))
    assert result["equipment"]["L"]["flow"] == pytest.approx(expected, rel=2e-5)
    assert result["equipment"]["B"]["flow"] == pytest.approx(expected, rel=2e-5)
    assert result["equipment"]["L"]["delivered_enthalpy"] == result["equipment"]["B"]["inlet_enthalpy"]
    # Fixing LP at saturation without spraying leaves an energy surplus.
    del request["headers"][1]["temperature"]
    failure = steam_network(request)
    assert failure["issues"][0]["code"] == "energy_balance_open"
    assert failure["issues"][0]["params"]["target"] == "LP"
    request["letdowns"][0]["spray_temperature"] = WATER_T
    sprayed = steam_network(request)
    assert_closed(sprayed)
    valve = sprayed["equipment"]["L"]
    assert valve["flow"] * valve["outlet_enthalpy"] + valve["spray_flow"] * valve["spray_enthalpy"] == pytest.approx(
        valve["delivered_flow"] * valve["delivered_enthalpy"]
    )


def test_turbine_fixed_power_and_condenser_recovery():
    high = saturated(HP, 1)
    low_liquid, low_vapour = saturated(LP, 0), saturated(LP, 1)
    # The isentrope is inside the LP dome. The entropy lever rule gives its
    # vapour fraction, hence its ideal exhaust enthalpy and the actual drop.
    x = (high.S() - low_liquid.S()) / (low_vapour.S() - low_liquid.S())
    h_is = enthalpy(low_liquid) + x * (enthalpy(low_vapour) - enthalpy(low_liquid))
    drop = 0.75 * (enthalpy(high) - h_is)
    expected_flow = 100000 / (0.9 * drop)
    request = single_header()
    request["users"] = []
    request["deaerator"] = {"pressure": LP, "temperature": low_liquid.T,
                           "makeup_temperature": low_liquid.T}
    request["turbines"] = [{"id": "T", "from_header": "HP", "condenser_pressure": LP,
                            "isentropic_efficiency": 0.75, "mechanical_efficiency": 0.9,
                            "power": 100000, "condenser_return_share": 0.8}]
    result = steam_network(request)
    assert_closed(result)
    turbine = result["equipment"]["T"]
    assert turbine["power"] == pytest.approx(100000)
    assert turbine["flow"] == pytest.approx(expected_flow)
    assert turbine["outlet_enthalpy"] == pytest.approx(enthalpy(high) - drop)
    assert turbine["condenser_duty"] + turbine["power"] + turbine["mechanical_loss"] == pytest.approx(
        expected_flow * (enthalpy(high) - enthalpy(low_liquid))
    )
    assert result["totals"]["makeup_flow"] == pytest.approx(0.2 * expected_flow)


def test_flash_drum_and_direct_steam_deaerator():
    hot, cold = saturated(HP, 0), saturated(LP, 0)
    request = single_header()
    request["headers"].append({"id": "LP", "pressure": LP, "balance": "V"})
    request["vents"] = [{"id": "V", "header": "LP"}]
    request["users"] = [user(condensate_temperature=hot.T, return_share=0.8, flash_drum="F")]
    request["flash_drums"] = [{"id": "F", "header": "LP"}]
    request["deaerator"] = {"pressure": LP, "temperature": cold.T, "makeup_temperature": WATER_T,
                           "steam_header": "LP"}
    result = steam_network(request)
    assert_closed(result)
    vapour = saturated(LP, 1)
    drum = result["equipment"]["F"]
    # Flash steam is returned condensate times the liquid sensible drop
    # divided by LP latent heat. Remaining LP liquid goes to the deaerator.
    fraction = (enthalpy(hot) - enthalpy(cold)) / (enthalpy(vapour) - enthalpy(cold))
    assert drum["steam_flow"] == pytest.approx(0.8 * result["equipment"]["U"]["flow"] * fraction)
    assert drum["steam_flow"] + drum["return_flow"] == pytest.approx(drum["flow"])
    assert drum["steam_flow"] * enthalpy(vapour) + drum["return_flow"] * enthalpy(cold) == pytest.approx(
        drum["flow"] * enthalpy(hot)
    )
    da = result["deaerator"]
    # All returns are already at feed temperature. The injection steam
    # condenses to warm only the fresh makeup.
    steam_needed = da["makeup_flow"] * (enthalpy(cold) - da["makeup_enthalpy"]) / (
        enthalpy(vapour) - enthalpy(cold)
    )
    assert da["steam_flow"] == pytest.approx(steam_needed)
    assert result["equipment"]["V"]["flow"] == pytest.approx(drum["steam_flow"] - steam_needed)


def test_two_boiler_optimum_and_grid():
    request = single_header()
    request["boilers"] = [boiler("efficient", efficiency=0.9, max_flow=0.5), boiler("other", efficiency=0.7)]
    request["prices"] = {"fuel": 1e-8, "water": 0.002, "buy_power": 3e-8, "sell_power": 2e-8}
    result = optimise_steam_network(request)
    assert_closed(result)
    # Water per kg of steam is equal. Fuel cost decreases with efficient
    # boiler flow, so that boiler runs at its 0.5 kg/s limit and the other
    # supplies the remaining steam for the 2 MW load.
    delta_h = 2777120 - 113490
    total = 2e6 / delta_h
    assert result["equipment"]["efficient"]["flow"] == pytest.approx(0.5)
    assert result["equipment"]["other"]["flow"] == pytest.approx(total - 0.5, rel=5e-5)
    assert result["active_limits"] == {"efficient": ["max_flow"]}
    expected_cost = 1e-8 * delta_h * (0.5 / 0.9 + (total - 0.5) / 0.7) + 0.002 * total
    assert result["operating_cost"] == pytest.approx(expected_cost, rel=2e-5)
    for n in range(11):
        point = deepcopy(request)
        point["headers"][0]["balance"] = "other"
        point["boilers"][0]["flow"] = 0.05 * n
        feasible = steam_network(point)
        assert_closed(feasible)
        cost = 1e-8 * feasible["totals"]["fuel_energy"] + 0.002 * feasible["totals"]["makeup_flow"]
        assert result["operating_cost"] <= cost + 1e-12


def test_dispatch_uses_turbine_until_purchased_power_is_replaced():
    request = single_header()
    request["turbines"] = [{"id": "T", "from_header": "HP", "condenser_pressure": LP,
                            "isentropic_efficiency": 0.8, "mechanical_efficiency": 0.9}]
    request["power_demand"] = 100000
    request["prices"] = {"fuel": 1e-8, "water": 0, "buy_power": 1e-6, "sell_power": 0}
    result = optimise_steam_network(request)
    assert_closed(result)
    # Buying is dearer than raising extra steam and expanding it. Extra
    # generation after 100 kW has zero value and still costs fuel.
    assert result["equipment"]["T"]["flow"] > 0
    assert result["totals"]["power"] == pytest.approx(100000)
    assert result["bought_power"] == pytest.approx(0, abs=1e-8)
    assert result["sold_power"] == pytest.approx(0, abs=1e-8)


def test_dispatch_uses_turbine_and_letdown_with_desuperheating():
    request = single_header()
    request["headers"].append({"id": "LP", "pressure": LP})
    request["users"] = [user(header="LP")]
    request["letdowns"] = [{"id": "L", "from_header": "HP", "to_header": "LP", "spray_temperature": WATER_T}]
    request["turbines"] = [{"id": "T", "from_header": "HP", "to_header": "LP", "spray_temperature": WATER_T,
                            "isentropic_efficiency": 0.1, "mechanical_efficiency": 1, "max_flow": 0.2}]
    request["prices"] = {"fuel": 1e-8, "water": 0, "buy_power": 1e-6, "sell_power": 1e-6}
    result = optimise_steam_network(request)
    assert_closed(result)
    turbine, valve = (result["equipment"][key] for key in ("T", "L"))
    # Both routes deliver saturated steam after adding cold water. Since the
    # boiler feed and spray have the same enthalpy, every extra watt of turbine
    # output costs exactly one additional watt of boiler heat at fixed LP load.
    # The sale price exceeds the incremental fuel cost, so the turbine tops out.
    assert result["active_limits"] == {"T": ["max_flow"]}
    assert turbine["flow"] == pytest.approx(0.2)
    assert valve["flow"] > 0
    assert turbine["desuperheated"] and valve["desuperheated"]
    assert result["sold_power"] == pytest.approx(turbine["power"])
    assert result["totals"]["makeup_flow"] == pytest.approx(result["equipment"]["U"]["flow"])


def test_negative_balancing_flow_identifies_header():
    request = single_header()
    request["boilers"].append(boiler("fixed", flow=2))
    result = steam_network(request)
    assert not result["ok"]
    assert result["issues"][0]["code"] == "out_of_range"
    assert result["issues"][0]["params"]["target"] == "HP"
    assert "equipment" not in result


def test_infeasible_dispatch_identifies_header():
    request = single_header()
    request["boilers"][0]["max_flow"] = 0.1
    request["prices"] = {"fuel": 1e-8, "water": 0, "buy_power": 0, "sell_power": 0}
    result = optimise_steam_network(request)
    assert not result["ok"]
    assert result["issues"][0]["params"]["target"] == "HP"
    assert "equipment" not in result


@pytest.mark.parametrize("bad", [
    None, {"headers": [None]}, {"headers": [{"id": "HP", "pressure": float("nan")}]},
    single_header() | {"boilers": [boiler(efficiency=0)]},
    single_header() | {"boilers": [boiler(blowdown_share=1)]},
    single_header() | {"users": [user(return_share=1.1)]},
    single_header() | {"letdowns": [{"id": "L", "from_header": "HP", "to_header": []}]},
])
def test_bad_input_yields_serialisable_issues(bad):
    for solve in (steam_network, optimise_steam_network):
        result = solve(bad)
        assert not result["ok"]
        assert result["issues"]
        json.dumps(result, allow_nan=False)
