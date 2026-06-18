"""
Broker connection & sync routes.
"""
import json
import logging
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Account, Position, Transaction
from ..schemas import RobinhoodCredentials, ETradeOAuthInit, ETradeOAuthCallback
from ..services.brokers import robinhood as rh_svc
from ..services.brokers import etrade as et_svc
from ..services.brokers import fidelity_csv as fid_svc

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/brokers", tags=["brokers"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _upsert_positions(db: Session, account_id: int, raw_positions: list):
    """Bulk-upsert positions from a broker sync."""
    # Deactivate old positions first
    db.query(Position).filter(Position.account_id == account_id).update({"is_active": False})
    for p in raw_positions:
        sym = (p.get("symbol") or "").upper()
        if not sym:
            continue
        existing = db.query(Position).filter(
            Position.account_id == account_id, Position.symbol == sym
        ).first()
        if existing:
            existing.shares = p.get("shares", existing.shares)
            existing.avg_cost = p.get("avg_cost", existing.avg_cost)
            existing.name = p.get("name", existing.name)
            existing.is_active = True
        else:
            pos = Position(
                account_id=account_id,
                symbol=sym,
                name=p.get("name"),
                asset_type=p.get("asset_type", "stock"),
                shares=p.get("shares", 0),
                avg_cost=p.get("avg_cost", 0),
            )
            db.add(pos)
    db.commit()


def _upsert_transactions(db: Session, account_id: int, raw_transactions: list):
    """Bulk-upsert transactions, avoiding duplicates by broker_transaction_id."""
    for t in raw_transactions:
        broker_id = t.get("broker_transaction_id")
        if broker_id:
            exists = db.query(Transaction).filter(
                Transaction.account_id == account_id,
                Transaction.broker_transaction_id == str(broker_id)
            ).first()
            if exists:
                continue
        date_val = t.get("transaction_date")
        if isinstance(date_val, str):
            try:
                date_val = datetime.fromisoformat(date_val.replace("Z", "+00:00"))
            except Exception:
                date_val = datetime.utcnow()
        txn = Transaction(
            account_id=account_id,
            symbol=(t.get("symbol") or "").upper(),
            transaction_type=t.get("transaction_type", ""),
            asset_type=t.get("asset_type", "stock"),
            shares=float(t.get("shares", 0)),
            price=float(t.get("price", 0)),
            total_amount=float(t.get("total_amount", 0)),
            fees=float(t.get("fees", 0)),
            realized_pnl=t.get("realized_pnl"),
            notes=t.get("notes"),
            transaction_date=date_val,
            broker_transaction_id=broker_id,
        )
        db.add(txn)
    db.commit()


# ── Robinhood ─────────────────────────────────────────────────────────────────

@router.post("/robinhood/sync/{account_id}")
def sync_robinhood(account_id: int, creds: RobinhoodCredentials, db: Session = Depends(get_db)):
    """Connect & sync Robinhood positions + transactions."""
    account = db.query(Account).filter(Account.id == account_id, Account.broker == "robinhood").first()
    if not account:
        raise HTTPException(status_code=404, detail="Robinhood account not found")
    try:
        positions = rh_svc.get_positions(creds.username, creds.password, creds.mfa_code)
        transactions = rh_svc.get_transactions(creds.username, creds.password, creds.mfa_code)
        _upsert_positions(db, account_id, positions)
        _upsert_transactions(db, account_id, transactions)
        account.last_synced_at = datetime.utcnow()
        db.commit()
        return {"synced": True, "positions": len(positions), "transactions": len(transactions)}
    except Exception as e:
        logger.error(f"Robinhood sync error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


# ── E*TRADE ───────────────────────────────────────────────────────────────────

@router.post("/etrade/auth-init")
def etrade_auth_init(payload: ETradeOAuthInit):
    """Step 1: Get E*TRADE OAuth request token and authorization URL."""
    try:
        result = et_svc.get_request_token(payload.consumer_key, payload.consumer_secret)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/etrade/auth-complete/{account_id}")
def etrade_auth_complete(
    account_id: int,
    consumer_key: str = Form(...),
    consumer_secret: str = Form(...),
    oauth_token: str = Form(...),
    oauth_token_secret: str = Form(...),
    verifier: str = Form(...),
    db: Session = Depends(get_db),
):
    """Step 2: Exchange verifier for E*TRADE access token and save it."""
    account = db.query(Account).filter(Account.id == account_id, Account.broker == "etrade").first()
    if not account:
        raise HTTPException(status_code=404, detail="E*TRADE account not found")
    try:
        tokens = et_svc.get_access_token(
            consumer_key, consumer_secret, oauth_token, oauth_token_secret, verifier
        )
        # Store credentials encrypted as JSON (in production, use proper encryption)
        creds = {
            "consumer_key": consumer_key,
            "consumer_secret": consumer_secret,
            "access_token": tokens["access_token"],
            "access_token_secret": tokens["access_token_secret"],
        }
        account.credentials_encrypted = json.dumps(creds)
        account.access_token = tokens["access_token"]
        db.commit()
        return {"authenticated": True}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/etrade/sync/{account_id}")
def sync_etrade(account_id: int, etrade_account_key: str, db: Session = Depends(get_db)):
    """Sync positions and transactions from E*TRADE."""
    account = db.query(Account).filter(Account.id == account_id, Account.broker == "etrade").first()
    if not account or not account.credentials_encrypted:
        raise HTTPException(status_code=400, detail="E*TRADE account not authenticated")
    try:
        creds = json.loads(account.credentials_encrypted)
        positions = et_svc.get_portfolio(
            creds["consumer_key"], creds["consumer_secret"],
            creds["access_token"], creds["access_token_secret"],
            etrade_account_key
        )
        transactions = et_svc.get_transactions_etrade(
            creds["consumer_key"], creds["consumer_secret"],
            creds["access_token"], creds["access_token_secret"],
            etrade_account_key
        )
        _upsert_positions(db, account_id, positions)
        _upsert_transactions(db, account_id, transactions)
        account.last_synced_at = datetime.utcnow()
        db.commit()
        return {"synced": True, "positions": len(positions), "transactions": len(transactions)}
    except Exception as e:
        logger.error(f"E*TRADE sync error: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/etrade/accounts/{account_id}")
def list_etrade_accounts(account_id: int, db: Session = Depends(get_db)):
    """List E*TRADE sub-accounts for a connected account."""
    account = db.query(Account).filter(Account.id == account_id, Account.broker == "etrade").first()
    if not account or not account.credentials_encrypted:
        raise HTTPException(status_code=400, detail="E*TRADE account not authenticated")
    try:
        creds = json.loads(account.credentials_encrypted)
        return et_svc.get_accounts(
            creds["consumer_key"], creds["consumer_secret"],
            creds["access_token"], creds["access_token_secret"]
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── Fidelity CSV ──────────────────────────────────────────────────────────────

@router.post("/fidelity/import-positions/{account_id}")
async def import_fidelity_positions(
    account_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload Fidelity portfolio CSV to import positions."""
    account = db.query(Account).filter(Account.id == account_id, Account.broker == "fidelity_csv").first()
    if not account:
        raise HTTPException(status_code=404, detail="Fidelity account not found")
    try:
        content = (await file.read()).decode("utf-8", errors="replace")
        positions = fid_svc.parse_positions_csv(content)
        _upsert_positions(db, account_id, positions)
        account.last_synced_at = datetime.utcnow()
        db.commit()
        return {"imported": True, "positions": len(positions)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/fidelity/import-transactions/{account_id}")
async def import_fidelity_transactions(
    account_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Upload Fidelity transaction history CSV."""
    account = db.query(Account).filter(Account.id == account_id, Account.broker == "fidelity_csv").first()
    if not account:
        raise HTTPException(status_code=404, detail="Fidelity account not found")
    try:
        content = (await file.read()).decode("utf-8", errors="replace")
        transactions = fid_svc.parse_transactions_csv(content)
        _upsert_transactions(db, account_id, transactions)
        account.last_synced_at = datetime.utcnow()
        db.commit()
        return {"imported": True, "transactions": len(transactions)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
