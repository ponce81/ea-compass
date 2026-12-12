from fastapi import FastAPI

app = FastAPI(
    title="EA Compass – Repository Service",
    version="0.1.0",
    description="Capabilities, applications, data objects and technologies.",
)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness check for load balancers and monitoring."""
    return {"status": "ok", "service": "repository"}
