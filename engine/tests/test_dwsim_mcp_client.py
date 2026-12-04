"""DWSIM MCP client (T90): protocol handling against a fake server, no DWSIM needed."""

from __future__ import annotations

import json

import pytest

from opd_engine.adapters.dwsim_mcp_client import (
    DwsimMcpClient,
    DwsimMcpError,
    mole_to_mass_fractions,
    solve_flash_drum,
)


def tool_result(payload: dict, is_error: bool = False) -> dict:
    result = {"content": [{"type": "text", "text": json.dumps(payload)}]}
    if is_error:
        result["isError"] = True
    return result


class FakeServer:
    """Answers like DWSIM.MCPServer's JsonRpcDispatcher and records every tool call."""

    def __init__(self, fail_tool: str | None = None) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.fail_tool = fail_tool

    def __call__(self, method: str, path: str, body: dict | None) -> dict:
        if path == "/health":
            return {"status": "ok", "auth": "enabled"}
        assert method == "POST" and path == "/mcp" and body["jsonrpc"] == "2.0"
        rid = body["id"]
        if body["method"] == "tools/list":
            return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [{"name": "dwsim_solve_run"}]}}
        if body["method"] != "tools/call":
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}}
        name, args = body["params"]["name"], body["params"]["arguments"]
        self.calls.append((name, args))
        if name == self.fail_tool:
            return {"jsonrpc": "2.0", "id": rid,
                    "result": tool_result({"error": "boom", "type": "Exception"}, is_error=True)}
        payload: dict = {}
        if name == "dwsim_flowsheet_create":
            payload = {"flowsheet_id": "fs-1"}
        elif name == "dwsim_stream_get_results":
            flows = {"S1": 100.0, "S2": 40.0, "S3": 60.0}
            payload = {"name": args["name"], "molar_flow_mol_s": flows[args["name"]], "phases": []}
        elif name == "dwsim_solve_run":
            payload = {"converged": True}
        return {"jsonrpc": "2.0", "id": rid, "result": tool_result(payload)}


def test_health_list_and_call():
    client = DwsimMcpClient(FakeServer())
    assert client.health()["status"] == "ok"
    assert client.list_tools() == ["dwsim_solve_run"]
    assert client.call("dwsim_solve_run", flowsheet_id="x") == {"converged": True}


def test_jsonrpc_error_raises():
    with pytest.raises(DwsimMcpError, match="Method not found"):
        DwsimMcpClient(FakeServer()).rpc("nope")


def test_tool_error_raises_with_message():
    client = DwsimMcpClient(FakeServer(fail_tool="dwsim_solve_run"))
    with pytest.raises(DwsimMcpError, match="boom"):
        client.call("dwsim_solve_run", flowsheet_id="x")


def test_mole_to_mass_fractions_benzene_toluene():
    w = mole_to_mass_fractions({"b": 0.5, "t": 0.5}, {"b": 78.11, "t": 92.14})
    assert w["b"] == pytest.approx(78.11 / (78.11 + 92.14))
    assert sum(w.values()) == pytest.approx(1.0)


def test_flash_drum_call_sequence_and_close():
    server = FakeServer()
    out = solve_flash_drum(
        DwsimMcpClient(server),
        names={"benzene": "Benzene", "toluene": "Toluene"},
        mw={"benzene": 78.11, "toluene": 92.14},
        z={"benzene": 0.5, "toluene": 0.5},
        temperature_K=368.15, pressure_Pa=101325.0, molar_flow_mol_s=100.0,
    )
    tools = [name for name, _ in server.calls]
    assert tools[0] == "dwsim_flowsheet_create"
    assert tools[-1] == "dwsim_flowsheet_close"
    assert "dwsim_solve_run" in tools
    feed = next(a for n, a in server.calls if n == "dwsim_stream_add_material" and a["name"] == "S1")
    assert feed["temperature_K"] == 368.15 and feed["molar_flow_mol_s"] == 100.0
    assert sum(feed["composition"].values()) == pytest.approx(1.0)
    assert out["vapor"]["molar_flow_mol_s"] / out["feed"]["molar_flow_mol_s"] == pytest.approx(0.4)


def test_flowsheet_is_closed_when_solve_fails():
    server = FakeServer(fail_tool="dwsim_solve_run")
    with pytest.raises(DwsimMcpError):
        solve_flash_drum(
            DwsimMcpClient(server), names={"a": "Water"}, mw={"a": 18.0}, z={"a": 1.0},
            temperature_K=300.0, pressure_Pa=1e5, molar_flow_mol_s=1.0,
        )
    assert server.calls[-1][0] == "dwsim_flowsheet_close"
