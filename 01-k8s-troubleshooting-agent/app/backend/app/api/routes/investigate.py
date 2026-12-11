from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.api.deps import current_user
from app.core.friendly_errors import from_kubectl_errors
from app.kubernetes.clusters import ClusterError, resolve_cluster
from app.kubernetes.executor import use_context
from app.models.investigation import NAMESPACE_PATTERN, InvestigateRequest, InvestigateResponse
from app.services import history_service
from app.services.diagnosis_service import cluster_unreachable, diagnose
from app.services.investigation_service import run_investigation, section_errors
from app.services.stream_service import investigation_events

router = APIRouter(tags=["investigation"], dependencies=[Depends(current_user)])

# First line of defence for ?cluster= (kubectl context names: letters, digits, - _ . : @ /).
# The real check is that the name is one of the kubeconfig contexts (resolve_cluster).
CLUSTER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:@/-]*$"


def cluster_query():
    return Query(
        default=None,
        max_length=200,
        pattern=CLUSTER_PATTERN,
        description="kubeconfig context to investigate (see GET /clusters). Default: the current context.",
    )


# A plain `def` (not async): kubectl and LLM calls block, so FastAPI runs this in a worker thread
@router.post("/investigate", response_model=InvestigateResponse)
def investigate(request: InvestigateRequest | None = None, cluster: str | None = cluster_query()) -> InvestigateResponse:
    """Collect Kubernetes evidence, then ask the AI agent for a root cause diagnosis."""
    request = request or InvestigateRequest()
    try:
        context = resolve_cluster(cluster)
    except ClusterError as exc:
        history_service.save_failure(cluster or "unknown", request.namespace, exc.friendly.title)
        status = 400 if exc.friendly.code in ("unknown_context", "no_current_context") else 503
        raise HTTPException(status_code=status, detail=exc.friendly.to_dict()) from exc

    with use_context(context):  # every kubectl call below gets --context <context>
        investigation = run_investigation(request.namespace)
    errors = section_errors(investigation)

    if cluster_unreachable(errors):
        friendly = from_kubectl_errors(errors)
        history_service.save_failure(context, request.namespace, friendly.title)
        raise HTTPException(status_code=503, detail={**friendly.to_dict(), "errors": errors})

    response = diagnose(investigation, errors, run_ai=request.analyze, cluster=context)
    history_service.save_result(response, context)
    return response


@router.get("/investigate/stream")
async def investigate_stream(
    namespace: str | None = Query(default=None, max_length=63, pattern=NAMESPACE_PATTERN),
    cluster: str | None = cluster_query(),
) -> StreamingResponse:
    """Run an investigation and stream progress as Server-Sent Events."""
    return StreamingResponse(
        investigation_events(namespace, cluster),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
