import os
import time
import random
from datetime import datetime
from dateutil.relativedelta import relativedelta
import yfinance as yf
import pandas as pd
from results_db import ResultsDB      # la tua classe
from yfinance_utility import scarica_titolo


# ==========================================================
# MAIN SCRIPT
# ==========================================================
if __name__ == "__main__":

    while True:
        db = ResultsDB("results.db")

        # Recupera tutti i simboli dalla tabella tickers
        conn = db._connect()
        df_tickers = pd.read_sql_query("SELECT symbol FROM tickers", conn)
        conn.close()

        symbols = df_tickers["symbol"].tolist()

        print(f"Trovati {len(symbols)} simboli nella tabella tickers.")
        print(symbols)

        # Cartella output CSV
        output_folder = "prices_csv"
        os.makedirs(output_folder, exist_ok=True)

        # Parametri temporali
        start_global = datetime(2023, 1, 1)
        today = datetime.today()
        step_months = 6

        for symbol in symbols:
            print(f"\n=== Scarico dati per {symbol} ===")

            current_date = start_global

            while current_date < today:

                year = current_date.year
                month = f"{current_date.month:02d}"

                # Nome file previsto
                filename = f"{output_folder}/{symbol}_{year}_{month}_{step_months}.csv"

                # -----------------------------------------
                # 1️⃣ CONTROLLO: il file esiste già?
                # -----------------------------------------
                if os.path.exists(filename):
                    print(f"➡️ File già presente, skip: {filename}")
                    current_date += relativedelta(months=step_months)
                    continue

                # -----------------------------------------
                # 2️⃣ DOWNLOAD (solo se necessario)
                # -----------------------------------------
                year_month = current_date.strftime("%Y-%m")
                print(f"Scarico: {symbol}   da: {year_month}  per {step_months} mesi")

                try:
                    scarica_titolo(
                        symbol=symbol,
                        year_month=year_month,
                        mesi=step_months,
                        folder=output_folder
                    )
                except Exception as e:
                    print(f"ERRORE nel download di {symbol}: {e}")

                # Sleep random 10–20 sec
                delay = random.uniform(30, 60)
                print(f"⏳ Pausa {delay:.1f} secondi...")
                time.sleep(delay)

                # Avanza di 6 mesi
                current_date += relativedelta(months=step_months)

        print("\n=== 🎉 Download COMPLETATI ===")

        # Attendo 120 secondi (2 minuti)
        time.sleep(120)
