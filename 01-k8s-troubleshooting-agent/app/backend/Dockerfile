# Small official Python image
FROM python:3.12-slim

# Don't write .pyc files; print logs straight away (no buffering)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /code

# Build-time only: make downloads (curl for kubectl, pip) use the classic TLS key
# exchange (X25519 / P-256). OpenSSL 3.5's default post-quantum handshake sends a
# bigger first packet that some networks (e.g. this codespace, MTU problem) drop,
# so downloads hang. An ARG (not ENV) is set during RUN steps only: the running
# app keeps OpenSSL's defaults. Disable with --build-arg OPENSSL_CONF=/usr/lib/ssl/openssl.cnf
RUN printf 'openssl_conf = c\n[c]\nssl_conf = s\n[s]\nsystem_default = d\n[d]\nGroups = X25519:P-256:P-384\n' \
    > /etc/ssl/openssl-build-classic-tls.cnf
ARG OPENSSL_CONF=/etc/ssl/openssl-build-classic-tls.cnf

# kubectl: the investigation layer shells out to it (read-only commands).
# Keep the version within +/-1 minor of the cluster (kind cluster runs v1.31).
ARG KUBECTL_VERSION=v1.31.4
# Set automatically by Docker BuildKit (amd64 / arm64)
ARG TARGETARCH=amd64
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && curl -fsSLo /usr/local/bin/kubectl "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/${TARGETARCH}/kubectl" \
    && curl -fsSLo /tmp/kubectl.sha256 "https://dl.k8s.io/release/${KUBECTL_VERSION}/bin/linux/${TARGETARCH}/kubectl.sha256" \
    && echo "$(cat /tmp/kubectl.sha256)  /usr/local/bin/kubectl" | sha256sum --check \
    && chmod +x /usr/local/bin/kubectl \
    && rm /tmp/kubectl.sha256 \
    && apt-get purge -y curl && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

# Install dependencies first so Docker can cache this layer
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code
COPY app ./app

# Run as a non-root user (safer). UID 1000 matches the host user that owns
# ~/.kube/config (mode 600), so the mounted kubeconfig is readable.
ARG APP_UID=1000
RUN useradd --create-home --uid ${APP_UID} appuser \
    && mkdir -p /code/data && chown appuser:appuser /code/data
USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
