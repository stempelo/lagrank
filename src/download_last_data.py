import yfinance as yf

import yfinance as yf
import sqlite3
from datetime import datetime, timedelta
import time
import random

DB_PATH = "results.db"


def aggiorna_quotazioni(data_riferimento: str | None = None):
    """Aggiorna le quotazioni degli ultimi 3 giorni per i tickers nel DB."""

    # 1) Se non viene passata la data → usa oggi
    if data_riferimento is None:
        data_riferimento = datetime.now().strftime("%Y-%m-%d")

    data_rif = datetime.strptime(data_riferimento, "%Y-%m-%d")
    start_date = (data_rif - timedelta(days=7)).strftime("%Y-%m-%d")

    # 2) Connessione al DB
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # (Assumo una tabella tickers con colonna "symbol")
    cur.execute("SELECT symbol FROM tickers")
    tickers = [row[0] for row in cur.fetchall()]

    if not tickers:
        print("⚠️ Nessun ticker trovato nel DB.")
        return

    print(f"Trovati {len(tickers)} tickers nel DB.")

    # 3) Elaborazione a gruppi da 10
    chunk_size = 10
    for i in range(0, len(tickers), chunk_size):
        tick_group = tickers[i:i + chunk_size]
        print(f"\nScarico dati per: {tick_group}")

        # Scarico ultimi 3 giorni (1 giorno extra per sicurezza)
        df = yf.download(
            tick_group,
            start=start_date,
            end=data_riferimento,
            interval="1d",
            group_by='ticker',
            auto_adjust=True
        )

        if df.empty:
            print("⚠️ Nessun dato ricevuto.")
            continue

        # 4) Inserimento/aggiornamento nella tabella prices
        # struttura attesa tabella:
        # CREATE TABLE prices (
        #   symbol TEXT,
        #   date TEXT,
        #   open REAL, high REAL, low REAL, close REAL,
        #   volume REAL,
        #   PRIMARY KEY (symbol, date)
        # );
        for ticker in tick_group:
            if ticker not in df.columns.levels[0]:
                print(f"⚠️ Nessun dato per {ticker}")
                continue

            sub = df[ticker].dropna()
            for date, row in sub.iterrows():
                cur.execute("""
                    INSERT INTO prices (symbol, timestamp, open, high, low, close, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(symbol, timestamp) DO UPDATE SET
                        open=excluded.open,
                        high=excluded.high,
                        low=excluded.low,
                        close=excluded.close,
                        volume=excluded.volume
                """, (
                    ticker,
                    date.strftime("%Y-%m-%dT%H:%M:%S"),
                    float(row["Open"]),
                    float(row["High"]),
                    float(row["Low"]),
                    float(row["Close"]),
                    float(row["Volume"]),
                ))

        conn.commit()

        print("✔️ Dati salvati nel DB.")
        time.sleep(random.randint(20, 60))

    conn.close()
    print("\n🏁 Completato.")


# ESEMPIO DI USO
if __name__ == "__main__":
    while True:
        try:
            aggiorna_quotazioni()  # usa la data di oggi
            # aggiorna_quotazioni("2025-12-02")  # con data specifica
            break
        except Exception as e:
            print(f"Errore durante l'aggiornamento: {e}")
            print("Riprovo in 300 secondi...")
            time.sleep(300)  # aspetta 5 minuti prima di riprovare
