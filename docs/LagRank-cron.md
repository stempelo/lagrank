# Pianificare LagRank con cron

Il crontab locale contiene due righe commentate per LagRank. Gli esempi qui sotto riprendono gli orari, l'uso di `uv` e la scrittura dei log in append.

| Operazione | Espressione cron | Orario |
| --- | --- | --- |
| Aggiornare le quotazioni recenti | `0 5 * * *` | Ogni giorno alle 05:00 |
| Generare e inviare il report | `0 13 * * *` | Ogni giorno alle 13:00 |

Gli orari seguono il fuso usato dal servizio cron. L'invio delle 13:00 è un'attività indipendente. Anche se l'aggiornamento delle 05:00 fallisce, il report può partire usando i dati già presenti.

## Preparazione

1. Dalla radice del progetto, esegui `uv sync --locked`. Per l'aggiornamento e il report serve un database locale con i dati descritti nella [documentazione di LagRank](LagRank.md#uso-con-dati-propri).
2. Per l'invio via email, prepara il file locale `.env` secondo la [configurazione SMTP](LagRank.md#configurazione-smtp). Il crontab fa riferimento al file e le credenziali rimangono in locale.
3. Usa `pwd` dalla radice di LagRank per ottenere il percorso del progetto. Usa `command -v uv` per trovare il percorso assoluto dell'eseguibile. Imposta i due valori nel crontab al posto dei segnaposto.
4. Crea la cartella dei log fuori dal repository.

```bash
mkdir -p "$HOME/.local/state/lagrank"
```

## Configurazione

Apri il crontab dell'utente con `crontab -e` e aggiungi questo blocco. Le righe di pianificazione devono restare su una sola riga ciascuna.

```cron
SHELL=/bin/bash
LAGRANK_DIR=/percorso/assoluto/lagrank
LAGRANK_UV=/percorso/assoluto/uv

0 5 * * * (cd "$LAGRANK_DIR" && "$LAGRANK_UV" run --locked python src/download_last_data.py) >> "$HOME/.local/state/lagrank/quotazioni.log" 2>&1
0 13 * * * (cd "$LAGRANK_DIR" && set -a && source ./.env && set +a && "$LAGRANK_UV" run --locked python src/predictor_mail.py) >> "$HOME/.local/state/lagrank/report.log" 2>&1
```

`cd` fa partire gli script dalla directory che contiene `results.db`. Nel job delle 13:00, `set -a` esporta le variabili caricate da `.env` per il processo Python. Entrambi i job scrivono l'output e gli errori nei rispettivi log.

Per ottenere solo il report HTML, puoi usare questa riga al posto del job SMTP.

```cron
0 13 * * * (cd "$LAGRANK_DIR" && "$LAGRANK_UV" run --locked python src/predictor.py > "$HOME/.local/state/lagrank/report.html") >> "$HOME/.local/state/lagrank/report.log" 2>&1
```

## Verifica

Dopo aver salvato, usa `crontab -l` per controllare che le righe siano presenti e prive del carattere di commento `#` all'inizio. Dopo la prima esecuzione, controlla il log corrispondente.

```bash
tail -n 40 "$HOME/.local/state/lagrank/quotazioni.log"
tail -n 40 "$HOME/.local/state/lagrank/report.log"
```

Il download storico con `src/download_all_csv.py` resta in esecuzione e ripete le scansioni. Il job giornaliero usa `src/download_last_data.py`, che termina quando l'aggiornamento riesce.
