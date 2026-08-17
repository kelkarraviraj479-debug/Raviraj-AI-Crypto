import pandas as pd
import requests
from ta.momentum import RSIIndicator
from ta.trend import EMAIndicator

# Telegram डिटेल्स (टोकन सुरक्षित ठिकाणी किंवा Environment Variables मध्ये ठेवा)
TELEGRAM_TOKEN = "8656577007:AAG-88xWvn-3kXwk8cTeoHHWC7WtJ_eDAys"
TELEGRAM_CHAT_ID = "8678438898"


def send_telegram_message(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram configuration missing.")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "Markdown",
    }
    try:
        requests.post(url, data=payload)
    except Exception as e:
        print(f"Telegram Error: {e}")


def analyze_crypto(coin_id="bitcoin", symbol="BTC"):
    # १. डेटा ३० दिवसांचा घेतला (अचूक कॅल्क्युलेशनसाठी)
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart?vs_currency=usd&days=30&interval=daily"
    headers = {"User-Agent": "Mozilla/5.0"}

    try:
        response = requests.get(url, headers=headers).json()
        if "prices" not in response:
            print(f"Data fetch error for {symbol}")
            return
    except Exception as e:
        print(f"API Request failed: {e}")
        return

    prices = [item[1] for item in response["prices"]]
    df = pd.DataFrame(prices, columns=["close"])

    # २. RSI कॅल्क्युलेशन
    rsi_calc = RSIIndicator(close=df["close"], window=14)
    df["RSI"] = rsi_calc.rsi()

    # ३. EMA (Trend Direction) कॅल्क्युलेशन
    ema_calc = EMAIndicator(close=df["close"], window=9)
    df["EMA9"] = ema_calc.ema_indicator()

    price = df["close"].iloc[-1]
    rsi = df["RSI"].iloc[-1]
    ema = df["EMA9"].iloc[-1]

    # ४. स्मार्ट सिग्नल लॉजिक (Smart Buy/Sell Logic)
    if rsi < 35:
        signal = "🟢 STRONG BUY (Market Oversold)"
    elif rsi > 65:
        signal = "🔴 STRONG SELL (Market Overbought)"
    elif price > ema and rsi > 50:
        signal = "🟢 BULLISH BUY (Upward Trend)"
    elif price < ema and rsi < 50:
        signal = "🔴 BEARISH SELL (Downward Trend)"
    else:
        signal = "🟡 HOLD (Neutral Market)"

    msg = (
        f"🤖 *Crypto Bot Alert*\n\n"
        f"🪙 *Coin:* {symbol}\n"
        f"💵 *Price:* ${price:,.2f}\n"
        f"📊 *RSI:* {rsi:.2f}\n"
        f"📈 *EMA (9):* ${ema:,.2f}\n\n"
        f"🎯 *Signal:* {signal}"
    )

    print(msg)
    send_telegram_message(msg)


if __name__ == "__main__":
    analyze_crypto("bitcoin", "BTC")
    analyze_crypto("ethereum", "ETH")
    
