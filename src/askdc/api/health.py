"""GET /health and GET /metrics — for probes and monitoring."""

from fastapi import APIRouter
from sqlalchemy import text

from askdc.db.engine import engine

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict[str, str]:
    """Basic alive check for k8s liveness probes."""
    return {"status": "ok", "app": "askdc"}


@router.get("/metrics")
async def metrics() -> dict[str, object]:
    """Database connection pool metrics and health."""
    metrics_data: dict[str, object] = {"status": "ok"}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        pool = engine.pool
        metrics_data.update(
            {
                "db_pool_size": pool.size(),  # type: ignore[attr-defined]
                "db_pool_checkedin": pool.checkedin(),  # type: ignore[attr-defined]
                "db_pool_checkedout": pool.checkedout(),  # type: ignore[attr-defined]
            }
        )
    except Exception as exc:
        metrics_data["status"] = "error"
        metrics_data["error"] = str(exc)
    return metrics_data
