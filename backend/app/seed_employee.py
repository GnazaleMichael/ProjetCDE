from app.auth import hash_password
from app.database import SessionLocal
from app.models import Employe
from app.seed_admin import obtenir_ou_creer_entreprise

MAIL_TEST = "test@metrics-decisions.com"


def seed():
    session = SessionLocal()
    try:
        existant = session.query(Employe).filter(Employe.mail == MAIL_TEST).first()
        if existant:
            print(f"Employé de test déjà présent : {existant.id_compte}")
            return

        entreprise = obtenir_ou_creer_entreprise(session)
        employe = Employe(
            nom="Test",
            prenom="Employe",
            mail=MAIL_TEST,
            mot_de_passe=hash_password("motdepasse123"),
            role="EMPLOYE",
            entreprise_id=entreprise.id_entreprise,
        )
        session.add(employe)
        session.commit()
        session.refresh(employe)
        print(f"Employé de test créé : {employe.id_compte}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
