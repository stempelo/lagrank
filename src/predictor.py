from datetime import date
import sqlite3
import numpy as np
import pandas as pd


class Predictor:
    """
    Classe per generare previsioni basate sui risultati del test di Granger
    salvati nel database SQLite.
    """

    def __init__(self, db_path):
        self.db_path = db_path

    # -------------------------------------------------------
    # CARICAMENTO DATI
    # -------------------------------------------------------

    def _load_granger_results(self, ticker_A, ticker_B):
        """
        Carica dal DB tutti i risultati del Granger test relativi alla coppia A → B.
        Restituisce un dict: { lag : { "stat": F, "p": pvalue } }
        """
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
                    SELECT distinct 'lag'||'_'||lag as metric_type, stat, pvalue
                    FROM results
                    WHERE ticker_A=? AND ticker_B=? AND test_name='ssr_ftest'
                    and pvalue < 0.05
        """, (ticker_A, ticker_B))

        rows = cur.fetchall()
        conn.close()

        lag_data = {}

        for metric_type, stat, p in rows:
            if metric_type.startswith("lag_"):
                lag = int(metric_type.split("_")[1])
                lag_data[lag] = {"stat": stat, "p": p}

        return lag_data

    # -------------------------------------------------------
    # PREDIZIONE SULLA BASE DEI LAG
    # -------------------------------------------------------

    def predict_from_granger(self, ticker_A, ticker_B, last_returns_A):
        """
        Calcola la previsione dell'impatto futuro di A su B usando tutti i lag
        disponibili dal test Granger.
        
        last_returns_A deve contenere almeno max(lag) valori.
        """

        lag_data = self._load_granger_results(ticker_A, ticker_B)

        if not lag_data:
            return {
                "prediction": 0,
                "score": 0,
                "details": {},
                "note": "Nessun test Granger disponibile per questa coppia."
            }

        total_weight = 0
        weighted_signal = 0
        details = {}

        for lag, data in lag_data.items():
            if lag > len(last_returns_A):
                continue  # non abbiamo abbastanza storico

            rA_lag = last_returns_A[-lag]
            p = data["p"]

            if p is None or p <= 0:
                continue

            weight = 1.0 / p     # peso basato sulla significatività statistica
            contrib = weight * np.sign(rA_lag)

            total_weight += weight
            weighted_signal += contrib

            details[lag] = {
                "return_A_lag": float(rA_lag),
                "pvalue": float(p),
                "weight": float(weight),
                "contribution": float(contrib)
            }

        if total_weight == 0:
            return {
                "prediction": 0,
                "score": 0,
                "details": details,
                "note": "Lag disponibili insufficienti o p-value nulli."
            }

        score = weighted_signal / total_weight
        prediction = int(np.sign(score))

        return {
            "prediction": prediction,    # +1 rialzo / -1 ribasso / 0 neutro
            "score": float(score),
            "details": details
        }

    # -------------------------------------------------------
    # PREVISIONE COMODA PER PIÙ LAG / PIÙ TICKER
    # -------------------------------------------------------

    def predict_all_targets(self, ticker_A, last_returns_A):
        """
        Restituisce la previsione di A → tutti i ticker_B per cui esiste un
        test Granger nel database.
        """

        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
            SELECT DISTINCT ticker_B FROM results
            WHERE ticker_A=? --AND metric_name='granger_causality'
        """, (ticker_A,))

        targets = [row[0] for row in cur.fetchall()]
        conn.close()

        out = {}

        for B in targets:
            out[B] = self.predict_from_granger(ticker_A, B, last_returns_A)

        return out
    
    def build_daily_portfolio(self, date_str, lag=10):
        """
        Costruisce un portafoglio consigliato per la data specificata.
        Usa i 10 giorni precedenti per generare le previsioni di Granger.

        Ritorna:
            dict con:
                'date'        : data usata
                'signals'     : segnali per ogni coppia A→B
                'portfolio'   : lista di ticker consigliati da comprare
                'raw_returns' : ultimi rendimenti calcolati per ogni ticker
        """

        # ------------------------------
        # 1) Carica tutti i ticker
        # ------------------------------
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("SELECT DISTINCT symbol FROM prices ORDER BY symbol ASC")
        tickers = [row[0] for row in cur.fetchall()]

        if not tickers:
            return {"error": "Nessun ticker nel DB"}

        # ------------------------------
        # 2) Carica ultimi 10 close prima della data
        # ------------------------------
        raw_prices = {}
        raw_returns = {}

        for t in tickers:
            cur.execute("""
                SELECT distinct timestamp, close
                FROM prices
                WHERE symbol=? AND timestamp < ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (t, date_str, lag + 1))

            rows = cur.fetchall()

            if len(rows) < lag + 1:
                continue  # Non abbastanza storia per questo ticker

            # ultimi N prezzi ordinati temporalmente
            df = pd.DataFrame(rows, columns=["timestamp", "close"]).sort_values("timestamp")

            # rendimenti giornalieri
            rets = df["close"].pct_change().dropna().to_list()
            raw_prices[t] = df
            raw_returns[t] = rets

        conn.close()

        if not raw_returns:
            return {"error": "Dati insufficienti per costruire rendimenti"}

        # ------------------------------
        # 3) Costruisci segnali Granger A→B
        # ------------------------------
        signals = {}
        for A in raw_returns.keys():
            res = self.predict_all_targets(A, raw_returns[A])
            signals[A] = res

        # ------------------------------
        # 4) Costruisci un ranking finale
        # ------------------------------

        final_output = {}

        for t in tickers:
            final_output[t] = {
                "score": 0.0,
                "predicted_return": 0.0
            }

        for A, preds in signals.items():
            for B, result in preds.items():

                score = result["score"]
                pred = result["prediction"]

                if pred == 1:
                    final_output[B]["score"] += score
                elif pred == -1:
                    final_output[B]["score"] -= abs(score)

        # ------------------------------
        # 5) Stima variazione percentuale futura
        #    predicted_return = score * volatilità recente
        # ------------------------------

        for t in final_output.keys():
            if t in raw_returns:
                vol = np.mean(np.abs(raw_returns[t]))  # volatilità media ultimi N giorni
                final_output[t]["predicted_return"] = final_output[t]["score"] * vol
            else:
                final_output[t]["predicted_return"] = 0.0

        # ordina per score
        sorted_dict = dict(
            sorted(final_output.items(), key=lambda x: x[1]["score"], reverse=True)
        )

        # ------------------------------------------
        # 6) Aggiungi ranking, converti valori,
        #    arrotonda e formatta percentuali
        # ------------------------------------------
        rank = 1
        for t in sorted_dict:
            score = float(sorted_dict[t]["score"])
            pred = float(sorted_dict[t]["predicted_return"])

            sorted_dict[t]["rank"] = rank
            rank += 1

            # arrotonda score e predicted_return a 4 decimali
            sorted_dict[t]["score"] = round(score, 4)

            # percentuale: es. 0.034523 → "3.4523%"
            sorted_dict[t]["predicted_return"] = f"{round(pred * 100, 4)}%"

        # ------------------------------------------
        # 7) Restituisci output pulito
        # ------------------------------------------
        return {
            "date": date_str,
            "tickers": sorted_dict
        }
    
    def json_to_html_div(self, data: dict) -> str:
        """
        Converte il JSON del portafoglio in un <div> HTML ben formattato.
        """

        date = data.get("date", "")
        tickers = data.get("tickers", {})

        html = []
        html.append(f"<div style='font-family: Arial; padding: 10px;'>")
        html.append(f"<h2 style='margin-top:0;'>Predictions for {date}</h2>")

        # Tabella stile semplice e pulito
        html.append("""
        <table style="border-collapse: collapse; width: 100%;">
            <thead>
                <tr style="background-color: #f2f2f2;">
                    <th style="border: 1px solid #ddd; padding: 8px; text-align: left;">Rank</th>
                    <th style="border: 1px solid #ddd; padding: 8px; text-align: left;">Ticker</th>
                    <th style="border: 1px solid #ddd; padding: 8px; text-align: right;">Score</th>
                    <th style="border: 1px solid #ddd; padding: 8px; text-align: right;">Predicted Return</th>
                </tr>
            </thead>
            <tbody>
        """)

        for ticker, info in tickers.items():
            rank = info.get("rank", "")
            score = info.get("score", "")
            predicted = info.get("predicted_return", "")

            color = "green" if "-" not in predicted else "red"

            html.append(
                f"""
                <tr>
                    <td style="border: 1px solid #ddd; padding: 8px;">{rank}</td>
                    <td style="border: 1px solid #ddd; padding: 8px;">{ticker}</td>
                    <td style="border: 1px solid #ddd; padding: 8px; text-align:right;">{score}</td>
                    <td style="border: 1px solid #ddd; padding: 8px; text-align:right; color:{color}; font-weight:bold;">{predicted}</td>
                </tr>
                """
            )

        html.append("""
            </tbody>
        </table>
        </div>
        """)

        return "".join(html)




if __name__ == "__main__":
    oggi = date.today()
    data_formattata = oggi.strftime("%Y-%m-%d")

    predictor = Predictor("results.db")

    res = predictor.build_daily_portfolio(data_formattata) # esempio data fissa "2025-11-25"

    print("PORTAFOGLIO CONSIGLIATO:")
    #print(res)
    div_result = predictor.json_to_html_div(res)
    print(div_result)