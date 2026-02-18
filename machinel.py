import ccxt
import pandas as pd
import time
from ta.trend import EMAIndicator
from ta.momentum import RSIIndicator

# ---------------- CONFIG ---------------- #
SYMBOL = 'BTC/USDT'
TIMEFRAME = '1m'
LIMIT = 100
RISK_REWARD = 1.5
SLEEP_TIME = 30  # seconds
# --------------------------------------- #

exchange = ccxt.binance()


def fetch_data():
    candles = exchange.fetch_ohlcv(SYMBOL, timeframe=TIMEFRAME, limit=LIMIT)
    df = pd.DataFrame(candles, columns=[
                      'time', 'open', 'high', 'low', 'close', 'volume'])
    return df


def analyze(df):
    df['ema9'] = EMAIndicator(df['close'], 9).ema_indicator()
    df['ema21'] = EMAIndicator(df['close'], 21).ema_indicator()
    df['rsi'] = RSIIndicator(df['close'], 14).rsi()

    last = df.iloc[-1]
    price = last['close']

    if last['ema9'] > last['ema21'] and 50 < last['rsi'] < 70:
        sl = price * 0.996
        tp = price * 1.004
        return "BUY", price, tp, sl

    elif last['ema9'] < last['ema21'] and 30 < last['rsi'] < 50:
        sl = price * 1.004
        tp = price * 0.996
        return "SELL", price, tp, sl

    else:
        return "WAIT", price, None, None


# ---------------- RUN BOT ---------------- #
print("🚀 Day Trading Analysis Bot Started...\n")

while True:
    try:
        df = fetch_data()
        signal, price, tp, sl = analyze(df)

        print(f"Market: {SYMBOL}")
        print(f"Price : {price:.2f}")
        print(f"Signal: {signal}")

        if signal != "WAIT":
            print(f"TP     : {tp:.2f}")
            print(f"SL     : {sl:.2f}")

        print("-" * 40)
        time.sleep(SLEEP_TIME)

    except Exception as e:
        print("Error:", e)
        time.sleep(10)