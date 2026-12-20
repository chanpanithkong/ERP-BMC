import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import get_settings
from app.core.exceptions import (
    ERPException,
    erp_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.redis_client import redis_manager
from app.db.models import Base
from app.db.session import AsyncSessionLocal, engine
from app.modules.accounting.router import (
    cash_router,
    payables_router,
    receivables_router,
    router as accounting_router,
)
from app.modules.cambodia_tax import router as cambodia_tax_router
from app.modules.open_banking import router as open_banking_router
from app.modules.peachtree_importer import router as peachtree_importer_router
from app.modules.admin.router import router as admin_router
from app.modules.approvals.router import router as approvals_router
from app.modules.auth.router import iam_router, router as auth_router
from app.modules.crm.router import router as crm_router
from app.modules.customer_portal.router import router as customer_portal_router
from app.modules.dashboard.router import router as dashboard_router
from app.modules.docs_notify.router import router as docs_notify_router
from app.modules.expenses.router import router as expenses_router
from app.modules.fixed_assets.router import router as fixed_assets_router
from app.modules.inventory.router import router as inventory_router
from app.modules.manufacturing.router import router as mfg_router
from app.modules.mdm.router import router as mdm_router
from app.modules.org.router import router as org_router
from app.modules.payroll.router import hr_router, payroll_router
from app.modules.pos.router import router as pos_router
from app.modules.projects.router import router as projects_router
from app.modules.purchasing.router import router as purchasing_router
from app.modules.reports.router import router as reports_router
from app.modules.sales.router import router as sales_router
from app.modules.srs_endpoints import master_router, platform_router
from app.modules.srs_fin_routes import assets_router, fin_ext_router, workflow_router
from app.modules.srs_integrations import router as integrations_router
from app.modules.srs_ops_routes import crm_ops_router, ops_ext_router, pur_ops_router, sales_ops_router, warehouse_router
from app.seed import seed_initial_data

settings = get_settings()

_POSTGRES_SRS_STATEMENTS = [
    """INSERT INTO tenants (id, code, name, plan_code, status, max_companies, max_users, created_at, updated_at, version)
    VALUES ('00000000-0000-0000-0000-000000000001', 'DEFAULT', 'ICT BMC Default Enterprise Tenant', 'ENTERPRISE', 'ACTIVE', 25, 1000, NOW(), NOW(), 1)
    ON CONFLICT (id) DO NOTHING""",
    """UPDATE org_companies SET tenant_id = '00000000-0000-0000-0000-000000000001' WHERE tenant_id IS NULL""",
    """DO $$
    DECLARE rec RECORD;
    BEGIN
        FOR rec IN SELECT table_name FROM information_schema.columns WHERE table_schema = 'public' AND column_name = 'company_id'
        LOOP
            EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS tenant_id UUID DEFAULT ''00000000-0000-0000-0000-000000000001''', rec.table_name);
        END LOOP;
    END $$""",
    """ALTER TABLE sys_audit_logs ADD COLUMN IF NOT EXISTS prev_hash VARCHAR(64)""",
    """ALTER TABLE sys_audit_logs ADD COLUMN IF NOT EXISTS row_hash VARCHAR(64)""",
    """ALTER TABLE sys_idempotency_keys ADD COLUMN IF NOT EXISTS request_hash VARCHAR(64)""",
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure schema, SRS v1.0 columns, & seed data exist in development / container boot
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if conn.dialect.name == "postgresql":
                for stmt in _POSTGRES_SRS_STATEMENTS:
                    await conn.execute(text(stmt))
        async with AsyncSessionLocal() as db:
            await seed_initial_data(db)
    except Exception as exc:
        # Allow app import in test mode when DB is overridden via pytest fixtures
        print(f"[lifespan] DB bootstrap skipped/failed: {exc}")
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=f"ICT BMC SME-ERP ({settings.SRS_ID}) — Cambodia Bilingual (EN/KM), USD/KHR, Double-Entry GL, FIFO/WAC, POS & ToS/NSSF Payroll",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url="/docs",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(ERPException, erp_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


_METRICS: dict[str, int] = {"http_requests_total": 0, "http_5xx_total": 0}


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    _METRICS["http_requests_total"] += 1
    if response.status_code >= 500:
        _METRICS["http_5xx_total"] += 1
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


@app.get("/metrics", tags=["Health"])
async def prometheus_metrics():
    from fastapi.responses import PlainTextResponse
    from app.db.models import Base

    lines = [
        "# HELP erp_http_requests_total Total HTTP requests served",
        "# TYPE erp_http_requests_total counter",
        f"erp_http_requests_total {_METRICS['http_requests_total']}",
        "# HELP erp_http_5xx_total Total 5xx server responses",
        "# TYPE erp_http_5xx_total counter",
        f"erp_http_5xx_total {_METRICS['http_5xx_total']}",
        "# HELP erp_schema_tables_total Registered ORM database tables",
        "# TYPE erp_schema_tables_total gauge",
        f"erp_schema_tables_total {len(Base.metadata.tables)}",
    ]
    return PlainTextResponse("\n".join(lines) + "\n", media_type="text/plain; version=0.0.4")


@app.get("/health/live", tags=["Health"])
@app.get(f"{settings.API_V1_PREFIX}/health/live", tags=["Health"])
async def health_live():
    return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/health/ready", tags=["Health"])
@app.get(f"{settings.API_V1_PREFIX}/health/ready", tags=["Health"])
async def health_ready():
    import os
    from pathlib import Path
    from app.core.storage import check_minio_health

    db_ok = False
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False
    redis_live = await redis_manager.is_redis_live()
    minio_info = check_minio_health()

    backup_dir = Path(os.getenv("BACKUP_DIR", "/backups"))
    archives = sorted(backup_dir.glob("prod_*.dump.gz"), key=lambda p: p.stat().st_mtime, reverse=True) if backup_dir.is_dir() else []
    latest_archive = archives[0] if archives else None

    return {
        "status": "ready" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
        "redis": "up" if redis_live else "fallback_in_memory",
        "minio": minio_info["status"],
        "pg_backup": {
            "status": "up" if latest_archive else "pending",
            "archive_count": len(archives),
            "latest_file": latest_archive.name if latest_archive else None,
            "latest_size_bytes": latest_archive.stat().st_size if latest_archive else 0,
        },
    }


@app.get(f"{settings.API_V1_PREFIX}/system/health", tags=["Health"])
async def system_health_summary():
    """SRS Appendix A / srs-fullstack-builder Phase 2.3: Detailed system, MinIO, & pg_backup health."""
    ready = await health_ready()
    ready["registered_tables"] = len(Base.metadata.tables)
    ready["version"] = settings.APP_VERSION
    return ready


from app.core.deps import get_current_user as _get_current_user
from app.modules.admin.router import export_latest_backup as _export_latest_backup
from fastapi import Depends as _Depends


@app.get(f"{settings.API_V1_PREFIX}/system/backup/export", tags=["Health"])
async def system_backup_export(ctx=_Depends(_get_current_user)):
    """Stream latest compressed pg_dump (.dump.gz) archive."""
    return await _export_latest_backup(ctx=ctx)


for router in [
    auth_router,
    iam_router,
    org_router,
    mdm_router,
    master_router,
    crm_router,
    crm_ops_router,
    customer_portal_router,
    sales_router,
    sales_ops_router,
    purchasing_router,
    pur_ops_router,
    pos_router,
    inventory_router,
    warehouse_router,
    accounting_router,
    receivables_router,
    payables_router,
    cash_router,
    hr_router,
    payroll_router,
    expenses_router,
    approvals_router,
    workflow_router,
    fixed_assets_router,
    assets_router,
    mfg_router,
    projects_router,
    dashboard_router,
    reports_router,
    docs_notify_router,
    admin_router,
    platform_router,
    fin_ext_router,
    ops_ext_router,
    integrations_router,
    cambodia_tax_router,
    peachtree_importer_router,
    open_banking_router,
]:
    app.include_router(router, prefix=settings.API_V1_PREFIX)

from app.modules.srs_registry_router import _normalize_route_sig, build_srs_registry_router

_existing_sigs: set[tuple[str, str]] = set()
for _route in app.routes:
    _methods = getattr(_route, "methods", None)
    _path = getattr(_route, "path", "")
    if _methods and _path.startswith(settings.API_V1_PREFIX):
        for _m in _methods:
            if _m not in ("HEAD", "OPTIONS"):
                _existing_sigs.add(_normalize_route_sig(_m, _path))

app.include_router(build_srs_registry_router(_existing_sigs), prefix=settings.API_V1_PREFIX)
