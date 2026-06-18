"""
E*TRADE integration via official OAuth 1.0a API.
Developer docs: https://apisb.etrade.com/docs/api/account/api-account-v1.html

Flow:
1. POST /oauth/request_token  → request token + auth URL
2. User visits auth URL, gets verifier
3. POST /oauth/access_token   → access token
4. Use access token to call API
"""
import os
import logging
from typing import Optional, List, Dict
from requests_oauthlib import OAuth1Session

logger = logging.getLogger(__name__)

ETRADE_BASE_URL = "https://api.etrade.com"
ETRADE_SANDBOX_URL = "https://apisb.etrade.com"

REQUEST_TOKEN_URL = f"{ETRADE_BASE_URL}/oauth/request_token"
ACCESS_TOKEN_URL  = f"{ETRADE_BASE_URL}/oauth/access_token"
AUTHORIZE_URL     = "https://us.etrade.com/e/t/etws/authorize"


def get_request_token(consumer_key: str, consumer_secret: str, callback_url: str = "oob") -> Dict:
    """Step 1: Get request token and build authorization URL."""
    try:
        oauth = OAuth1Session(consumer_key, client_secret=consumer_secret, callback_uri=callback_url)
        fetch_response = oauth.fetch_request_token(REQUEST_TOKEN_URL)
        resource_owner_key = fetch_response.get("oauth_token")
        resource_owner_secret = fetch_response.get("oauth_token_secret")
        auth_url = f"{AUTHORIZE_URL}?key={consumer_key}&token={resource_owner_key}"
        return {
            "oauth_token": resource_owner_key,
            "oauth_token_secret": resource_owner_secret,
            "authorization_url": auth_url,
        }
    except Exception as e:
        logger.error(f"E*TRADE request token failed: {e}")
        raise


def get_access_token(
    consumer_key: str,
    consumer_secret: str,
    resource_owner_key: str,
    resource_owner_secret: str,
    verifier: str,
) -> Dict:
    """Step 2: Exchange verifier for access token."""
    try:
        oauth = OAuth1Session(
            consumer_key,
            client_secret=consumer_secret,
            resource_owner_key=resource_owner_key,
            resource_owner_secret=resource_owner_secret,
            verifier=verifier,
        )
        tokens = oauth.fetch_access_token(ACCESS_TOKEN_URL)
        return {
            "access_token": tokens["oauth_token"],
            "access_token_secret": tokens["oauth_token_secret"],
        }
    except Exception as e:
        logger.error(f"E*TRADE access token failed: {e}")
        raise


def _session(consumer_key: str, consumer_secret: str, access_token: str, access_token_secret: str) -> OAuth1Session:
    return OAuth1Session(
        consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=access_token,
        resource_owner_secret=access_token_secret,
    )


def get_accounts(consumer_key: str, consumer_secret: str, access_token: str, access_token_secret: str) -> List[Dict]:
    """List all E*TRADE accounts."""
    try:
        sess = _session(consumer_key, consumer_secret, access_token, access_token_secret)
        resp = sess.get(f"{ETRADE_BASE_URL}/v1/accounts/list.json")
        resp.raise_for_status()
        data = resp.json()
        accounts = data.get("AccountListResponse", {}).get("Accounts", {}).get("Account", [])
        return accounts if isinstance(accounts, list) else [accounts]
    except Exception as e:
        logger.error(f"E*TRADE account list failed: {e}")
        raise


def get_portfolio(
    consumer_key: str, consumer_secret: str, access_token: str, access_token_secret: str, account_id_key: str
) -> List[Dict]:
    """
    Fetch portfolio positions for a specific E*TRADE account.
    account_id_key is the accountIdKey from get_accounts().
    """
    try:
        sess = _session(consumer_key, consumer_secret, access_token, access_token_secret)
        url = f"{ETRADE_BASE_URL}/v1/accounts/{account_id_key}/portfolio.json"
        resp = sess.get(url, params={"view": "COMPLETE"})
        resp.raise_for_status()
        data = resp.json()
        portfolio_response = data.get("PortfolioResponse", {})
        accounts = portfolio_response.get("AccountPortfolio", [])
        if not isinstance(accounts, list):
            accounts = [accounts]

        positions = []
        for acct in accounts:
            positions_raw = acct.get("Position", [])
            if not isinstance(positions_raw, list):
                positions_raw = [positions_raw]
            for pos in positions_raw:
                complete = pos.get("Complete", {})
                product = pos.get("Product", {})
                positions.append({
                    "symbol": product.get("symbol", ""),
                    "name": complete.get("companyName", ""),
                    "asset_type": _map_product_type(product.get("productType", "")),
                    "shares": float(pos.get("quantity", 0)),
                    "avg_cost": float(complete.get("costPerShare", 0)),
                    "current_price": float(complete.get("lastTrade", 0)),
                    "market_value": float(complete.get("marketValue", 0)),
                    "unrealized_pnl": float(complete.get("totalGain", 0)),
                })
        return positions
    except Exception as e:
        logger.error(f"E*TRADE portfolio fetch failed: {e}")
        raise


def get_transactions_etrade(
    consumer_key: str, consumer_secret: str, access_token: str, access_token_secret: str, account_id_key: str
) -> List[Dict]:
    """Fetch transaction history for an E*TRADE account."""
    try:
        sess = _session(consumer_key, consumer_secret, access_token, access_token_secret)
        url = f"{ETRADE_BASE_URL}/v1/accounts/{account_id_key}/transactions.json"
        resp = sess.get(url)
        resp.raise_for_status()
        data = resp.json()
        txns_raw = data.get("TransactionListResponse", {}).get("Transaction", [])
        if not isinstance(txns_raw, list):
            txns_raw = [txns_raw]
        transactions = []
        for txn in txns_raw:
            brokerage = txn.get("brokerage", {})
            product = brokerage.get("product", {})
            tx_type = txn.get("transactionType", "").lower()
            qty = float(brokerage.get("quantity", 0) or 0)
            price = float(brokerage.get("price", 0) or 0)
            transactions.append({
                "symbol": product.get("symbol", ""),
                "transaction_type": "buy" if "buy" in tx_type else ("sell" if "sell" in tx_type else tx_type),
                "asset_type": _map_product_type(product.get("productType", "")),
                "shares": qty,
                "price": price,
                "total_amount": float(txn.get("amount", qty * price) or qty * price),
                "transaction_date": txn.get("transactionDate", ""),
                "broker_transaction_id": str(txn.get("transactionId", "")),
            })
        return transactions
    except Exception as e:
        logger.error(f"E*TRADE transactions fetch failed: {e}")
        raise


def _map_product_type(product_type: str) -> str:
    mapping = {
        "EQ": "stock", "OPTN": "option", "MF": "etf",
        "ETF": "etf", "BOND": "bond", "CASH": "cash",
    }
    return mapping.get(product_type.upper(), "stock")
