"""
Robinhood integration via robin_stocks.
https://robin-stocks.readthedocs.io/
"""
import robin_stocks.robinhood as rh
import logging
from typing import Optional, List, Dict

logger = logging.getLogger(__name__)


def login(username: str, password: str, mfa_code: Optional[str] = None) -> dict:
    """
    Authenticate with Robinhood. Returns auth data on success.
    Raises on failure.
    """
    try:
        login_data = rh.login(
            username=username,
            password=password,
            mfa_code=mfa_code,
            store_session=False,
        )
        return {"success": True, "login_data": login_data}
    except Exception as e:
        logger.error(f"Robinhood login failed: {e}")
        raise


def get_positions(username: str, password: str, mfa_code: Optional[str] = None) -> List[Dict]:
    """
    Fetch all open stock positions from Robinhood.
    Returns list of position dicts.
    """
    try:
        rh.login(username=username, password=password, mfa_code=mfa_code, store_session=False)
        raw_positions = rh.get_open_stock_positions()
        positions = []
        for pos in raw_positions:
            qty = float(pos.get("quantity", 0))
            if qty == 0:
                continue
            avg_price = float(pos.get("average_buy_price", 0))
            instrument_url = pos.get("instrument", "")
            instrument = rh.get_instrument_by_url(instrument_url)
            symbol = instrument.get("symbol", "") if instrument else ""
            name = instrument.get("simple_name") or instrument.get("name", "") if instrument else ""
            positions.append({
                "symbol": symbol,
                "name": name,
                "shares": qty,
                "avg_cost": avg_price,
                "asset_type": "stock",
            })
        rh.logout()
        return positions
    except Exception as e:
        logger.error(f"Robinhood position fetch failed: {e}")
        raise


def get_transactions(username: str, password: str, mfa_code: Optional[str] = None) -> List[Dict]:
    """
    Fetch order history from Robinhood.
    """
    try:
        rh.login(username=username, password=password, mfa_code=mfa_code, store_session=False)
        orders = rh.get_all_stock_orders()
        transactions = []
        for order in orders:
            if order.get("state") != "filled":
                continue
            for execution in order.get("executions", []):
                symbol = ""
                try:
                    instrument = rh.get_instrument_by_url(order.get("instrument", ""))
                    symbol = instrument.get("symbol", "") if instrument else ""
                except Exception:
                    pass
                transactions.append({
                    "symbol": symbol,
                    "transaction_type": order.get("side", ""),  # buy | sell
                    "asset_type": "stock",
                    "shares": float(execution.get("quantity", 0)),
                    "price": float(execution.get("price", 0)),
                    "total_amount": float(execution.get("quantity", 0)) * float(execution.get("price", 0)),
                    "transaction_date": execution.get("timestamp", ""),
                    "broker_transaction_id": order.get("id", ""),
                })
        rh.logout()
        return transactions
    except Exception as e:
        logger.error(f"Robinhood transaction fetch failed: {e}")
        raise
