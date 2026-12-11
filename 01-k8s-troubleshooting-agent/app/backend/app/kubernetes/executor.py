"""Kubectl Executor: the ONE place that runs kubectl.

Every inspector calls `run_kubectl(...)` or `run_kubectl_json(...)` instead of
using subprocess directly. That keeps safety rules (read-only verbs, timeouts,
no shell) in a single spot.
"""

import json
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from loguru import logger

from app.core.config import get_settings

# The investigation layer only ever READS from the cluster.
# Anything that could change the cluster (apply, delete, scale, exec...) is refused.
ALLOWED_VERBS = {"get", "describe", "logs", "version", "cluster-info", "config"}
# "kubectl config" can also WRITE the kubeconfig, so only these read-only subcommands are allowed
ALLOWED_CONFIG_SUBCOMMANDS = {"get-contexts", "current-context"}

# The kubeconfig context (cluster) every kubectl call in this investigation uses.
# Set with `use_context(name)`; None = kubectl's current context.
# A ContextVar (not a global) so two investigations of different clusters never mix.
_kube_context: ContextVar[str | None] = ContextVar("kube_context", default=None)


@contextmanager
def use_context(name: str | None) -> Iterator[None]:
    """Run every kubectl call inside this block with `--context <name>`.

    `name` must already be validated against the kubeconfig (see app/kubernetes/clusters.py).
    """
    token = _kube_context.set(name)
    try:
        yield
    finally:
        _kube_context.reset(token)


def in_context(name: str | None, fn: Callable[[], object]) -> Callable[[], object]:
    """Wrap fn so it runs with `use_context(name)`, e.g. inside a worker thread."""

    def wrapper():
        with use_context(name):
            return fn()

    return wrapper

DEFAULT_TIMEOUT_SECONDS = 30


@dataclass
class KubectlResult:
    """Structured result of one kubectl call."""

    command: str  # human-readable command, for logs and debugging
    success: bool
    stdout: str = ""
    stderr: str = ""
    return_code: int | None = None
    error: str | None = None  # short, friendly error message when success is False


def _build_command(args: list[str]) -> list[str]:
    command = ["kubectl"]
    kubeconfig = get_settings().kubeconfig_path
    if kubeconfig:
        command += ["--kubeconfig", kubeconfig]
    context = _kube_context.get()
    if context and args[0] != "config":
        command += ["--context", context]
    # Fail fast if the API server does not answer
    command += ["--request-timeout=20s"]
    return command + args


def run_kubectl(args: list[str], timeout: int = DEFAULT_TIMEOUT_SECONDS) -> KubectlResult:
    """Run `kubectl <args>` safely and return a KubectlResult (never raises)."""
    readable = "kubectl " + " ".join(args)

    if (
        not args
        or args[0] not in ALLOWED_VERBS
        or (args[0] == "config" and (len(args) < 2 or args[1] not in ALLOWED_CONFIG_SUBCOMMANDS))
    ):
        logger.warning("Refused non read-only kubectl command: {}", readable)
        return KubectlResult(command=readable, success=False, error="Command not allowed (read-only verbs only)")

    logger.debug("Running: {}", readable)
    try:
        # A list of args + no shell=True means nothing can be injected into a shell
        completed = subprocess.run(
            _build_command(args),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        logger.error("kubectl is not installed or not on PATH")
        return KubectlResult(command=readable, success=False, error="kubectl not found on PATH")
    except subprocess.TimeoutExpired:
        logger.warning("kubectl timed out after {}s: {}", timeout, readable)
        return KubectlResult(command=readable, success=False, error=f"Timed out after {timeout}s")

    stderr = completed.stderr.strip()
    if completed.returncode != 0:
        logger.warning("kubectl failed (exit {}): {} -> {}", completed.returncode, readable, stderr[:300])
        return KubectlResult(
            command=readable,
            success=False,
            stdout=completed.stdout,
            stderr=stderr,
            return_code=completed.returncode,
            error=stderr.splitlines()[-1] if stderr else f"kubectl exited with code {completed.returncode}",
        )

    return KubectlResult(
        command=readable, success=True, stdout=completed.stdout, stderr=stderr, return_code=0
    )


def run_kubectl_json(args: list[str], timeout: int = DEFAULT_TIMEOUT_SECONDS) -> tuple[dict[str, Any] | None, str | None]:
    """Run a kubectl command with `-o json` and parse it.

    Returns (data, error). Exactly one of them is None.
    """
    result = run_kubectl(args + ["-o", "json"], timeout=timeout)
    if not result.success:
        return None, result.error
    try:
        return json.loads(result.stdout), None
    except json.JSONDecodeError:
        logger.warning("kubectl returned invalid JSON for: {}", result.command)
        return None, "kubectl returned invalid JSON"


def namespace_args(namespace: str | None) -> list[str]:
    """`-n <ns>` for one namespace, or `-A` for all namespaces."""
    return ["-n", namespace] if namespace else ["-A"]
