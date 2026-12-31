import yfinance as yf
from datetime import datetime
from dateutil.relativedelta import relativedelta
import os


def scarica_titolo_old(symbol, year_month, mesi, folder="."):
    """
    Scarica i dati storici di un titolo utilizzando anno-mese e numero di mesi
    e salva un CSV con nome: symbol_anno_mese_num_mesi.csv
    """

    # Calcolo della data di inizio
    start = datetime.strptime(year_month, "%Y-%m")
    
    # Calcolo della data di fine
    end = start + relativedelta(months=mesi)

    # Download dei dati
    df = yf.download(symbol, start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"))

    # Nome file CSV richiesto: symbol_anno_mese_num_mesi.csv
    year = start.year
    month = f"{start.month:02d}"

    filename = f"{folder}/{symbol}_{year}_{month}_{mesi}.csv"

    # Salvataggio CSV
    df.to_csv(filename)

    print(f"Dati salvati in: {filename}")
    return df

def scarica_titolo(symbol, year_month, mesi, folder="."):
    """
    Scarica i dati storici di un titolo utilizzando anno-mese e numero di mesi
    e salva un CSV con nome: symbol_anno_mese_num_mesi.csv
    Scrive il file SOLO se il dataframe contiene dati.
    """

    # Calcolo data di inizio
    start = datetime.strptime(year_month, "%Y-%m")
    end = start + relativedelta(months=mesi)

    # Download dati
    df = yf.download(
        symbol,
        start=start.strftime("%Y-%m-%d"),
        end=end.strftime("%Y-%m-%d"),
        auto_adjust=True
    )

    # Nome file
    year = start.year
    month = f"{start.month:02d}"
    filename = f"{folder}/{symbol}_{year}_{month}_{mesi}.csv"

    # Se nessun dato scaricato → non salvare
    if df is None or df.empty:
        print(f"⚠ Nessun dato disponibile per {symbol} ({year_month} + {mesi} mesi). CSV non creato.")
        return None

    # Assicura che la directory esista
    os.makedirs(folder, exist_ok=True)

    # Scrive il file solo se df ha dati
    df.to_csv(filename)
    print(f"✔ Dati salvati in: {filename}")

    return df

if __name__ == "__main__":
    #df = scarica_titolo("AAPL", "2023-01", 6)
    df = scarica_titolo("RHM.DE", "2023-01", 6)
    
    print(df)