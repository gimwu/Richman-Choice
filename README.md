# Richman's Choice

[中文文档 (Chinese)](README_CN.md)

> A web application for comparing returns across assets and asset groups.

---

## 1. Overview

**Richman's Choice** is an investment comparison tool for analyzing returns across individual assets and custom asset groups.

Current target assets include:

- China A-Shares
- US Equities
- BTC
- ETH
- (Future) funds and more asset classes

---

## 2. Core Features

- Compare returns across multiple individual assets
- Compare returns across custom asset groups
- Analyze performance across multiple time ranges (for example: 7D, 30D, YTD, 1Y, custom)
- Visualize normalized performance and return trends
- Extendable asset universe for future integrations (for example: funds, ETFs)

---

## 3. Tech Stack

### Frontend

- **Next.js (TypeScript)**
- **Tailwind CSS**
- **ECharts**
- **TanStack Query**

Why:

- Next.js provides robust routing and rendering capabilities
- TypeScript improves type safety for financial data processing
- ECharts is effective for financial visualizations
- TanStack Query improves data fetching and caching UX

### Backend

- **FastAPI (Python)**

Why:

- Python has strong ecosystem support for financial analytics
- FastAPI offers high productivity and solid performance
- Easy integration with multiple market data providers

### Database

- **PostgreSQL + TimescaleDB**

Why:

- Market price history is time-series by nature
- PostgreSQL handles relational data (users, groups, configs) well
- Great for analytics queries on historical data

### Supporting Components

- **Redis** for caching frequently requested analytics
- **APScheduler / Celery** for scheduled ingestion and metric updates

---

## 4. Architecture (High-Level)

1. Background jobs ingest market data from multiple sources into TimescaleDB
2. Backend services compute return metrics for assets and asset groups
3. Frontend consumes APIs and renders interactive comparison charts
4. Redis caches high-frequency computations for lower latency

---

## 5. MVP Scope

Suggested first release:

1. Ingest basic market data for A-Shares, US equities, BTC, and ETH
2. Create asset groups with manual weights
3. Compute and rank period returns
4. Render line-chart comparisons (asset vs asset group)
5. Provide practical filtering and date-range selection

---

## 6. Quick Start (Planned)

After project scaffolding is added, a typical startup flow may look like:

```bash
# frontend
cd frontend
pnpm install
pnpm dev

# backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

> Note: The repository is currently in the planning phase. Actual folders and commands will be updated during implementation.

---

## 7. Roadmap

- [ ] Design the core data model (assets, prices, groups, return snapshots)
- [ ] Implement ingestion jobs and persistence pipeline
- [ ] Build asset and group return APIs
- [ ] Deliver the frontend comparison MVP
- [ ] Add support for funds, ETFs, and more asset classes
- [ ] Add risk metrics (max drawdown, volatility, Sharpe ratio)

---

## 8. Vision

Make asset allocation comparison clearer and investment decisions more informed.

