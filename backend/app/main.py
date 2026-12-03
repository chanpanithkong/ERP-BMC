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
from app.modules.admin.router import router as admin_router
from app.modules.approvals.router import router as approvals_router
from app.modules.auth.router import iam_router, router as auth_router
from app.modules.crm.router import router as crm_router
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
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_exception_handler(ERPException, erp_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)


@app.middleware("http")
async def request_context_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


@app.get("/health/live", tags=["Health"])
async def health_live():
    return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}


@app.get("/health/ready", tags=["Health"])
async def health_ready():
    db_ok = False
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False
    redis_live = await redis_manager.is_redis_live()
    return {
        "status": "ready" if db_ok else "degraded",
        "database": "up" if db_ok else "down",
        "redis": "up" if redis_live else "fallback_in_memory",
    }


for router in [
    auth_router,
    iam_router,
    org_router,
    mdm_router,
    master_router,
    crm_router,
    crm_ops_router,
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
]:
    app.include_router(router, prefix=settings.API_V1_PREFIX)
