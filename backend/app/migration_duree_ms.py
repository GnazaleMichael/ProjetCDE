"""Migration : durée de traitement (partie instrumentation) — additive et idempotente.

Ajoute la colonne `duree_ms` (durée d'inférence IA en millisecondes) à la table
`classifications`. NULL pour les classifications existantes et pour les replis sans
appel IA. Sur une base neuve, `create_tables` suffit.
"""

from sqlalchemy import text

from app.database import engine


def migrer():
    with engine.begin() as cx:
        cx.execute(text("ALTER TABLE classifications ADD COLUMN IF NOT EXISTS duree_ms INTEGER"))
    print("Migration duree_ms terminée.")


if __name__ == "__main__":
    migrer()
