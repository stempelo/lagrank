import os
import smtplib
from datetime import datetime
from email.mime.text import MIMEText

from predictor import Predictor


def send_html_email(subject: str, html_content: str) -> None:
    sender = os.environ.get("LAGRANK_SMTP_FROM", "").strip()
    recipients = [
        address.strip()
        for address in os.environ.get("LAGRANK_SMTP_TO", "").split(",")
        if address.strip()
    ]
    app_password = os.environ.get("LAGRANK_SMTP_APP_PASSWORD", "")

    if not sender or not recipients or not app_password:
        raise SystemExit(
            "Configura LAGRANK_SMTP_FROM, LAGRANK_SMTP_TO "
            "e LAGRANK_SMTP_APP_PASSWORD prima dell'invio."
        )

    message = MIMEText(html_content, "html", "utf-8")
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = ", ".join(recipients)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(sender, app_password)
        server.send_message(message)

    print("Email inviata!")


def main():
    now = datetime.now()
    predictor = Predictor("results.db")
    result = predictor.build_daily_portfolio(now.strftime("%Y-%m-%d"))
    report = predictor.json_to_html_div(result)
    html_content = f"""<html><body>
      <h2>Ciao!</h2>
      <p>Report di LagRank.</p>
      {report}
    </body></html>"""
    send_html_email(now.strftime("LagRank %Y-%m-%d %H:%M:%S"), html_content)


if __name__ == "__main__":
    main()
