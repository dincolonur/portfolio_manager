from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from .database import Base


class BrokerType(str, enum.Enum):
    robinhood = "robinhood"
    etrade = "etrade"
    fidelity_csv = "fidelity_csv"
    manual = "manual"


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    broker = Column(String(50), nullable=False)  # BrokerType value
    is_active = Column(Boolean, default=True)
    # Encrypted credentials JSON stored as text
    credentials_encrypted = Column(Text, nullable=True)
    # OAuth tokens
    access_token = Column(Text, nullable=True)
    refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime, nullable=True)
    last_synced_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    positions = relationship("Position", back_populates="account", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="account", cascade="all, delete-orphan")
    snapshots = relationship("PortfolioSnapshot", back_populates="account", cascade="all, delete-orphan")


class Position(Base):
    __tablename__ = "positions"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    symbol = Column(String(20), nullable=False)
    name = Column(String(200), nullable=True)
    asset_type = Column(String(20), default="stock")  # stock, etf, option, crypto
    shares = Column(Float, nullable=False, default=0)
    avg_cost = Column(Float, nullable=False, default=0)
    current_price = Column(Float, nullable=True)
    previous_close = Column(Float, nullable=True)
    last_price_update = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    account = relationship("Account", back_populates="positions")

    @property
    def market_value(self):
        if self.current_price and self.shares:
            return self.current_price * self.shares
        return self.avg_cost * self.shares

    @property
    def cost_basis(self):
        return self.avg_cost * self.shares

    @property
    def unrealized_pnl(self):
        return self.market_value - self.cost_basis

    @property
    def unrealized_pnl_pct(self):
        if self.cost_basis and self.cost_basis != 0:
            return (self.unrealized_pnl / self.cost_basis) * 100
        return 0

    @property
    def daily_pnl(self):
        if self.current_price and self.previous_close and self.shares:
            return (self.current_price - self.previous_close) * self.shares
        return 0

    @property
    def daily_pnl_pct(self):
        if self.previous_close and self.previous_close != 0:
            return ((self.current_price - self.previous_close) / self.previous_close) * 100
        return 0


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    symbol = Column(String(20), nullable=False)
    transaction_type = Column(String(20), nullable=False)  # buy, sell, dividend, split
    asset_type = Column(String(20), default="stock")
    shares = Column(Float, nullable=False, default=0)
    price = Column(Float, nullable=False, default=0)
    total_amount = Column(Float, nullable=False, default=0)
    fees = Column(Float, default=0)
    realized_pnl = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    transaction_date = Column(DateTime, nullable=False)
    broker_transaction_id = Column(String(100), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    account = relationship("Account", back_populates="transactions")


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id"), nullable=False)
    snapshot_date = Column(DateTime, nullable=False)
    total_value = Column(Float, nullable=False)
    total_cost = Column(Float, nullable=True)
    cash_balance = Column(Float, default=0)

    account = relationship("Account", back_populates="snapshots")
