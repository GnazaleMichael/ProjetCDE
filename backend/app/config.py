import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
SECRET_KEY = os.environ["SECRET_KEY"]
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "gemma3:4b")

# Moteur de classification : "ollama" (local, confidentialite) ou "claude" (API en ligne).
# Bascule temporaire pour la demonstration ; le mode local reste le defaut.
MOTEUR_IA = os.environ.get("MOTEUR_IA", "ollama").strip().lower()
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5")

# Envoi d'e-mails (OTP 2FA + liens d'activation). Si SMTP_HOST est vide, la brique
# e-mail bascule en mode console (le contenu s'affiche dans le terminal du backend).
SMTP_HOST = os.environ.get("SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("SMTP_FROM", SMTP_USER or "no-reply@metrics-decisions.com")
# Base d'URL du frontend, pour construire les liens d'activation envoyés par e-mail
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

# Destinataire des demandes d'accès (formulaire public de la landing)
DEMANDE_DEST = os.environ.get("DEMANDE_DEST", "yann1@metrics-decisions.com")
