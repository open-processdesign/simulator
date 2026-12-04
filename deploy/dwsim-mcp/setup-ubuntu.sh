#!/usr/bin/env bash
# One-time setup of the DWSIM MCP server on a fresh Ubuntu 22.04/24.04 VM (amd64 or arm64),
# e.g. an Oracle Cloud Always Free Ampere A1 instance. Run as the default user with sudo rights:
#
#   git clone https://github.com/open-processdesign/simulator.git
#   bash simulator/deploy/dwsim-mcp/setup-ubuntu.sh
#
# Safe to run again. Prints the access token at the end (keep it private).
set -euo pipefail
cd "$(dirname "$0")"

# 1. Docker Engine + compose plugin (Docker's convenience script supports amd64 and arm64).
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER" || true

# 2. Oracle's Ubuntu images block inbound ports in iptables besides the cloud security list.
#    Open TCP 5901 here; the security list rule is added in the Oracle console (see README).
if sudo iptables -C INPUT -p tcp --dport 5901 -j ACCEPT 2>/dev/null; then
  :
else
  sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 5901 -j ACCEPT
  if command -v netfilter-persistent >/dev/null; then sudo netfilter-persistent save; fi
fi

# 3. Token in .env (created once, never committed).
if [ ! -s .env ] || ! grep -q '^DWSIM_MCP_TOKEN=.\+' .env; then
  echo "DWSIM_MCP_TOKEN=$(openssl rand -hex 32)" > .env
  chmod 600 .env
fi

# 4. Start and wait for the health check.
sudo docker compose up -d
for _ in $(seq 1 60); do
  if curl -fs http://localhost:5901/health >/dev/null; then break; fi
  sleep 2
done
curl -fs http://localhost:5901/health && echo
echo "Token (keep private): $(grep '^DWSIM_MCP_TOKEN=' .env | cut -d= -f2)"
