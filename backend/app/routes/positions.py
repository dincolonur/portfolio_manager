from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
from ..database import get_db
from ..models import Account, Position
from ..schemas import PositionCreate, PositionUpdate, PositionResponse
from ..services.market_data import get_quotes

router = APIRouter(prefix="/api/accounts/{account_id}/positions", tags=["positions"])


def _enrich_positions(positions: List[Position]) -> List[Position]:
    """Refresh current prices via yfinance."""
    symbols = [p.symbol for p in positions if p.symbol]
    if not symbols:
        return positions
    quotes = get_quotes(symbols)
    for pos in positions:
        q = quotes.get(pos.symbol.upper(), {})
        if q.get("price"):
            pos.current_price = q["price"]
            pos.previous_close = q.get("previous_close")
            pos.last_price_update = datetime.utcnow()
    return positions


@router.get("/", response_model=List[PositionResponse])
def list_positions(account_id: int, refresh: bool = False, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    positions = db.query(Position).filter(
        Position.account_id == account_id, Position.is_active == True
    ).all()
    if refresh:
        positions = _enrich_positions(positions)
        db.commit()
    return positions


@router.post("/", response_model=PositionResponse)
def create_position(account_id: int, payload: PositionCreate, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    # Update existing position if same symbol
    existing = db.query(Position).filter(
        Position.account_id == account_id,
        Position.symbol == payload.symbol.upper(),
        Position.is_active == True
    ).first()
    if existing:
        # Weighted avg cost
        total_shares = existing.shares + payload.shares
        existing.avg_cost = (existing.shares * existing.avg_cost + payload.shares * payload.avg_cost) / total_shares
        existing.shares = total_shares
        db.commit()
        db.refresh(existing)
        return existing
    pos = Position(
        account_id=account_id,
        symbol=payload.symbol.upper(),
        name=payload.name,
        asset_type=payload.asset_type,
        shares=payload.shares,
        avg_cost=payload.avg_cost,
    )
    db.add(pos)
    db.commit()
    db.refresh(pos)
    return pos


@router.put("/{position_id}", response_model=PositionResponse)
def update_position(account_id: int, position_id: int, payload: PositionUpdate, db: Session = Depends(get_db)):
    pos = db.query(Position).filter(
        Position.id == position_id, Position.account_id == account_id
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")
    if payload.shares is not None:
        pos.shares = payload.shares
    if payload.avg_cost is not None:
        pos.avg_cost = payload.avg_cost
    if payload.name is not None:
        pos.name = payload.name
    db.commit()
    db.refresh(pos)
    return pos


@router.delete("/{position_id}")
def delete_position(account_id: int, position_id: int, db: Session = Depends(get_db)):
    pos = db.query(Position).filter(
        Position.id == position_id, Position.account_id == account_id
    ).first()
    if not pos:
        raise HTTPException(status_code=404, detail="Position not found")
    pos.is_active = False
    db.commit()
    return {"message": "Position removed"}
