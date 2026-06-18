# 📈 Portfolio Manager

A self-hosted, dark-themed stock portfolio tracker web app. Connect your brokerage accounts, view live positions, track P&L, and monitor your portfolio performance — all from a single dashboard.

**Deployable to Railway in one click.**

---

## Features

- **Live Portfolio Dashboard** — total value, daily P&L, total return, across all accounts in one view
- **Per-Account Holdings Table** — symbol, shares, avg cost, current price, market value, daily and total P&L with color-coded badges
- **Performance Chart** — portfolio value history over 1M / 3M / 6M / 1Y / 2Y
- **Transaction History** — full buy/sell/dividend log across all accounts
- **Multi-Account Support** — group positions by brokerage, see combined totals
- **Broker Connections**
  - **E*TRADE** — official OAuth API (Consumer Key + Secret)
  - **Robinhood** — unofficial API via `robin_stocks` (email + password)
  - **Fidelity** — CSV import (positions + transaction history)
  - **Manual** — add any position by hand
- **Market Status Indicator** — shows NYSE open/closed based on ET time
- **Prices via Yahoo Finance** — free, no API key needed, ~15min delayed during market hours

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12 + FastAPI |
| Database | SQLite (local) / PostgreSQL (Railway) |
| ORM | SQLAlchemy 2.0 |
| Market Data | yfinance (Yahoo Finance) |
| Robinhood | robin_stocks |
| E*TRADE | requests-oauthlib (OAuth 1.0a) |
| Frontend | Vanilla JS + Chart.js |
| Deployment | Docker + Railway |

---

## Local Development

### Prerequisites

- Python 3.10+
- pip

### Setup

```bash
# 1. Clone the repo
git clone https://github.com/your-username/portfolio_manager.git
cd portfolio_manager

# 2. Create virtual environment
cd backend
python -m venv .venv
source .venv/bin/activate      # macOS/Linux
# .venv\Scripts\activate       # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up environment
cp ../.env.example .env
# Edit .env if needed (SQLite is the default, no changes required for local dev)

# 5. Start the server
uvicorn main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser.

The SQLite database (`portfolio.db`) is created automatically on first run inside `backend/`.

---

## Broker Setup

### E*TRADE (OAuth — recommended)

E*TRADE provides an official developer API. No email/password required.

**Step 1 — Get API credentials (free)**

1. Go to [developer.etrade.com](https://developer.etrade.com) and create a developer account
2. Click **Get API Key** → create a new application
3. Start with **Sandbox** for testing, request **Production** when ready
4. Note your **Consumer Key** and **Consumer Secret**

> Production access is typically approved the same day you request it.

**Step 2 — Connect in the app**

1. In the sidebar, click **+ Add Account** → name it (e.g. "E*TRADE Brokerage") → select **E*TRADE**
2. Go to **Connections** in the sidebar → click **Sync** on that account
3. Enter your Consumer Key and Consumer Secret → click **Get Authorization URL**
4. Click the generated link — it opens E*TRADE's login page
5. Log in to E*TRADE and authorize the app — they give you a **verifier code**
6. Paste the verifier code back into the app → click **Connect**

**Step 3 — Import positions**

After connecting, click **Sync** again. The app will call E*TRADE's portfolio API and import all positions and recent transactions automatically.

> Note: E*TRADE OAuth tokens expire after 24 hours of inactivity. You'll need to re-authorize periodically.

---

### Robinhood

Robinhood has no official public API for retail users. The `robin_stocks` library accesses their private mobile API using your login credentials.

1. Add Account → select **Robinhood**
2. Click **Sync** → enter your email and password
3. If you have 2FA enabled, enter your MFA code when prompted
4. Positions and order history are imported automatically

> Your credentials are sent directly to Robinhood's API and are never stored in the database.

---

### Fidelity (CSV Import)

Fidelity does not provide a public API. You export data as CSV directly from the Fidelity website.

**Export Positions:**
1. Log in to Fidelity → **Accounts & Trade → Portfolio**
2. Click the download/export icon → **Export to CSV**

**Export Transactions:**
1. Log in to Fidelity → **Accounts & Trade → History**
2. Set your date range → click the download icon → **Export to CSV**

**Import in the app:**
1. Add Account → select **Fidelity (CSV Import)**
2. Click **Sync** → upload your positions CSV and/or transactions CSV
3. The app parses and imports all rows automatically

---

### Manual

Select **Manual** when adding an account to enter positions by hand. Use the **+ Position** button to add each holding with symbol, shares, and average cost. Current prices are fetched automatically from Yahoo Finance.

---

## Deploy to Railway

### One-click deploy

1. Push this repo to GitHub
2. Go to [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
3. Select your repository
4. Add a **PostgreSQL** plugin from the Railway dashboard (Railway auto-sets `DATABASE_URL`)
5. Railway detects the `Dockerfile` and builds automatically
6. Your app is live at the generated `*.up.railway.app` URL

### Environment Variables on Railway

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | Set automatically by Railway PostgreSQL plugin | — |
| `SECRET_KEY` | Random string for security | `change-me` |
| `PORT` | Set automatically by Railway | `8000` |

> Railway injects `DATABASE_URL` automatically when you add the PostgreSQL plugin. You don't need to set it manually.

### Manual Railway config

If you prefer not to use the Dockerfile, you can use a **Nixpacks** build:

```toml
# railway.toml
[build]
builder = "NIXPACKS"

[deploy]
startCommand = "cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT"
```

---

## API Reference

The FastAPI backend auto-generates interactive docs at:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

### Key Endpoints

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/portfolio/summary` | Full portfolio summary with live prices |
| `GET` | `/api/portfolio/history` | Daily value snapshots for charting |
| `GET` | `/api/accounts/` | List all accounts |
| `POST` | `/api/accounts/` | Create a new account |
| `GET` | `/api/accounts/{id}/positions/` | List positions for an account |
| `POST` | `/api/accounts/{id}/positions/` | Add a position manually |
| `GET` | `/api/accounts/{id}/transactions/` | List transactions |
| `POST` | `/api/brokers/etrade/auth-init` | Start E*TRADE OAuth flow |
| `POST` | `/api/brokers/etrade/auth-complete/{id}` | Complete E*TRADE OAuth |
| `POST` | `/api/brokers/etrade/sync/{id}` | Sync E*TRADE positions |
| `POST` | `/api/brokers/robinhood/sync/{id}` | Sync Robinhood positions |
| `POST` | `/api/brokers/fidelity/import-positions/{id}` | Import Fidelity positions CSV |
| `POST` | `/api/brokers/fidelity/import-transactions/{id}` | Import Fidelity transactions CSV |

---

## Project Structure

```
portfolio_manager/
├── backend/
│   ├── main.py                          FastAPI app entry point
│   ├── requirements.txt
│   └── app/
│       ├── database.py                  SQLAlchemy engine + session
│       ├── models.py                    Account, Position, Transaction, Snapshot
│       ├── schemas.py                   Pydantic request/response schemas
│       ├── routes/
│       │   ├── accounts.py              Account CRUD
│       │   ├── positions.py             Position CRUD + price refresh
│       │   ├── transactions.py          Transaction history
│       │   ├── portfolio.py             Summary, history, price chart data
│       │   └── brokers.py              Sync endpoints for all brokers
│       └── services/
│           ├── market_data.py           Yahoo Finance price fetching
│           └── brokers/
│               ├── robinhood.py         robin_stocks integration
│               ├── etrade.py            E*TRADE OAuth 1.0a API client
│               └── fidelity_csv.py      Fidelity CSV parser
├── frontend/
│   ├── index.html                       Single-page app shell + modals
│   └── static/
│       ├── css/style.css                Dark theme stylesheet
│       └── js/app.js                    Dashboard, chart, broker flows
├── Dockerfile                           Railway / Docker deployment
├── railway.toml                         Railway configuration
├── .env.example                         Environment variable template
└── README.md
```

---

## Database Schema

```
accounts          id, name, broker, is_active, credentials, last_synced_at
positions         id, account_id, symbol, shares, avg_cost, current_price, ...
transactions      id, account_id, symbol, type, shares, price, date, realized_pnl
portfolio_snapshots  id, account_id, snapshot_date, total_value
```

---

## Roadmap

- [ ] Schwab / TD Ameritrade OAuth integration
- [ ] Alpaca API key integration (no email/password)
- [ ] Options positions support
- [ ] Dividend tracking
- [ ] Cost basis methods (FIFO / LIFO / specific lot)
- [ ] Export portfolio to CSV/Excel
- [ ] Email / Slack daily P&L digest
- [ ] Mobile-responsive layout

---

## License

MIT
