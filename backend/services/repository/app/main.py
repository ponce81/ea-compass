import logging
from typing import Annotated

from fastapi import Depends, FastAPI

from app.config import Settings, get_settings

settings = get_settings()
logging.basicConfig(level=settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="EA Compass – Repository Service",
    version="0.1.0",
    description="Capabilities, applications, data objects and technologies.",
    docs_url=None if settings.env == "prod" else "/docs",
    redoc_url=None if settings.env == "prod" else "/redoc",
)

logger.info("Starting repository service (env=%s)", settings.env)


@app.get("/health", tags=["ops"])
def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict[str, str]:
    """Liveness check for load balancers and monitoring."""
    return {"status": "ok", "service": "repository", "env": settings.env}
