from app.database import SessionLocal
from app.models import Categorie
from app.seed_admin import obtenir_ou_creer_entreprise

CATEGORIES_DEPART = ["Facture", "Contrat", "Rapport", "Courrier", "Autre"]


def seed():
    session = SessionLocal()
    try:
        entreprise = obtenir_ou_creer_entreprise(session)
        existantes = {
            nom for (nom,) in session.query(Categorie.nom)
            .filter(Categorie.entreprise_id == entreprise.id_entreprise).all()
        }
        ajoutees = []
        for nom in CATEGORIES_DEPART:
            if nom not in existantes:
                session.add(Categorie(
                    nom=nom,
                    description=f"Catégorie de démarrage : {nom}",
                    entreprise_id=entreprise.id_entreprise,
                ))
                ajoutees.append(nom)
        session.commit()
        print(f"Catégories ajoutées ({entreprise.nom}) : {ajoutees or 'aucune (déjà présentes)'}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
