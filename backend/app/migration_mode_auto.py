"""Migration mode auto (EF-16b) — additive et idempotente.

Ajoute la colonne `mode_classification` aux documents existants (valeur par défaut
« supervise », le comportement historique). Sur une base neuve, `create_tables` suffit.
"""

from sqlalchemy import text

from app.database import engine


def migrer():
    with engine.begin() as cx:
        cx.execute(text(
            "ALTER TABLE documents ADD COLUMN IF NOT EXISTS mode_classification "
            "VARCHAR(20) NOT NULL DEFAULT 'supervise'"
        ))
    print("Migration mode auto terminée.")


if __name__ == "__main__":
    migrer()
