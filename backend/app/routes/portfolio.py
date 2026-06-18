from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime, timedelta
from ..database import get_db
from ..models import Account, Position, PortfolioSnapshot
from ..schemas import PortfolioSummary, AccountSummary, PositionResponse, SnapshotResponse
from ..services.market_data import get_quotes, get_price_history

router = APIRouter(prefix="/api/portfolio", tags=["portfolio"])


def _build_position_response(pos: Position) -> dict:
    return {
        "id": pos.id,
        "account_id": pos.account_id,
        "symbol": pos.symbol,
        "name": pos.name,
        "asset_type": pos.asset_type,
        "shares": pos.shares,
        "avg_cost": pos.avg_cost,
        "current_price": pos.current_price,
        "previous_close": pos.previous_close,
        "market_value": pos.market_value,
        "cost_basis": pos.cost_basis,
        "unrealized_pnl": pos.unrealized_pnl,
        "unrealized_pnl_pct": pos.unrealized_pnl_pct,
        "daily_pnl": pos.daily_pnl,
        "daily_pnl_pct": pos.daily_pnl_pct,
        "last_price_update": pos.last_price_update,
    }


@router.get("/summary")
def get_portfolio_summary(db: Session = Depends(get_db)):
    """Get full portfolio summary across all active accounts with refreshed prices."""
    accounts = db.query(Account).filter(Account.is_active == True).all()
    if not accounts:
        return {
            "total_value": 0, "total_cost": 0,
            "total_unrealized_pnl": 0, "total_unrealized_pnl_pct": 0,
            "total_daily_pnl": 0, "total_daily_pnl_pct": 0,
            "accounts": []
        }

    # Collect all symbols across all accounts
    all_positions = []
    for acct in accounts:
        positions = db.query(Position).filter(
            Position.account_id == acct.id, Position.is_active == True
        ).all()
        all_positions.extend(positions)

    all_symbols = list(set(p.symbol for p in all_positions if p.symbol))
    quotes = get_quotes(all_symbols) if all_symbols else {}

    # Update prices in DB
    for pos in all_positions:
        q = quotes.get(pos.symbol.upper(), {})
        if q.get("price"):
            pos.current_price = q["price"]
            pos.previous_close = q.get("previous_close")
            pos.last_price_update = datetime.utcnow()
    db.commit()

    # Build account summaries
    account_summaries = []
    total_value = 0
    total_cost = 0
    total_daily_pnl = 0

    for acct in accounts:
        positions = [p for p in all_positions if p.account_id == acct.id]
        acct_value = sum(p.market_value for p in positions)
        acct_cost = sum(p.cost_basis for p in positions)
        acct_unrealized = acct_value - acct_cost
        acct_unrealized_pct = (acct_unrealized / acct_cost * 100) if acct_cost else 0
        acct_daily = sum(p.daily_pnl for p in positions)
        prev_value = acct_value - acct_daily
        acct_daily_pct = (acct_daily / prev_value * 100) if prev_value else 0

        account_summaries.append({
            "account_id": acct.id,
            "account_name": acct.name,
            "broker": acct.broker,
            "total_value": round(acct_value, 2),
            "total_cost": round(acct_cost, 2),
            "total_unrealized_pnl": round(acct_unrealized, 2),
            "total_unrealized_pnl_pct": round(acct_unrealized_pct, 2),
            "total_daily_pnl": round(acct_daily, 2),
            "total_daily_pnl_pct": round(acct_daily_pct, 2),
            "position_count": len(positions),
            "positions": [_build_position_response(p) for p in sorted(positions, key=lambda x: x.symbol)],
        })

        total_value += acct_value
        total_cost += acct_cost
        total_daily_pnl += acct_daily

    total_unrealized = total_value - total_cost
    total_unrealized_pct = (total_unrealized / total_cost * 100) if total_cost else 0
    prev_total = total_value - total_daily_pnl
    total_daily_pct = (total_daily_pnl / prev_total * 100) if prev_total else 0

    # Save daily snapshot
    _save_snapshot(db, accounts, account_summaries)

    return {
        "total_value": round(total_value, 2),
        "total_cost": round(total_cost, 2),
        "total_unrealized_pnl": round(total_unrealized, 2),
        "total_unrealized_pnl_pct": round(total_unrealized_pct, 2),
        "total_daily_pnl": round(total_daily_pnl, 2),
        "total_daily_pnl_pct": round(total_daily_pct, 2),
        "accounts": account_summaries,
        "last_updated": datetime.utcnow().isoformat(),
    }


def _save_snapshot(db: Session, accounts, summaries):
    today = datetime.utcnow().date()
    for acct, summary in zip(accounts, summaries):
        existing = db.query(PortfolioSnapshot).filter(
            PortfolioSnapshot.account_id == acct.id,
            PortfolioSnapshot.snapshot_date >= datetime.combine(today, datetime.min.time())
        ).first()
        if not existing:
            snap = PortfolioSnapshot(
                account_id=acct.id,
                snapshot_date=datetime.utcnow(),
                total_value=summary["total_value"],
                total_cost=summary["total_cost"],
            )
            db.add(snap)
    db.commit()


@router.get("/history")
def get_portfolio_history(account_id: int = None, days: int = 365, db: Session = Depends(get_db)):
    """Return daily portfolio value snapshots for charting."""
    cutoff = datetime.utcnow() - timedelta(days=days)
    query = db.query(PortfolioSnapshot).filter(PortfolioSnapshot.snapshot_date >= cutoff)
    if account_id:
        query = query.filter(PortfolioSnapshot.account_id == account_id)
    snapshots = query.order_by(PortfolioSnapshot.snapshot_date).all()

    # Group by date
    by_date = {}
    for s in snapshots:
        date_key = s.snapshot_date.date().isoformat()
        if date_key not in by_date:
            by_date[date_key] = 0
        by_date[date_key] += s.total_value

    return [{"date": k, "value": round(v, 2)} for k, v in sorted(by_date.items())]


@router.get("/price-history/{symbol}")
def get_symbol_history(symbol: str, period: str = "1y"):
    """Get OHLCV price history for a symbol."""
    return get_price_history(symbol.upper(), period)
