# AlphaTrade — Multi-Account Automated Trading Strategy Platform

Commercial-grade, production-ready multi-account automated trading strategy platform designed with strict multi-tenancy (`user_id` scoping) from day one.

Matches the 4-decoupled service architecture in the specification:
- **Frontend Web**: Next.js (App Router) + Tailwind CSS (Glassmorphism UI, Recharts analytics, dark theme)
- **Backend API**: FastAPI (Python) with JWT Authentication, AES-256 key encryption, and full CRUD
- **Execution Engine**: 24/7 Python Service with MetaApi (MT5 Gold/XAUUSD) & CCXT (BTC/Crypto), event-driven backtesting, bar-close signal guards, and RiskManager enforcement
- **Database & Queue**: PostgreSQL (via Supabase or local SQLite fallback) + Redis pub/sub queue

---

## Architecture Map

```
trading-platform/
├── frontend/            Next.js web application (Dashboard, Strategies, Accounts, Trade Log, Settings, Auth)
├── backend/             FastAPI REST API (Auth, Strategies, Accounts, Trades, Backtests, Risk limits)
├── execution-engine/    24/7 Python execution engine (MetaApi MT5, CCXT, RiskManager, Backtester, Strategies)
├── db/schema.sql        PostgreSQL relational schema (pgcrypto, multi-tenant user_id indexes)
├── tests/               Pytest automated unit & integration test suite
└── docker-compose.yml   Production multi-container orchestration
```

---

## Quick Start (Local Development)

### 1. Run Automated Test Suite
```bash
python tests/test_auth.py
python tests/test_strategies.py
python tests/test_risk_manager.py
python tests/test_execution_runner.py
```

### 2. Start Backend API
```bash
cd backend
uvicorn app.main:app --reload --port 8000
```
API Documentation available at `http://localhost:8000/docs`.

### 3. Start 24/7 Execution Engine Service
```bash
cd execution-engine
python runner.py
```

### 4. Start Next.js Web Frontend
```bash
cd frontend
npm install
npm run dev
```
Visit `http://localhost:3000/dashboard` or `http://localhost:3000/login`.

---

## Production Docker Deployment

```bash
docker-compose up --build -d
```
Orchestrates:
- **PostgreSQL**: Managed database (`5432`)
- **Redis**: Command queue & pub/sub (`6379`)
- **Backend API**: FastAPI server (`8000`)
- **Execution Engine**: Continuous VPS service
- **Frontend**: Next.js App (`3000`)
- **Nginx**: Reverse proxy (`80`)
