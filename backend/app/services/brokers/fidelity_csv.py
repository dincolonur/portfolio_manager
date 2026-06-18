"""
Fidelity CSV import service.
Fidelity has no public API. Users export their portfolio from:
  Accounts & Trade → Portfolio → Export to CSV

Supported export formats:
  - Portfolio positions CSV  (default Fidelity export)
  - Transaction history CSV
"""
import csv
import io
import logging
from typing import List, Dict
from datetime import datetime

logger = logging.getLogger(__name__)


def parse_positions_csv(csv_content: str) -> List[Dict]:
    """
    Parse Fidelity portfolio positions CSV export.
    Expected columns (Fidelity default):
      Account Name/Number, Symbol, Description, Quantity, Last Price,
      Last Price Change, Current Value, Today's Gain/Loss Dollar,
      Today's Gain/Loss Percent, Total Gain/Loss Dollar, Total Gain/Loss Percent,
      Percent Of Account, Cost Basis Total, Average Cost Basis, Type
    """
    positions = []
    try:
        # Fidelity CSVs often have header rows / footer text — skip non-data rows
        lines = csv_content.strip().splitlines()
        # Find the header row
        header_idx = None
        for i, line in enumerate(lines):
            if "Symbol" in line and "Quantity" in line:
                header_idx = i
                break
        if header_idx is None:
            raise ValueError("Could not find header row in CSV (expected 'Symbol' and 'Quantity' columns)")

        reader = csv.DictReader(lines[header_idx:])
        for row in reader:
            symbol = (row.get("Symbol") or "").strip()
            if not symbol or symbol.startswith("Account") or symbol.startswith("TOTAL"):
                continue
            # Skip cash / money market
            asset_type = "stock"
            description = (row.get("Description") or "").lower()
            if "money market" in description or "cash" in description:
                asset_type = "cash"
                continue  # skip cash rows for positions

            qty_str = (row.get("Quantity") or "0").replace(",", "").strip()
            cost_str = (row.get("Average Cost Basis") or row.get("Cost Basis Per Share") or "0").replace(",", "").replace("$", "").strip()

            try:
                qty = float(qty_str) if qty_str and qty_str != "--" else 0
                avg_cost = float(cost_str) if cost_str and cost_str != "--" and cost_str != "n/a" else 0
            except ValueError:
                continue

            if qty == 0:
                continue

            positions.append({
                "symbol": symbol,
                "name": (row.get("Description") or "").strip(),
                "asset_type": asset_type,
                "shares": qty,
                "avg_cost": avg_cost,
            })
    except Exception as e:
        logger.error(f"Fidelity CSV positions parse error: {e}")
        raise ValueError(f"Failed to parse Fidelity positions CSV: {e}")

    return positions


def parse_transactions_csv(csv_content: str) -> List[Dict]:
    """
    Parse Fidelity transaction history CSV export.
    Expected columns:
      Date, Transaction, Name, Symbol, Shares, Share Price, Amount
    """
    transactions = []
    try:
        lines = csv_content.strip().splitlines()
        header_idx = None
        for i, line in enumerate(lines):
            if "Date" in line and "Symbol" in line:
                header_idx = i
                break
        if header_idx is None:
            raise ValueError("Could not find header row in CSV")

        reader = csv.DictReader(lines[header_idx:])
        for row in reader:
            symbol = (row.get("Symbol") or "").strip()
            if not symbol or symbol == "--":
                continue

            tx_type_raw = (row.get("Transaction") or "").strip().lower()
            if "buy" in tx_type_raw or "purchased" in tx_type_raw:
                tx_type = "buy"
            elif "sell" in tx_type_raw or "sold" in tx_type_raw:
                tx_type = "sell"
            elif "dividend" in tx_type_raw:
                tx_type = "dividend"
            else:
                tx_type = tx_type_raw

            shares_str = (row.get("Shares") or "0").replace(",", "").strip()
            price_str  = (row.get("Share Price") or "0").replace(",", "").replace("$", "").strip()
            amount_str = (row.get("Amount") or "0").replace(",", "").replace("$", "").strip()
            date_str   = (row.get("Date") or "").strip()

            try:
                shares = abs(float(shares_str)) if shares_str and shares_str != "--" else 0
                price  = abs(float(price_str))  if price_str  and price_str  != "--" else 0
                amount = abs(float(amount_str)) if amount_str and amount_str != "--" else shares * price
            except ValueError:
                continue

            # Parse date
            tx_date = None
            for fmt in ["%m/%d/%Y", "%Y-%m-%d", "%m-%d-%Y"]:
                try:
                    tx_date = datetime.strptime(date_str, fmt)
                    break
                except ValueError:
                    continue
            if not tx_date:
                continue

            transactions.append({
                "symbol": symbol,
                "transaction_type": tx_type,
                "asset_type": "stock",
                "shares": shares,
                "price": price,
                "total_amount": amount,
                "transaction_date": tx_date.isoformat(),
                "notes": (row.get("Name") or "").strip(),
            })
    except Exception as e:
        logger.error(f"Fidelity CSV transactions parse error: {e}")
        raise ValueError(f"Failed to parse Fidelity transactions CSV: {e}")

    return transactions
