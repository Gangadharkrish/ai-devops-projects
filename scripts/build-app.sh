#!/usr/bin/env bash
# Build and start the AI Kubernetes Agent app (project 01).
#
# Why not just "docker compose up --build"? In this codespace, pip can't reach
# pypi.org from Docker's default build network, so docker-compose.yml builds with
# "network: host". Compose builds through Bake, which refuses host networking
# unless it is allowed explicitly, so we run Bake ourselves with
# --allow=network.host, then start the already-built images.
#
# Usage (from anywhere):  ./scripts/build-app.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../01-k8s-troubleshooting-agent/app" && pwd)"
cd "$APP_DIR"

# The backend's container user gets your UID so it can write backend/data/ (history)
export APP_UID="${APP_UID:-$(id -u)}"

echo "==> Building images (backend, frontend) with host networking allowed"
# Reads build settings (context, args, network: host) and image names from docker-compose.yml
docker buildx bake --allow=network.host --load -f docker-compose.yml backend frontend

echo "==> Starting containers"
docker compose up -d

echo "==> Status"
docker compose ps
