from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ── Account ──────────────────────────────────────────────────────────────────

class AccountCreate(BaseModel):
    name: str
    broker: str  # robinhood | etrade | fidelity_csv | manual

class AccountUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None

class AccountResponse(BaseModel):
    id: int
    name: str
    broker: str
    is_active: bool
    last_synced_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


# ── Position ─────────────────────────────────────────────────────────────────

class PositionCreate(BaseModel):
    symbol: str
    name: Optional[str] = None
    asset_type: str = "stock"
    shares: float
    avg_cost: float

class PositionUpdate(BaseModel):
    shares: Optional[float] = None
    avg_cost: Optional[float] = None
    name: Optional[str] = None

class PositionResponse(BaseModel):
    id: int
    account_id: int
    symbol: str
    name: Optional[str]
    asset_type: str
    shares: float
    avg_cost: float
    current_price: Optional[float]
    previous_close: Optional[float]
    market_value: float
    cost_basis: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    daily_pnl: float
    daily_pnl_pct: float
    last_price_update: Optional[datetime]

    class Config:
        from_attributes = True


# ── Transaction ───────────────────────────────────────────────────────────────

class TransactionCreate(BaseModel):
    symbol: str
    transaction_type: str  # buy | sell | dividend
    asset_type: str = "stock"
    shares: float
    price: float
    total_amount: float
    fees: float = 0
    realized_pnl: Optional[float] = None
    notes: Optional[str] = None
    transaction_date: datetime

class TransactionResponse(BaseModel):
    id: int
    account_id: int
    symbol: str
    transaction_type: str
    asset_type: str
    shares: float
    price: float
    total_amount: float
    fees: float
    realized_pnl: Optional[float]
    notes: Optional[str]
    transaction_date: datetime
    created_at: datetime

    class Config:
        from_attributes = True


# ── Portfolio Summary ─────────────────────────────────────────────────────────

class AccountSummary(BaseModel):
    account_id: int
    account_name: str
    broker: str
    total_value: float
    total_cost: float
    total_unrealized_pnl: float
    total_unrealized_pnl_pct: float
    total_daily_pnl: float
    total_daily_pnl_pct: float
    position_count: int
    positions: List[PositionResponse]

class PortfolioSummary(BaseModel):
    total_value: float
    total_cost: float
    total_unrealized_pnl: float
    total_unrealized_pnl_pct: float
    total_daily_pnl: float
    total_daily_pnl_pct: float
    accounts: List[AccountSummary]


# ── Snapshot ──────────────────────────────────────────────────────────────────

class SnapshotResponse(BaseModel):
    snapshot_date: datetime
    total_value: float
    account_id: int

    class Config:
        from_attributes = True


# ── Broker Auth ───────────────────────────────────────────────────────────────

class RobinhoodCredentials(BaseModel):
    username: str
    password: str
    mfa_code: Optional[str] = None

class ETradeOAuthInit(BaseModel):
    consumer_key: str
    consumer_secret: str

class ETradeOAuthCallback(BaseModel):
    account_id: int
    oauth_verifier: str
