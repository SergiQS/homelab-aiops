#!/usr/bin/env bash
# Instala k3s añadiendo la IP de Tailscale al certificado del API server,
# para poder usar kubectl desde otros equipos de la red de Tailscale.
set -euo pipefail
TS_IP="$(tailscale ip -4)"
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="--tls-san ${TS_IP}" sh -
