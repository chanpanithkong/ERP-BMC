# ICT BMC SME-ERP (`ICTBMC-ERP-SRS-2026-001`)

Enterprise Resource Planning System for Small and Medium-sized Enterprises in the Kingdom of Cambodia (`Asia/Phnom_Penh`, English & Khmer Unicode, `USD` & `KHR`).

## Architecture
- **Frontend:** Next.js 14.2+ (App Router), React 18.3+, TypeScript (strict), Tailwind CSS, TanStack Query v5, TanStack Table v8, React Hook Form + Zod, Recharts, `next-intl` (`en` / `km` with `Noto Sans Khmer`), IndexedDB offline POS queue.
- **Backend:** Python 3.12+, FastAPI modular monolith (`/api/v1/`), Pydantic v2, SQLAlchemy 2.0 Async ORM, Alembic, `asyncpg`, Argon2id + 15m JWT + 7d rotating refresh cookies + TOTP MFA, 22 RBAC roles + Segregation of Duties (SoD), WeasyPrint (Khmer Unicode PDF), OpenPyXL (`.xlsx` export).
- **Data & Infrastructure:** PostgreSQL 16+ (`NUMERIC(19,4)` money / `NUMERIC(18,6)` quantities, immutable ledger triggers), Redis 7+, MinIO/S3, Nginx TLS reverse proxy, Docker Compose.

## Quick Start (Docker Compose)
```bash
cp .env.example .env
docker compose up --build -d
```
- Frontend: `http://localhost` (or `http://localhost:3000`)
- Backend OpenAPI Docs: `http://localhost:8000/docs`

## Local Development
### Backend
```bash
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Demo Credentials (Seeded on First Boot)
| Username | Password | Roles |
| --- | --- | --- |
| `admin` | `Admin@2026!` | Company Admin, Owner, Inv/Purch/Sales Mgr |
| `finance` | `Finance@2026!` | Finance Manager (Approvals, GL, Payroll Approval) |
| `accountant` | `Acct@2026!` | Accountant (GL, AR/AP, Invoices, Bills) |
| `cashier` | `Cashier@2026!` | Cashier (POS Shifts & Checkout) |
| `payroll` | `Payroll@2026!` | Payroll Officer (Cambodia ToS & NSSF Compute) |
