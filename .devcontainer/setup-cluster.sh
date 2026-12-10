#!/usr/bin/env bash
# Installs kubectl + kind (if missing), then creates the local kind cluster
# and the 4 broken test apps. Safe to run many times: it skips whatever exists.
set -euo pipefail

CLUSTER=ai-agent
KIND_VERSION=v0.29.0
SCENARIOS=01-k8s-troubleshooting-agent/test-scenarios/broken-apps.yaml
# CPU type: x86_64 -> amd64, aarch64 -> arm64 (works on any Linux)
case "$(uname -m)" in
  aarch64|arm64) ARCH=arm64 ;;
  *) ARCH=amd64 ;;
esac

# 1. kubectl: the Kubernetes command-line tool (latest stable release)
if ! command -v kubectl >/dev/null 2>&1; then
  echo "Installing kubectl..."
  KUBECTL_VERSION=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
  curl -fsSLo /tmp/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/${ARCH}/kubectl"
  sudo install -m 0755 /tmp/kubectl /usr/local/bin/kubectl
fi

# 2. kind: runs a Kubernetes cluster inside Docker
if ! command -v kind >/dev/null 2>&1; then
  echo "Installing kind..."
  curl -fsSLo /tmp/kind "https://kind.sigs.k8s.io/dl/${KIND_VERSION}/kind-linux-${ARCH}"
  sudo install -m 0755 /tmp/kind /usr/local/bin/kind
fi

# 3. Wait for Docker to be ready (it starts together with the codespace)
for i in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 2; done

# 4. Create the cluster, or restart its node after a codespace restart
if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "kind cluster '$CLUSTER' already exists"
  docker start "${CLUSTER}-control-plane" >/dev/null 2>&1 || true
else
  kind create cluster --name "$CLUSTER" --wait 120s
fi

# 5. Deploy the 4 deliberately broken apps
kubectl apply -f "$SCENARIOS"
echo "Ready: cluster '$CLUSTER' with broken apps in namespace 'demo'"
