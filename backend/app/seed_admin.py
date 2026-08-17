from app.auth import hash_password
from app.database import SessionLocal
from app.models import Employe, Entreprise

MAIL_ADMIN = "admin@metrics-decisions.com"
ENTREPRISE_DEFAUT = "Metrics & Decisions"


def obtenir_ou_creer_entreprise(session, nom=ENTREPRISE_DEFAUT):
    """Entreprise de démarrage à laquelle rattacher l'admin et les catégories de test."""
    entreprise = session.query(Entreprise).filter(Entreprise.nom == nom).first()
    if entreprise is None:
        entreprise = Entreprise(nom=nom)
        session.add(entreprise)
        session.commit()
        session.refresh(entreprise)
    return entreprise


def seed():
    session = SessionLocal()
    try:
        existant = session.query(Employe).filter(Employe.mail == MAIL_ADMIN).first()
        if existant:
            print(f"Administrateur de test déjà présent : {existant.id_compte}")
            return

        entreprise = obtenir_ou_creer_entreprise(session)
        admin = Employe(
            nom="Admin",
            prenom="Test",
            mail=MAIL_ADMIN,
            mot_de_passe=hash_password("adminpass123"),
            role="ADMINISTRATEUR",
            entreprise_id=entreprise.id_entreprise,
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        print(f"Administrateur de test créé : {admin.id_compte} (entreprise {entreprise.nom})")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
