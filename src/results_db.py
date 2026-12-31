import sqlite3
from datetime import datetime
import pandas as pd

class ResultsDB:
    def __init__(self, db_path="results.db"):
        self.db_path = db_path
        self._create_tables()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _create_tables(self):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        # --- tabella risultati ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticker_a TEXT NOT NULL,
            ticker_b TEXT NOT NULL,
            year TEXT,
            lag INTEGER,
            test_name TEXT NOT NULL,
            stat REAL,
            pvalue REAL,
            created_at TEXT
        )
        """)

        # --- tabella tickers ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tickers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT UNIQUE,
            exchange TEXT,
            description TEXT
        )
        """)

        # --- nuova tabella per i prezzi ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT,
            timestamp TEXT,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume REAL
        )
        """)

        # --- nuova tabella analisi ---
        cur.execute("""
        CREATE TABLE IF NOT EXISTS analyses (
            id_analisi TEXT PRIMARY KEY,
            descrizione TEXT,
            created_at TEXT,
            extra TEXT
        )
        """)

        conn.commit()
        conn.close()

    # -------------------------------------------------------
    # SALVATAGGIO TICKER
    # -------------------------------------------------------
    def save_ticker(self, symbol, exchange, description):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
            INSERT OR IGNORE INTO tickers (symbol, exchange, description)
            VALUES (?, ?, ?)
        """, (symbol, exchange, description))

        conn.commit()
        conn.close()

    # -------------------------------------------------------
    # CARICA TICKER DA CSV
    # -------------------------------------------------------
    def load_tickers_from_csv(self, csv_path):
        df = pd.read_csv(csv_path)
        required = {"symbol", "exchange", "description"}

        if not required.issubset(df.columns):
            raise ValueError(f"CSV must contain columns: {required}")

        for _, row in df.iterrows():
            self.save_ticker(
                symbol=row["symbol"],
                exchange=row["exchange"],
                description=row["description"]
            )

    # -------------------------------------------------------
    # SALVATAGGIO QUOTAZIONI
    # -------------------------------------------------------
    def save_price(self, symbol, timestamp, open_, high, low, close, volume):
        """Salva una singola barra OHLCV nel database."""
        
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO prices (symbol, timestamp, open, high, low, close, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (symbol, timestamp, open_, high, low, close, volume))

        conn.commit()
        conn.close()

    def save_prices_from_df(self, df):
        """
        Salva un DataFrame OHLCV con colonne MultiIndex (feature, symbol).
        Esempio colonne:
            ('Close', 'AAPL'), ('High', 'AAPL'), ...
        """

        required = {"Open", "High", "Low", "Close", "Volume"}

        if not isinstance(df.columns, pd.MultiIndex):
            raise ValueError("DataFrame must have MultiIndex columns (feature, symbol)")

        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        # Estrae la lista di simboli presenti nel MultiIndex
        symbols = sorted(set(sym for (_, sym) in df.columns))

        for symbol in symbols:

            # Controlla che il set minimo di colonne esista per questo simbolo
            features = {feat for (feat, sym) in df.columns if sym == symbol}

            if not required.issubset(features):
                raise ValueError(f"Symbol {symbol} does not contain the required OHLCV columns: {required}")

            # Estrae solo le colonne per il simbolo corrente
            sub = df.xs(symbol, axis=1, level=1).copy()

            # Converte index in datetime ISO
            sub.index = pd.to_datetime(sub.index)

            # Prepara i record per insert multiplo
            rows = [
                (
                    symbol,
                    ts.isoformat(),
                    row["Open"],
                    row["High"],
                    row["Low"],
                    row["Close"],
                    row["Volume"]
                )
                for ts, row in sub.iterrows()
            ]

            cur.executemany("""
                INSERT INTO prices (symbol, timestamp, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, rows)

        conn.commit()
        conn.close()



    # -------------------------------------------------------
    # SALVATAGGIO RISULTATI
    # -------------------------------------------------------
    def save_result(
        self,
        ticker_a: str,
        ticker_b: str,
        year: str,
        lag: int,
        test_name: str,
        stat: float,
        pvalue: float
    ):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
            INSERT INTO results
            (ticker_a, ticker_b, year, lag, test_name, stat, pvalue, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ticker_a,
            ticker_b,
            year,
            lag,
            test_name,
            stat,
            pvalue,
            datetime.utcnow().isoformat()
        ))

        conn.commit()
        conn.close()


    # -------------------------------------------------------
    # LETTURA RISULTATI
    # -------------------------------------------------------
    def load_results(self, ticker_A=None, ticker_B=None):
        conn = sqlite3.connect(self.db_path)

        query = "SELECT * FROM results WHERE 1=1"
        params = []

        if ticker_A:
            query += " AND ticker_A = ?"
            params.append(ticker_A)

        if ticker_B:
            query += " AND ticker_B = ?"
            params.append(ticker_B)

        df = pd.read_sql_query(query, conn, params=params)
        conn.close()

        return df
    
    def save_analysis(self, id_analisi, descrizione=None, extra=None):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("""
            INSERT OR IGNORE INTO analyses (id_analisi, descrizione, created_at, extra)
            VALUES (?, ?, ?, ?)
        """, (
            id_analisi,
            descrizione,
            datetime.utcnow().isoformat(),
            extra
        ))

        conn.commit()
        conn.close()

    def load_prices(self, symbol: str, years: list[int]):
        """
        Carica i prezzi dal DB per un ticker e la lista di anni.
        Restituisce un DataFrame con index = timestamp (datetime).
        """

        conn = sqlite3.connect(self.db_path)

        # Costruzione clausola WHERE per gli anni
        conditions = " OR ".join(["timestamp LIKE ?"] * len(years))
        params = [f"{y}%" for y in years]

        query = f"""
            SELECT timestamp, close, open, high, low, volume
            FROM prices
            WHERE symbol = ?
            AND ({conditions})
            ORDER BY timestamp ASC
        """

        df = pd.read_sql_query(query, conn, params=[symbol] + params)
        conn.close()

        if df.empty:
            return df  # vuoto

        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df.set_index("timestamp", inplace=True)

        return df
    
    def load_prices_as_series(self, ticker, years):
        """
        Ritorna una pandas.Series contenente i prezzi Close del ticker filtrati per gli anni richiesti.

        Parametri:
            ticker (str): simbolo del titolo
            years (list[int]): lista di anni da filtrare, es: [2022, 2023]

        Ritorna:
            pandas.Series con indice datetime o None se non ci sono dati!
        """

        if not years:
            return None

        # Conversione anni → stringhe per filtro
        year_filters = [f"{y}-%" for y in years]  # '2022-', '2023-'

        conn = sqlite3.connect(self.db_path)

        # costruzione della clausola WHERE con più anni
        where_years = " OR ".join(["timestamp LIKE ?"] * len(year_filters))
        query = f"""
            SELECT timestamp, close
            FROM prices
            WHERE symbol = ?
            AND ({where_years})
            ORDER BY timestamp ASC
        """
        params = [ticker] + year_filters

        df = pd.read_sql_query(query, conn, params=params)
        conn.close()

        if df.empty:
            return None

        # convertiamo timestamp in datetime e settiamo come index
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp")

        # ritorniamo solo la serie Close
        return df["close"]

    def granger_test_exists(self, ticker_a: str, ticker_b: str, year: str) -> bool:
        """
        Ritorna True se esistono già risultati del test di Granger
        per la coppia (ticker_a, ticker_b, year).
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        query = """
            SELECT 1
            FROM results
            WHERE ticker_a = ?
            AND ticker_b = ?
            AND year = ?
            LIMIT 1
        """
        cursor.execute(query, (ticker_a, ticker_b, year))
        row = cursor.fetchone()
        return row is not None

    
    def load_all_tickers(self):
        """
        Restituisce una lista di simboli di tutti i ticker presenti nella tabella tickers.
        Esempio: ['AAPL', 'NVDA', 'TSLA']
        """
        import sqlite3

        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute("SELECT symbol FROM tickers")
        rows = cur.fetchall()

        conn.close()

        # Estrai solo i simboli
        return [r[0] for r in rows]



