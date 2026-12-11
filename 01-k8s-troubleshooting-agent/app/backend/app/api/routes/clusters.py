from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import current_user
from app.kubernetes.clusters import ClusterError, list_clusters

router = APIRouter(tags=["clusters"], dependencies=[Depends(current_user)])


class Cluster(BaseModel):
    name: str  # kubeconfig context name
    current: bool  # kubectl's current context


class ClustersResponse(BaseModel):
    clusters: list[Cluster]
    current: str | None


@router.get("/clusters", response_model=ClustersResponse)
def clusters() -> ClustersResponse:
    """All Kubernetes clusters (kubeconfig contexts) the backend can investigate."""
    try:
        found = list_clusters()
    except ClusterError as exc:
        raise HTTPException(status_code=503, detail=exc.friendly.to_dict()) from exc
    return ClustersResponse(
        clusters=[Cluster(name=name, current=name == found.current) for name in found.contexts],
        current=found.current,
    )
