from app.database import SessionLocal
from app.models import Categorie

CATEGORIES_DEPART = ["Facture", "Contrat", "Rapport", "Courrier", "Autre"]


def seed():
    session = SessionLocal()
    try:
        existantes = {nom for (nom,) in session.query(Categorie.nom).all()}
        ajoutees = []
        for nom in CATEGORIES_DEPART:
            if nom not in existantes:
                session.add(Categorie(nom=nom, description=f"Catégorie de démarrage : {nom}"))
                ajoutees.append(nom)
        session.commit()
        print(f"Catégories ajoutées : {ajoutees or 'aucune (déjà présentes)'}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
