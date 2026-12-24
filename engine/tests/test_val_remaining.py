"""Functions that no other test entered when the coverage was first recorded (T539)."""

import copy
import http.server
import json
import threading

import pytest

pytest.importorskip("thermo")

from opd_engine import runtime
from opd_engine.adapters.dwsim_mcp_client import DwsimMcpClient, http_transport
from test_k_models import BENZENE, TOLUENE, thermo_of
from test_networks import LOOP_NODES, LOOP_PIPES
from test_pumps import CURVE
from test_pumps import water as water  # a fixture
from test_rate_column import EXAMPLE, PACKING
from test_saft import thermo


def column():
    return runtime.simulate(copy.deepcopy(EXAMPLE))["document"]


@pytest.mark.parametrize("name, request_", [
    ("pumps", {"type": "operating_point", "stream": "S1", "curve": CURVE, "static_head": 37.0}),
    ("networks", {"type": "network", "stream": "S1", "nodes": LOOP_NODES, "pipes": LOOP_PIPES}),
    ("properties", {"component": "water"}), ("rate_column", PACKING), ("validate", None), ("binary_parameters", None), ("component_properties", None)])
def test_the_app_gets_what_python_gets(name, request_, water):
    """The app calls the function with `_json`; its text must hold the same answer and be JSON without NaN."""
    doc = water if name in ("pumps", "networks", "properties") else column()
    if name == "component_properties":
        doc = {**doc, "components": [*doc["components"], {"id": "own", "name": "Own", "user": {"molar_mass": 0.1, "normal_boiling_point": 400.0}}]}
    more = [] if request_ is None else [request_]
    text = getattr(runtime, f"{name}_json")(json.dumps(doc), *map(json.dumps, more))
    answer = json.loads(text, parse_constant=lambda c: pytest.fail(f"{c} is not JSON"))
    assert answer == json.loads(json.dumps(getattr(runtime, name)(doc, *more)))
    assert not isinstance(answer, dict) or answer["ok"]


def slope(function, x, h):
    return (function(x + h) - function(x - h)) / (2 * h)


@pytest.mark.parametrize("package, names", [("PCSAFT", ("methane", "benzene")), ("CPA", ("water", "methane"))])
def test_derivatives_of_the_association_equations(package, names):
    """Against differences of the pressure, of the departure enthalpy and of the departure entropy themselves."""
    gas = thermo(package, *names).flasher.gas
    T, P, z = 420.0, 2e6, [0.3, 0.7]
    phase = gas.to(T=T, P=P, zs=z)
    V = phase.V()
    at = lambda t=T, p=P: gas.to(T=t, P=p, zs=z)  # noqa: E731
    pressure = lambda t: gas.to(T=t, V=V, zs=z).P  # noqa: E731
    assert phase.d2P_dT2() == pytest.approx((pressure(T + 1) - 2 * pressure(T) + pressure(T - 1)), rel=1e-3)
    assert phase.dH_dep_dP_T() == pytest.approx(slope(lambda p: at(p=p).H_dep(), P, 1e3), rel=1e-5)
    assert phase.dS_dep_dP_T() == pytest.approx(slope(lambda p: at(p=p).S_dep(), P, 1e3), rel=1e-5)
    assert phase.dS_dep_dT() == pytest.approx(slope(lambda t: at(t=t).S_dep(), T, 0.05), rel=1e-4)  # itself a difference over ±T/1000


def test_derivatives_of_a_phase_with_another_enthalpy():
    phase = thermo_of("KVALUE", BENZENE, TOLUENE, k_values=[]).flash_raw([0.5, 0.5], T=400.0, P=2e4).gas
    z, T, P = [0.5, 0.5], 400.0, 2e4
    at = lambda t: phase.to(T=t, P=P, zs=z)  # noqa: E731
    assert phase.dS_dT() == pytest.approx(slope(lambda t: at(t).S(), T, 0.05), rel=1e-5)
    held = lambda t: phase._at().to(T=t, V=phase.V(), zs=z).P  # noqa: E731
    assert phase.d2P_dT2() == pytest.approx(held(T + 2) - 2 * held(T) + held(T - 2), abs=1e-3)


def test_the_client_of_dwsim_over_http():
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def answer(self, body=None):
            seen.append((self.command, self.path, self.headers.get("Authorization"), body))
            text = json.dumps({"status": "ok"} if body is None else {"id": body["id"], "result": {"tools": [{"name": "solve"}]}}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(text)

        def do_GET(self):  # noqa: N802
            self.answer()

        def do_POST(self):  # noqa: N802
            self.answer(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

        def log_message(self, *_):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        client = DwsimMcpClient(http_transport(f"http://127.0.0.1:{server.server_port}/", token="secret", timeout_s=10))
        assert client.health() == {"status": "ok"} and client.list_tools() == ["solve"]
    finally:
        server.shutdown()
        server.server_close()
    assert seen[0] == ("GET", "/health", "Bearer secret", None)
    assert seen[1][:3] == ("POST", "/mcp", "Bearer secret") and seen[1][3]["method"] == "tools/list"
