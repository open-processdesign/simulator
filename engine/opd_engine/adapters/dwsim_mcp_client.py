"""Minimal client for the DWSIM headless MCP server (D036, T90).

The server (GPL-3, github.com/DanWBR/dwsim10, `tools/DWSIM.MCPServer`) runs unmodified as a
separate service; this module only speaks its public JSON-RPC protocol over HTTP
(`POST /mcp`, `GET /health`). No DWSIM code or objects cross this boundary: tool results are
plain JSON.

Standard library only, so it also runs in scripts and CI without extra dependencies.
"""

from __future__ import annotations

import itertools
import json
import urllib.request
from typing import Any, Callable

Transport = Callable[[str, str, dict[str, Any] | None], dict[str, Any]]
"""(method, path, json_body or None) -> parsed JSON response."""


class DwsimMcpError(RuntimeError):
    """A JSON-RPC error or a tool result flagged `isError` by the server."""


def http_transport(base_url: str, token: str | None = None, timeout_s: float = 600.0) -> Transport:
    """Transport over HTTP. `token` is sent as `Authorization: Bearer <token>`."""
    base = base_url.rstrip("/")

    def send(method: str, path: str, body: dict[str, Any] | None) -> dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        req = urllib.request.Request(base + path, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", f"Bearer {token}")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310 (configured URL)
            return json.loads(resp.read().decode("utf-8"))

    return send


class DwsimMcpClient:
    """Calls DWSIM MCP tools and returns their JSON results as dicts."""

    def __init__(self, transport: Transport) -> None:
        self._send = transport
        self._ids = itertools.count(1)

    def health(self) -> dict[str, Any]:
        return self._send("GET", "/health", None)

    def rpc(self, method: str, params: dict[str, Any] | None = None) -> Any:
        msg = {"jsonrpc": "2.0", "id": next(self._ids), "method": method, "params": params or {}}
        resp = self._send("POST", "/mcp", msg)
        if resp.get("error"):
            err = resp["error"]
            raise DwsimMcpError(f"{method}: {err.get('message', err)}")
        return resp.get("result")

    def initialize(self) -> dict[str, Any]:
        return self.rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "opd-engine", "version": "0"},
        })

    def list_tools(self) -> list[str]:
        return [t["name"] for t in self.rpc("tools/list").get("tools", [])]

    def call(self, tool: str, **arguments: Any) -> dict[str, Any]:
        result = self.rpc("tools/call", {"name": tool, "arguments": arguments})
        text = "".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        payload = json.loads(text) if text else {}
        if result.get("isError"):
            raise DwsimMcpError(f"{tool}: {payload.get('error', payload)}")
        return payload


def mole_to_mass_fractions(z: dict[str, float], mw: dict[str, float]) -> dict[str, float]:
    """The server's stream tools take mass fractions; OPD stores mole fractions."""
    mass = {k: z[k] * mw[k] for k in z}
    total = sum(mass.values())
    return {k: v / total for k, v in mass.items()}


def solve_flash_drum(
    client: DwsimMcpClient,
    names: dict[str, str],
    mw: dict[str, float],
    z: dict[str, float],
    temperature_K: float,
    pressure_Pa: float,
    molar_flow_mol_s: float,
    package: str = "Peng-Robinson (PR)",
) -> dict[str, Any]:
    """Solve one isothermal flash (feed at drum conditions) and return feed/vapour/liquid results.

    `names` maps OPD component ids to DWSIM compound names; `z` and `mw` are keyed by OPD id.
    The feed is given at the drum temperature and pressure, so DWSIM's vessel (which flashes at
    its inlet conditions by default) is an isothermal flash at (T, P).
    """
    fs = client.call("dwsim_flowsheet_create", name="opd-flash-smoke")["flowsheet_id"]
    try:
        client.call("dwsim_thermo_add_compounds", flowsheet_id=fs, names=[names[k] for k in z])
        client.call("dwsim_thermo_set_property_package", flowsheet_id=fs, name=package)
        w = mole_to_mass_fractions(z, mw)
        client.call(
            "dwsim_stream_add_material", flowsheet_id=fs, name="S1",
            temperature_K=temperature_K, pressure_Pa=pressure_Pa,
            molar_flow_mol_s=molar_flow_mol_s,
            composition={names[k]: v for k, v in w.items()},
        )
        client.call("dwsim_stream_add_material", flowsheet_id=fs, name="S2")
        client.call("dwsim_stream_add_material", flowsheet_id=fs, name="S3")
        client.call("dwsim_unitop_add", flowsheet_id=fs, type="Vessel", name="F-101")
        client.call("dwsim_unitop_connect", flowsheet_id=fs, unitop="F-101",
                    feed_stream="S1", feed_port=0, product_stream="S2", product_port=0)
        client.call("dwsim_unitop_connect", flowsheet_id=fs, unitop="F-101",
                    product_stream="S3", product_port=1)
        solve = client.call("dwsim_solve_run", flowsheet_id=fs)
        return {
            "solve": solve,
            "feed": client.call("dwsim_stream_get_results", flowsheet_id=fs, name="S1"),
            "vapor": client.call("dwsim_stream_get_results", flowsheet_id=fs, name="S2"),
            "liquid": client.call("dwsim_stream_get_results", flowsheet_id=fs, name="S3"),
        }
    finally:
        try:
            client.call("dwsim_flowsheet_close", flowsheet_id=fs)
        except DwsimMcpError:
            pass
