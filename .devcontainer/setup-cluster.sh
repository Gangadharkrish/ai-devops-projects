#!/usr/bin/env bash
# Creates the local kind cluster and the 4 broken test apps.
# Safe to run many times: it skips whatever already exists.
set -euo pipefail

CLUSTER=ai-agent
SCENARIOS=01-k8s-troubleshooting-agent/test-scenarios/broken-apps.yaml

# Wait for Docker to be ready (it starts together with the codespace)
for i in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 2; done

if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "kind cluster '$CLUSTER' already exists"
  # After a codespace restart the node container may be stopped
  docker start "${CLUSTER}-control-plane" >/dev/null 2>&1 || true
else
  kind create cluster --name "$CLUSTER" --wait 120s
fi

kubectl apply -f "$SCENARIOS"
echo "Ready: cluster '$CLUSTER' with broken apps in namespace 'demo'"
