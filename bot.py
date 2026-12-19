import os
import pandas as pd
import requests
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")


def send_telegram_message(message: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram configuration missing (check GitHub Secrets).")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown",
    }

    try:
        resp = requests.post(url, data=payload, timeout=15)
        print(f"Telegram status: {resp.status_code} | body: {resp.text}")

        # Markdown एरर (400) आल्यास साध्या मजकुरात पुन्हा प्रयत्न
        if resp.status_code == 400:
            fallback_payload = {
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message.replace("*", ""),
            }
            resp2 = requests.post(url, data=fallback_payload, timeout=15)
            print(f"Telegram fallback status: {resp2.status_code} | body: {resp2.text}")
    except Exception as e:
        print(f"Telegram Error: {e}")


def analyze_crypto(coin_id="bitcoin", symbol="BTC"):
    url = (
        f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
        f"?vs_currency=usd&days=30&interval=daily"
    )
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        resp = requests.get(url, headers=headers, timeout=20)
        print(f"CoinGecko {symbol} status: {resp.status_code}")
        data = resp.json()
        if "prices" not in data or not data["prices"]:
            print(f"Data fetch error for {symbol}: {data}")
            return
    except Exception as e:
        print(f"API Request failed ({symbol}): {e}")
        return

    prices = [item[1] for item in data["prices"]]
    df = pd.DataFrame(prices, columns=["close"])

    if len(df) < 15:
        print(f"Not enough price points for {symbol}")
        return

    df["RSI"] = RSIIndicator(close=df["close"], window=14).rsi()
    df["EMA"] = EMAIndicator(close=df["close"], window=9).ema_indicator()

    price = df["close"].iloc[-1]
    rsi = df["RSI"].iloc[-1]
    ema = df["EMA"].iloc[-1]

    if pd.isna(rsi) or pd.isna(ema):
        print(f"Indicator NaN for {symbol}")
        return

    if rsi < 35:
        signal = "STRONG BUY (Market Oversold)"
    elif rsi > 65:
        signal = "STRONG SELL (Market Overbought)"
    elif price > ema and rsi > 50:
        signal = "BULLISH BUY (Upward Trend)"
    elif price < ema and rsi < 50:
        signal = "BEARISH SELL (Downward Trend)"
    else:
        signal = "HOLD (Neutral Market)"

    msg = (
        f"*Crypto Bot Alert*\n\n"
        f"*Coin:* {symbol}\n"
        f"*Price:* ${price:,.2f}\n"
        f"*RSI:* {rsi:.2f}\n"
        f"*EMA (9):* ${ema:,.2f}\n"
        f"*Signal:* {signal}"
    )

    print(msg)
    send_telegram_message(msg)


if __name__ == "__main__":
    analyze_crypto("bitcoin", "BTC")
    analyze_crypto("ethereum", "ETH")
