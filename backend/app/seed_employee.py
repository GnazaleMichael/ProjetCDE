from app.auth import hash_password
from app.database import SessionLocal
from app.models import Employe

MAIL_TEST = "test@metrics-decisions.com"


def seed():
    session = SessionLocal()
    try:
        existant = session.query(Employe).filter(Employe.mail == MAIL_TEST).first()
        if existant:
            print(f"Employé de test déjà présent : {existant.id_compte}")
            return

        employe = Employe(
            nom="Test",
            prenom="Employe",
            mail=MAIL_TEST,
            mot_de_passe=hash_password("motdepasse123"),
            role="EMPLOYE",
        )
        session.add(employe)
        session.commit()
        session.refresh(employe)
        print(f"Employé de test créé : {employe.id_compte}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
