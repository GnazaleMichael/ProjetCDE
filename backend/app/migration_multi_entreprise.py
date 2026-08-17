"""Migration multi-entreprise (Phase 1) — additive et idempotente.

Fait évoluer une base EXISTANTE vers le modèle multi-entreprise sans perte de données :
- crée la table `entreprises` et une entreprise par défaut ;
- ajoute `entreprise_id` aux employés et catégories, `origine` aux catégories ;
- rattache les employés (hors SUPERADMIN) et catégories existants à l'entreprise par défaut ;
- remplace l'unicité globale du nom de catégorie par une unicité par entreprise.

Sur une base neuve, `create_tables` suffit ; ce script ne sert qu'aux bases déjà peuplées.
Ré-exécutable sans effet de bord.
"""

import uuid

from sqlalchemy import text

from app.database import engine

ENTREPRISE_PAR_DEFAUT = "Metrics & Decisions"


def migrer():
    with engine.begin() as cx:
        # 1. Table entreprises
        cx.execute(text("""
            CREATE TABLE IF NOT EXISTS entreprises (
                id_entreprise UUID PRIMARY KEY,
                nom VARCHAR(200) UNIQUE NOT NULL,
                date_creation TIMESTAMP NOT NULL DEFAULT now(),
                statut BOOLEAN NOT NULL DEFAULT true
            )
        """))

        # 2. Entreprise par défaut (pour rattacher l'existant)
        id_defaut = cx.execute(
            text("SELECT id_entreprise FROM entreprises WHERE nom = :nom"),
            {"nom": ENTREPRISE_PAR_DEFAUT},
        ).scalar()
        if id_defaut is None:
            id_defaut = uuid.uuid4()
            cx.execute(
                text("INSERT INTO entreprises (id_entreprise, nom) VALUES (:id, :nom)"),
                {"id": id_defaut, "nom": ENTREPRISE_PAR_DEFAUT},
            )
            print(f"Entreprise par défaut créée : {id_defaut}")
        else:
            print(f"Entreprise par défaut déjà présente : {id_defaut}")

        # 3. Nouvelles colonnes
        cx.execute(text(
            "ALTER TABLE employes ADD COLUMN IF NOT EXISTS entreprise_id UUID "
            "REFERENCES entreprises(id_entreprise)"
        ))
        cx.execute(text(
            "ALTER TABLE categories ADD COLUMN IF NOT EXISTS entreprise_id UUID "
            "REFERENCES entreprises(id_entreprise)"
        ))
        cx.execute(text(
            "ALTER TABLE categories ADD COLUMN IF NOT EXISTS origine VARCHAR(20) "
            "NOT NULL DEFAULT 'MANUELLE'"
        ))

        # 4. Rattachement de l'existant à l'entreprise par défaut
        #    (les employés SUPERADMIN restent hors entreprise : entreprise_id NULL)
        n_emp = cx.execute(
            text("UPDATE employes SET entreprise_id = :id "
                 "WHERE entreprise_id IS NULL AND role <> 'SUPERADMIN'"),
            {"id": id_defaut},
        ).rowcount
        n_cat = cx.execute(
            text("UPDATE categories SET entreprise_id = :id WHERE entreprise_id IS NULL"),
            {"id": id_defaut},
        ).rowcount
        print(f"Rattachés à l'entreprise par défaut : {n_emp} employé(s), {n_cat} catégorie(s)")

        # 5. Unicité du nom : globale -> par entreprise
        cx.execute(text("ALTER TABLE categories DROP CONSTRAINT IF EXISTS categories_nom_key"))
        cx.execute(text("""
            DO $$ BEGIN
                IF NOT EXISTS (
                    SELECT 1 FROM pg_constraint WHERE conname = 'uq_categorie_entreprise_nom'
                ) THEN
                    ALTER TABLE categories
                        ADD CONSTRAINT uq_categorie_entreprise_nom UNIQUE (entreprise_id, nom);
                END IF;
            END $$;
        """))

    print("Migration multi-entreprise terminée.")


if __name__ == "__main__":
    migrer()
