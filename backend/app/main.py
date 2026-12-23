import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.database import (
    check_replica_set_support,
    close_client,
    ensure_indexes,
    get_db,
)
from app.routers import (
    admin,
    auth,
    customer,
    events,
    notifications,
    payments,
    provider,
    public,
    test_tools,
)
from app.services.events import event_broker
from app.services.notification_service import retry_failed_notifications

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


async def _notification_retry_loop() -> None:
    """Independent background worker that retries failed/pending notification deliveries."""
    interval = max(5, settings.NOTIFICATION_WORKER_INTERVAL_SECONDS)
    while True:
        await asyncio.sleep(interval)
        try:
            db = get_db()
            res = await run_in_threadpool(retry_failed_notifications, db, limit=50)
            if res.get("attempted", 0) > 0:
                logger.info("Notification retry worker processed: %s", res)
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.debug("Notification retry worker skipped cycle: %s", exc)


@asynccontextmanager
async def lifespan(app: FastAPI):
    event_broker.attach_loop(asyncio.get_running_loop())
    try:
        db = get_db()
        db.command("ping")
        check_replica_set_support()
        ensure_indexes(db)
    except Exception as exc:
        logger.warning(
            "MongoDB not reachable at startup (%s). API started in degraded mode until DB is up.",
            exc,
        )

    worker_task = asyncio.create_task(_notification_retry_loop())
    try:
        yield
    finally:
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass
        close_client()


app = FastAPI(
    title="Prowider API",
    description="Multi-service lead-generation and atomic distribution marketplace API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-Id"],
)

app.include_router(public.router)
app.include_router(auth.router)
app.include_router(customer.router)
app.include_router(provider.router)
app.include_router(admin.router)
app.include_router(notifications.router)
app.include_router(events.router)
app.include_router(payments.router)
app.include_router(test_tools.router)


@app.get("/")
def root():
    return {
        "name": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }
