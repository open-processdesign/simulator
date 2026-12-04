# DWSIM reference engine server (T90)

The DWSIM headless MCP server (GPL-3, [DanWBR/dwsim10](https://github.com/DanWBR/dwsim10),
`packaging/docker`) runs here **unmodified** as a separate service (D036). We only call its
public HTTP API; no DWSIM code is copied into this repository.

- Image: `ghcr.io/danwbr/dwsim-mcp:10.3.0`, pinned by digest in `docker-compose.yml`
  (multi-arch: amd64 and arm64).
- Endpoints: `GET /health`, `POST /mcp` (JSON-RPC 2.0, MCP tools), `GET /sse`.
- Auth: a token is always required (`Authorization: Bearer <token>`), stored only in the
  server's `.env`.
- Upstream requirements: 64-bit, 2 cores (4 recommended), 4 GB RAM (8 recommended).

## 1. Create the VM (Oracle Cloud Always Free)

1. Sign up at cloud.oracle.com (Always Free; a card is checked but not charged). Pick a home
   region close to Turkey, e.g. Frankfurt or Amsterdam; it cannot be changed later.
2. Compute → Instances → Create instance:
   - Image: Canonical Ubuntu 24.04 (or 22.04).
   - Shape: Ampere → `VM.Standard.A1.Flex`, 2 OCPU, 12 GB RAM (inside the free limit of
     4 OCPU / 24 GB).
   - Networking: keep "Assign a public IPv4 address".
   - SSH keys: "Generate a key pair for me" and download the private key.
   - If it says "Out of capacity", try another availability domain or try again later.
3. Networking → the instance's subnet → Security list → Add ingress rule:
   source `0.0.0.0/0`, TCP, destination port `5901`.

## 2. Install the server

```sh
ssh -i <private-key> ubuntu@<public-ip>
git clone https://github.com/open-processdesign/simulator.git
bash simulator/deploy/dwsim-mcp/setup-ubuntu.sh
```

The script installs Docker, opens port 5901 in the VM's firewall, creates a random token in
`deploy/dwsim-mcp/.env`, starts the container (restarts automatically after a reboot) and prints
the health check and the token.

## 3. Check it from anywhere

```sh
curl http://<public-ip>:5901/health          # {"status":"ok","auth":"enabled"}
pip install -e "engine[reference]"
DWSIM_MCP_URL=http://<public-ip>:5901 DWSIM_MCP_TOKEN=<token> python engine/scripts/dwsim_smoke.py
```

The smoke script solves `examples/flash-drum.opd.json` on DWSIM and on the `reference` engine
and prints both with their relative differences. Record the result in `DECISIONS.md` (T90).

## Upgrades

Change the tag and digest in `docker-compose.yml` in a PR, run the validation suite against the
new version, then `docker compose pull && docker compose up -d` on the server.

The server speaks plain HTTP. Before the web app calls it from browsers (T91), put a reverse
proxy with HTTPS in front (e.g. Caddy) or call it only from our own backend.
