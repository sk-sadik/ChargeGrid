from contextlib import asynccontextmanager
import asyncio

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import DEFAULT_SECRET_KEY, get_settings
from app.api import api_router
from app.db.session import (
    close_mongo,
    db,
    init_db,
    is_db_ready,
    mark_db_ready,
    wait_for_db,
)
from app.api.websocket import manager
from app.api.simulator import seed_demo_data, simulator_loop, run_allocator_for_all_tenants
from app.api.allocator import run_allocator

settings = get_settings()

# Background tasks
allocator_task = None
simulator_task = None
db_bootstrap_task = None

# MongoDB startup resilience. The retry loop runs in the background so that the
# HTTP server can bind its port immediately (Render fails deploys when a port
# is not open quickly enough).
DB_STARTUP_RETRY_DELAY_SECONDS = 5


def _validate_production_settings() -> None:
    """Refuse to boot with the placeholder JWT secret outside development."""
    if (
        settings.app_env != "development"
        and settings.secret_key == DEFAULT_SECRET_KEY
    ):
        raise RuntimeError(
            "SECURITY ERROR: SECRET_KEY is still the default placeholder. "
            "Set a strong secret key via SECRET_KEY environment variable before "
            "running in production."
        )


async def _init_db_with_retry() -> None:
    """Create indexes, retrying until MongoDB is reachable."""
    attempt = 0
    while True:
        try:
            await init_db()
            mark_db_ready()
            if attempt:
                print(f"[Startup] MongoDB ready after {attempt} retries")
            return
        except asyncio.CancelledError:
            raise
        except Exception as e:
            attempt += 1
            print(
                f"[Startup] MongoDB init attempt {attempt} failed: {e} - "
                f"retrying in {DB_STARTUP_RETRY_DELAY_SECONDS}s..."
            )
            await asyncio.sleep(DB_STARTUP_RETRY_DELAY_SECONDS)


async def _bootstrap_database() -> None:
    """Initialize the database, then optionally seed demo data."""
    await _init_db_with_retry()

    if settings.should_seed_demo_data:
        try:
            if settings.app_env == "production":
                # Never wipe real production data on restart. Only seed a
                # brand-new (empty) database when seeding is explicitly enabled.
                if await db["tenants"].count_documents({}) > 0:
                    print(
                        "[Startup] Skipping demo seed: production database "
                        "already contains data"
                    )
                    return
            await seed_demo_data()
            # Run allocator once to set initial allocations
            await run_allocator_for_all_tenants()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[Startup] Demo seeding failed: {e}")


async def allocator_loop():
    """Run allocator every 60 seconds for all tenants."""
    await wait_for_db()
    while True:
        try:
            await asyncio.sleep(settings.allocator_interval_seconds)
            tenants = await db["tenants"].find().to_list(length=None)
            for tenant in tenants:
                try:
                    await run_allocator(tenant["tenant_id"])
                except Exception as e:
                    print(f"Allocator error for tenant {tenant['tenant_id']}: {e}")
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"Allocator loop error: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup - fail fast on insecure configuration before serving traffic.
    _validate_production_settings()

    global allocator_task, simulator_task, db_bootstrap_task

    # Database initialization runs in the background so uvicorn can bind its
    # port immediately. Render requires a listening port within a short window.
    db_bootstrap_task = asyncio.create_task(_bootstrap_database())
    allocator_task = asyncio.create_task(allocator_loop())
    if settings.enable_simulator:
        simulator_task = asyncio.create_task(simulator_loop())

    yield

    # Shutdown
    for task in (db_bootstrap_task, allocator_task, simulator_task):
        if task:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
    await close_mongo()


app = FastAPI(
    title=settings.app_name,
    description="Charge Grid - a grid-aware multi-tenant EV charging optimizer",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS configuration - explicit origins from settings (no "*" with credentials)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_allow_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    """Liveness probe: returns 200 as soon as the process is serving."""
    return {
        "status": "healthy",
        "db_ready": is_db_ready(),
        "allocator_running": allocator_task is not None and not allocator_task.done(),
        "simulator_running": simulator_task is not None and not simulator_task.done(),
        "ws_connections": sum(len(conns) for conns in manager.active_connections.values()),
    }


@app.get("/ready")
async def readiness_check(response: Response):
    """Readiness probe: 200 once MongoDB is reachable and indexes exist."""
    ready = is_db_ready()
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ready" if ready else "starting", "db_ready": ready}


@app.get("/")
async def root():
    return {
        "name": settings.app_name,
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
        "ready": "/ready",
    }
