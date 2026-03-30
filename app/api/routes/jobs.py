from fastapi import APIRouter

from app.domain.schemas.job import JobDiscoveryRequest, JobDiscoveryResponse
from app.domain.services.discovery import DiscoveryCoordinator

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("/discover", response_model=JobDiscoveryResponse)
def discover_jobs(request: JobDiscoveryRequest) -> JobDiscoveryResponse:
    coordinator = DiscoveryCoordinator.default()
    return coordinator.discover(request)
