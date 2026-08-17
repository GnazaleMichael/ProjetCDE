"""Brique d'envoi d'e-mails (OTP 2FA + liens d'activation).

Si aucun serveur SMTP n'est configuré (SMTP_HOST vide), l'e-mail est affiché dans la
console du backend au lieu d'être envoyé — ce qui permet de développer et de tester
les flux d'authentification sans dépendre d'un compte e-mail réel.
"""

import smtplib
from email.message import EmailMessage

from app.config import SMTP_FROM, SMTP_HOST, SMTP_PASSWORD, SMTP_PORT, SMTP_USER


def envoyer_email(destinataire: str, sujet: str, corps: str) -> None:
    if not SMTP_HOST:
        # Mode console (aucun SMTP configuré)
        print("\n" + "=" * 64)
        print(f"[E-MAIL — mode console]  À : {destinataire}")
        print(f"Sujet : {sujet}")
        print("-" * 64)
        print(corps)
        print("=" * 64 + "\n")
        return

    message = EmailMessage()
    message["From"] = SMTP_FROM
    message["To"] = destinataire
    message["Subject"] = sujet
    message.set_content(corps)

    # Port 465 = SSL implicite (SMTPS) ; port 587 (ou autre) = STARTTLS
    if SMTP_PORT == 465:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=15) as serveur:
            if SMTP_USER:
                serveur.login(SMTP_USER, SMTP_PASSWORD)
            serveur.send_message(message)
    else:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as serveur:
            serveur.starttls()
            if SMTP_USER:
                serveur.login(SMTP_USER, SMTP_PASSWORD)
            serveur.send_message(message)
