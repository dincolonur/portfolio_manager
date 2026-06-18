from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from ..database import get_db
from ..models import Account, Transaction
from ..schemas import TransactionCreate, TransactionResponse

router = APIRouter(prefix="/api/accounts/{account_id}/transactions", tags=["transactions"])


@router.get("/", response_model=List[TransactionResponse])
def list_transactions(account_id: int, limit: int = 50, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return (
        db.query(Transaction)
        .filter(Transaction.account_id == account_id)
        .order_by(Transaction.transaction_date.desc())
        .limit(limit)
        .all()
    )


@router.post("/", response_model=TransactionResponse)
def create_transaction(account_id: int, payload: TransactionCreate, db: Session = Depends(get_db)):
    account = db.query(Account).filter(Account.id == account_id).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    txn = Transaction(
        account_id=account_id,
        symbol=payload.symbol.upper(),
        transaction_type=payload.transaction_type,
        asset_type=payload.asset_type,
        shares=payload.shares,
        price=payload.price,
        total_amount=payload.total_amount,
        fees=payload.fees,
        realized_pnl=payload.realized_pnl,
        notes=payload.notes,
        transaction_date=payload.transaction_date,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return txn


@router.delete("/{transaction_id}")
def delete_transaction(account_id: int, transaction_id: int, db: Session = Depends(get_db)):
    txn = db.query(Transaction).filter(
        Transaction.id == transaction_id, Transaction.account_id == account_id
    ).first()
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found")
    db.delete(txn)
    db.commit()
    return {"message": "Transaction deleted"}
