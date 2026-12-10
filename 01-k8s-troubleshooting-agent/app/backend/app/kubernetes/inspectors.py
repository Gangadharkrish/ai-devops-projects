"""One import point for every inspector in the investigation layer.

    from app.kubernetes.inspectors import inspect_pods, collect_logs, ...
"""

from app.kubernetes.deployments import inspect_deployments
from app.kubernetes.events import analyze_events
from app.kubernetes.logs import collect_logs
from app.kubernetes.network import inspect_network
from app.kubernetes.pods import inspect_pods

__all__ = ["inspect_pods", "collect_logs", "analyze_events", "inspect_deployments", "inspect_network"]
