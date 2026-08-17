"""Migration authentification par e-mail (EF-01b / EF-02b) — additive et idempotente.

Ajoute aux comptes existants les colonnes nécessaires au 2FA (OTP) et à l'activation
de compte. Sur une base neuve, `create_tables` suffit.
"""

from sqlalchemy import text

from app.database import engine

COLONNES = [
    "otp_hash VARCHAR(255)",
    "otp_expiration TIMESTAMP",
    "activation_hash VARCHAR(255)",
    "activation_expiration TIMESTAMP",
]


def migrer():
    with engine.begin() as cx:
        for colonne in COLONNES:
            cx.execute(text(f"ALTER TABLE employes ADD COLUMN IF NOT EXISTS {colonne}"))
    print("Migration authentification par e-mail terminée.")


if __name__ == "__main__":
    migrer()
