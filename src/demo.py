"""Genera un report HTML riproducibile usando soltanto dati sintetici."""

from pathlib import Path
from tempfile import TemporaryDirectory

from predictor import Predictor
from results_db import ResultsDB


def main():
    prices = {
        "SIM-A": [100, 102, 101, 104],
        "SIM-B": [100, 99, 100, 98],
    }

    with TemporaryDirectory(prefix="lagrank-") as directory:
        db_path = Path(directory) / "demo.db"
        database = ResultsDB(db_path)

        for symbol, closes in prices.items():
            database.save_ticker(symbol, "SIM", "Serie sintetica")
            for day, close in enumerate(closes, start=6):
                timestamp = f"2025-01-{day:02d}T00:00:00"
                database.save_price(symbol, timestamp, close, close, close, close, 1000)

        database.save_result("SIM-A", "SIM-B", "2024", 1, "ssr_ftest", 10.0, 0.01)
        database.save_result("SIM-A", "SIM-B", "2024", 2, "ssr_ftest", 8.0, 0.02)
        database.save_result("SIM-B", "SIM-A", "2024", 1, "ssr_ftest", 8.0, 0.02)

        predictor = Predictor(db_path)
        result = predictor.build_daily_portfolio("2025-01-10", lag=3)
        print(predictor.json_to_html_div(result))


if __name__ == "__main__":
    main()
