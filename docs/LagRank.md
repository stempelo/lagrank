# LagRank

LagRank è un progetto Python che raccoglie quotazioni azionarie giornaliere e genera un ranking dei ticker per una data di riferimento. Combina i rendimenti recenti con risultati di test di causalità di Granger già presenti in SQLite. Il ranking può essere stampato come tabella HTML o inserito in un report via email.

## Architettura e flusso dei dati

```mermaid
flowchart LR
    Y["Yahoo Finance"] --> H["Download storico"]
    H --> C["prices_csv/*.csv"]
    Y --> U["Aggiornamento recente"]
    U --> D[("results.db")]
    D -->|Prezzi e risultati Granger| P["Predictor"]
    P --> T["Tabella HTML"]
    T --> S["Console"]
    T --> E["Email via SMTP"]
```

Il progetto si usa dalla riga di comando o importando le classi Python. I due flussi di acquisizione leggono i simboli dalla tabella `tickers`. Il download storico salva file CSV, mentre l'aggiornamento recente scrive direttamente in `prices`. Il predittore legge soltanto dal database e ricava da `prices` l'universo dei simboli da valutare. Nel codice disponibile manca un passaggio automatico dai CSV a SQLite.

| Componente | Responsabilità |
| --- | --- |
| [`src/download_all_csv.py`](../src/download_all_csv.py) | Scarica le finestre storiche mancanti per i simboli registrati. Parte da gennaio 2023, procede per semestri, salta i file già presenti e ripete ciclicamente la scansione. |
| [`src/yfinance_utility.py`](../src/yfinance_utility.py) | Implementa il download per simbolo e intervallo con `yfinance`. La funzione `scarica_titolo` usa prezzi rettificati e scrive il CSV solo quando riceve dati. |
| [`src/download_last_data.py`](../src/download_last_data.py) | Richiede barre giornaliere rettificate a partire da sette giorni di calendario prima della data di riferimento, passata come estremo finale. Elabora gruppi di dieci ticker e aggiorna SQLite per simbolo e timestamp. Lo script ritenta dopo 300 secondi in caso di eccezione. |
| [`src/results_db.py`](../src/results_db.py) | Crea le tabelle base e offre metodi per registrare ticker, salvare e leggere prezzi, risultati statistici e metadati delle analisi. `save_prices_from_df` accetta un DataFrame OHLCV con colonne MultiIndex `(campo, simbolo)`. |
| [`src/predictor.py`](../src/predictor.py) | Calcola i segnali per coppia ordinata di ticker, aggrega il ranking e lo converte in una tabella HTML. |
| [`src/predictor_mail.py`](../src/predictor_mail.py) | Genera il report per la data corrente e lo invia via Gmail con SMTP su SSL (porta 465). |
| [`src/test_mail_python.py`](../src/test_mail_python.py) | Invia un messaggio di prova via SMTP con la stessa configurazione del report. |
| [`src/demo.py`](../src/demo.py) | Crea un database temporaneo con dati sintetici e stampa il report HTML. |
| [`main.py`](../main.py) | Indica il comando per avviare la demo. Gli script in `src/` sono i punti di ingresso operativi. |

## Dati e persistenza

I CSV hanno nome `<simbolo>_<anno>_<mese>_<numero_mesi>.csv`. Quelli presenti usano l'intestazione multilivello di `yfinance`, con campo e ticker su due righe, data come indice e colonne Open, High, Low, Close e Volume (OHLCV).

| Tabella SQLite | Contenuto nello snapshot locale usato per la verifica |
| --- | --- |
| `tickers` | 29 simboli univoci con campi per mercato e descrizione. |
| `prices` | 30.983 barre OHLCV per 29 simboli, con date complessive dal 2 gennaio 2020 al 13 febbraio 2026 e chiave primaria composta `(symbol, timestamp)`. |
| `results` | 33.051 risultati per coppia direzionale, finestra di anni e lag. Ogni riga registra il nome del test, la statistica, il p-value e la data di creazione. Le finestre presenti sono `2022,2023` (lag da 1 a 5) e `2023,2024` (lag da 1 a 10). |
| `analyses` | Tabella per identificativo, descrizione, data e metadati dell'analisi. Nello snapshot è vuota. |

Lo snapshot locale comprende anche 269 CSV per 29 ticker. SQLite confronta i timestamp come stringhe ISO. L'aggiornamento recente li salva nel formato `YYYY-MM-DDTHH:MM:SS` ed esegue un upsert su `(symbol, timestamp)`. Lo snapshot ha già un vincolo su questa coppia. Un database creato da `ResultsDB` richiede l'indice univoco mostrato più avanti.

## Calcolo del ranking

1. Per la data di riferimento, `build_daily_portfolio(data, lag=10)` legge fino a `lag + 1` chiusure strettamente precedenti alla data per ciascun simbolo. Usa i ticker con abbastanza chiusure come sorgenti dei segnali e calcola i rendimenti semplici con `pct_change()`. Il lag conta le osservazioni disponibili nella serie.
2. Per ogni coppia sorgente-destinazione, il predittore usa i record `ssr_ftest` con `pvalue < 0.05`. Scarta i lag senza storico sufficiente e i p-value non positivi.
3. Per ogni lag valido, attribuisce il peso `1 / pvalue` al segno del rendimento storico della sorgente in quella posizione. Lo score della coppia è la media ponderata dei segni. In assenza di contributi validi lo score è zero.
4. Somma gli score direzionali in ingresso su ciascun ticker e ordina la classifica per score decrescente. Moltiplica lo score aggregato per la media dei rendimenti assoluti recenti del ticker per produrre `predicted_return`. Se manca lo storico recente del ticker, la stima percentuale è zero.

Il risultato contiene `date` e `tickers`. Ogni ticker riporta `rank`, `score` e `predicted_return`, formattato come stringa percentuale. Se mancano del tutto ticker o rendimenti, il metodo restituisce un dizionario con il campo `error`.

### Limiti del calcolo

- I risultati di Granger sono dati di ingresso già calcolati. Nel progetto mancano il codice che li genera e una procedura di backtest.
- La query filtra i risultati per coppia e significatività, senza usare la finestra `year` o la data di riferimento. Se più record significativi condividono lo stesso lag, l'ultimo letto sovrascrive i precedenti e la query non impone un ordinamento. Una valutazione storica può quindi usare statistiche di periodi successivi alla data richiesta.
- Lo score usa il segno dei rendimenti della sorgente e attribuisce il peso in base al p-value. `predicted_return` è una stima euristica, senza coefficienti di regressione stimati o calibrazione sui rendimenti futuri. L'output è una classifica, senza pesi di allocazione o esecuzione di ordini.

## Esecuzione locale

Il progetto richiede Python 3.13 e usa `uv` per l'ambiente. [`pyproject.toml`](../pyproject.toml) dichiara `python-dateutil` e `yfinance`. [`uv.lock`](../uv.lock) fissa, tra le altre versioni, `yfinance 0.2.66`, `pandas 2.3.3` e `numpy 2.3.5`. Il predittore importa direttamente pandas e NumPy, che arrivano come dipendenze transitive.

### Demo pubblica

Dalla radice del progetto, esegui:

```bash
uv sync --locked
uv run --locked python src/demo.py > report-demo.html
```

La demo usa otto barre di prezzo fittizie e tre risultati Granger assegnati nel codice per verificare il caricamento da SQLite, l'aggregazione dei segnali e la resa HTML. Con la data fissa del 10 gennaio 2025, `SIM-B` risulta primo con score `0.3333`, seguito da `SIM-A` con score `-1.0`. La demo elimina il database temporaneo al termine e funziona offline dopo l'installazione delle dipendenze.

### Uso con dati propri

Gli script operativi risolvono `results.db` e `prices_csv/` a partire dalla directory di esecuzione. Per inizializzare un database nuovo dalla radice del progetto, prepara un CSV con le colonne `symbol`, `exchange` e `description`, salvalo come `tickers.csv` in locale ed esegui:

```bash
uv run --locked python - <<'PY'
import sqlite3
from src.results_db import ResultsDB

db = ResultsDB("results.db")
db.load_tickers_from_csv("tickers.csv")
with sqlite3.connect(db.db_path) as connection:
    connection.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS prices_symbol_timestamp "
        "ON prices (symbol, timestamp)"
    )
PY
```

Popola `prices` con l'aggiornamento recente o con `ResultsDB.save_prices_from_df` usando serie storiche disponibili. Per ottenere segnali non nulli, carica anche i risultati di Granger calcolati a parte tramite `ResultsDB.save_result`. Il predittore usa `lag + 1` chiusure per ticker, quindi con il valore predefinito richiede almeno undici osservazioni. La sola finestra dell'aggiornamento recente non basta a riempirla.

### Verifica sullo snapshot locale

Sul database locale già popolato, il seguente comando ha prodotto una tabella HTML con 29 ticker. Lo snapshot e i CSV locali sono esclusi dal repository tramite [`.gitignore`](../.gitignore).

```bash
uv run --locked python - <<'PY'
from src.predictor import Predictor

predictor = Predictor("results.db")
result = predictor.build_daily_portfolio("2026-02-14")
print(predictor.json_to_html_div(result))
PY
```

### Comandi operativi

| Operazione | Comando e comportamento |
| --- | --- |
| Aggiornare le quotazioni recenti | `uv run --locked python src/download_last_data.py`. Richiede accesso a Yahoo Finance e modifica `results.db`. |
| Scaricare lo storico | `uv run --locked python src/download_all_csv.py`. Richiede accesso a Yahoo Finance, scrive in `prices_csv/` ed esegue scansioni continue fino a interruzione manuale. Un CSV già presente, anche parziale, viene saltato. |
| Generare il report di oggi | `uv run --locked python src/predictor.py`. Legge il database locale e stampa l'HTML. |
| Inviare il report | `uv run --locked python src/predictor_mail.py`. Calcola e invia subito il report agli indirizzi configurati, con accesso al server SMTP. |
| Provare l'invio SMTP | `uv run --locked python src/test_mail_python.py`. Invia un messaggio HTML di prova senza leggere il database. |

### Configurazione SMTP

| Variabile di ambiente | Valore |
| --- | --- |
| `LAGRANK_SMTP_FROM` | Indirizzo dell'account Gmail mittente. |
| `LAGRANK_SMTP_TO` | Uno o più indirizzi destinatari, separati da virgola. |
| `LAGRANK_SMTP_APP_PASSWORD` | Password applicativa dell'account mittente. |

Copia il [modello `.env.example`](../.env.example) in un file locale `.env` se non ne hai già uno. Compila i valori tra virgolette. Git ignora `.env` e include il modello con i campi vuoti.

```bash
cp -n .env.example .env
```

Dopo aver compilato `.env`, carica le variabili nella shell Bash prima di eseguire lo script desiderato.

```bash
set -a
source ./.env
set +a
```

L'invio avviene quando si esegue uno dei due script email. Per pianificare l'aggiornamento e il report, consulta la [guida a cron](LagRank-cron.md). La verifica locale ha coperto il ranking e la resa HTML. I download e l'invio SMTP effettivo sono descritti a partire dal sorgente.
