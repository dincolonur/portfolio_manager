"""
Market data service using yfinance (Yahoo Finance).
Free, no API key required, ~15-min delayed during market hours.
"""
import yfinance as yf
from typing import Dict, List, Optional
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


def get_quotes(symbols: List[str]) -> Dict[str, dict]:
    """
    Fetch current quotes for a list of symbols.
    Returns dict: { "AAPL": { price, previous_close, change, change_pct, name } }
    """
    if not symbols:
        return {}

    result = {}
    # yfinance can batch-fetch up to ~1000 symbols at once
    unique = list(set(s.upper() for s in symbols if s))
    try:
        tickers = yf.Tickers(" ".join(unique))
        for sym in unique:
            try:
                t = tickers.tickers.get(sym)
                if not t:
                    continue
                info = t.fast_info
                prev_close = getattr(info, "previous_close", None) or getattr(info, "regularMarketPreviousClose", None)
                last_price = getattr(info, "last_price", None) or getattr(info, "regularMarketPrice", None)
                if last_price is None:
                    # fallback: use history
                    hist = t.history(period="2d")
                    if not hist.empty:
                        last_price = float(hist["Close"].iloc[-1])
                        prev_close = float(hist["Close"].iloc[-2]) if len(hist) > 1 else last_price

                change = (last_price - prev_close) if (last_price and prev_close) else 0
                change_pct = (change / prev_close * 100) if prev_close else 0

                result[sym] = {
                    "symbol": sym,
                    "price": round(float(last_price), 4) if last_price else None,
                    "previous_close": round(float(prev_close), 4) if prev_close else None,
                    "change": round(change, 4),
                    "change_pct": round(change_pct, 4),
                    "name": getattr(info, "exchange", None),
                    "updated_at": datetime.utcnow().isoformat(),
                }
            except Exception as e:
                logger.warning(f"Failed to fetch quote for {sym}: {e}")
                result[sym] = {"symbol": sym, "price": None, "previous_close": None, "change": 0, "change_pct": 0}
    except Exception as e:
        logger.error(f"Batch quote fetch failed: {e}")
        for sym in unique:
            result[sym] = {"symbol": sym, "price": None, "previous_close": None, "change": 0, "change_pct": 0}

    return result


def get_price_history(symbol: str, period: str = "1y") -> List[dict]:
    """
    Return OHLCV history for charting.
    period: 1mo, 3mo, 6mo, 1y, 2y, 5y
    """
    try:
        t = yf.Ticker(symbol.upper())
        hist = t.history(period=period)
        return [
            {
                "date": str(idx.date()),
                "open": round(float(row["Open"]), 4),
                "high": round(float(row["High"]), 4),
                "low": round(float(row["Low"]), 4),
                "close": round(float(row["Close"]), 4),
                "volume": int(row["Volume"]),
            }
            for idx, row in hist.iterrows()
        ]
    except Exception as e:
        logger.error(f"History fetch failed for {symbol}: {e}")
        return []


def search_symbol(query: str) -> List[dict]:
    """Simple symbol search using yfinance Ticker info."""
    try:
        t = yf.Ticker(query.upper())
        info = t.info
        if info.get("regularMarketPrice") or info.get("currentPrice"):
            return [{
                "symbol": query.upper(),
                "name": info.get("longName", info.get("shortName", "")),
                "exchange": info.get("exchange", ""),
                "type": info.get("quoteType", "EQUITY"),
            }]
    except Exception:
        pass
    return []
