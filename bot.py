import json
import os
import time
from datetime import datetime, timezone
import requests

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

STATE_FILE = "state.json"
INITIAL_BALANCE = 10000.0
SL_PCT = 0.01       # 1.0% Stop Loss
TP_PCT = 0.02       # 2.0% Take Profit
RISK_ALLOC = 0.25   # 25% of balance per trade

COINS = {
    "BTC-USD": "bitcoin",
    "ETH-USD": "ethereum",
}


def tg_send(text: str) -> None:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram configuration missing (check GitHub Secrets).", flush=True)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    for attempt in range(2):
        try:
            r = requests.post(
                url,
                json={"chat_id": TELEGRAM_CHAT_ID, "text": text},
                timeout=20,
            )
            print(f"Telegram status: {r.status_code} | {r.text[:160]}", flush=True)
            if r.status_code == 200:
                return
            if r.status_code == 429 and attempt == 0:
                time.sleep(3)
                continue
            return
        except requests.RequestException as e:
            print(f"Telegram error (attempt {attempt + 1}): {e}", flush=True)
            time.sleep(2)


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "balance" in data and "positions" in data:
                    return data
        except Exception as e:
            print(f"State load error, using default: {e}", flush=True)
    return {"balance": INITIAL_BALANCE, "positions": {}}


def save_state(state: dict) -> None:
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
    except Exception as e:
        print(f"State save error: {e}", flush=True)


def fetch_closes(cg_id: str) -> list[float]:
    url = f"https://api.coingecko.com/api/v3/coins/{cg_id}/market_chart"
    for attempt in range(2):
        try:
            r = requests.get(
                url,
                params={"vs_currency": "usd", "days": "7"},
                timeout=20,
            )
            print(f"CoinGecko {cg_id} status: {r.status_code}", flush=True)
            if r.status_code == 429 and attempt == 0:
                time.sleep(5)
                continue
            r.raise_for_status()
            prices = r.json().get("prices", [])
            return [float(p[1]) for p in prices if len(p) >= 2]
        except requests.RequestException as e:
            print(f"CoinGecko error for {cg_id} (attempt {attempt + 1}): {e}", flush=True)
            time.sleep(2)
    return []


def ema(values: list[float], period: int) -> list[float]:
    if len(values) < period:
        return []
    k = 2 / (period + 1)
    out = [sum(values[:period]) / period]
    for v in values[period:]:
        out.append(v * k + out[-1] * (1 - k))
    return out


def g_trend_signal(closes: list[float]) -> str:
    fast = ema(closes, 12)
    slow = ema(closes, 50)
    if len(fast) < 2 or len(slow) < 2:
        return "HOLD"
    prev_diff = fast[-2] - slow[-2]
    curr_diff = fast[-1] - slow[-1]
    if prev_diff <= 0 and curr_diff > 0:
        return "BUY"
    if prev_diff >= 0 and curr_diff < 0:
        return "SELL"
    return "HOLD"


def main() -> None:
    state = load_state()
    balance = float(state.get("balance", INITIAL_BALANCE))
    positions = state.get("positions", {})
    if not isinstance(positions, dict):
        positions = {}

    for symbol, cg_id in COINS.items():
        closes = fetch_closes(cg_id)
        if not closes:
            continue
        price = closes[-1]
        sig = g_trend_signal(closes)

        if symbol in positions:
            pos = positions[symbol]
            side = pos["side"]
            entry = float(pos["entry"])
            sl = float(pos["sl"])
            tp = float(pos["tp"])
            qty = float(pos["qty"])

            exit_reason = None
            if side == "BUY":
                if price >= tp:
                    exit_reason = "TP Hit"
                elif price <= sl:
                    exit_reason = "SL Hit"
                elif sig == "SELL":
                    exit_reason = "Signal Exit"
                pnl = (price - entry) * qty
            else:
                if price <= tp:
                    exit_reason = "TP Hit"
                elif price >= sl:
                    exit_reason = "SL Hit"
                elif sig == "BUY":
                    exit_reason = "Signal Exit"
                pnl = (entry - price) * qty

            if exit_reason:
                balance += pnl
                del positions[symbol]
                sign = "+" if pnl >= 0 else ""
                msg = (
                    f"[EXIT - {exit_reason}] {symbol}\n"
                    f"{side} | {entry:.2f} -> {price:.2f}\n"
                    f"Net P&L: {sign}{pnl:.2f} | Bal: {balance:.2f}"
                )
                tg_send(msg)

        if symbol not in positions and sig in ("BUY", "SELL"):
            margin = balance * RISK_ALLOC
            qty = margin / price if price > 0 else 0.0
            if sig == "BUY":
                sl = price * (1 - SL_PCT)
                tp = price * (1 + TP_PCT)
            else:
                sl = price * (1 + SL_PCT)
                tp = price * (1 - TP_PCT)

            positions[symbol] = {
                "side": sig,
                "entry": price,
                "sl": sl,
                "tp": tp,
                "qty": qty,
                "time": datetime.now(timezone.utc).isoformat(),
            }
            msg = (
                f"[ENTRY - {sig}] {symbol}\n"
                f"Entry: {price:.2f} | SL: {sl:.2f} | TP: {tp:.2f}\n"
                f"Bal: {balance:.2f}"
            )
            tg_send(msg)

    state["balance"] = round(balance, 2)
    state["positions"] = positions
    save_state(state)


if __name__ == "__main__":
    main()
