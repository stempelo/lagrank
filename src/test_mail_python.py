from datetime import datetime

from predictor_mail import send_html_email


def main():
    subject = datetime.now().strftime("LagRank, prova SMTP %Y-%m-%d %H:%M:%S")
    html_content = """<html><body>
      <h2>Prova di invio LagRank</h2>
      <p>Messaggio HTML di verifica SMTP.</p>
    </body></html>"""
    send_html_email(subject, html_content)


if __name__ == "__main__":
    main()
