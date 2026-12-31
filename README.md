# LagRank

LagRank è un esperimento Python che combina i rendimenti azionari recenti con risultati di test di Granger già calcolati per generare una classifica di ticker in HTML.

## Prova riproducibile

Con Python 3.13 e `uv`, esegui questi comandi dalla radice del progetto.

```bash
uv sync --locked
uv run --locked python src/demo.py > report-demo.html
```

Apri `report-demo.html` nel browser. La demo genera un database temporaneo con dati sintetici e produce il ranking atteso qui sotto. Una volta installate le dipendenze, funziona offline.

| Posizione | Ticker fittizio | Score | Rendimento stimato |
| ---: | --- | ---: | ---: |
| 1 | SIM-B | 0.3333 | 0.4456% |
| 2 | SIM-A | -1.0 | -1.9836% |

La [documentazione di LagRank](docs/LagRank.md) descrive l'architettura, la formula del ranking, la prova sullo snapshot locale e la configurazione per usare quotazioni e risultati propri.
