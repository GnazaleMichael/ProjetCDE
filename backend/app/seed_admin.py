from app.auth import hash_password
from app.database import SessionLocal
from app.models import Employe

MAIL_ADMIN = "admin@metrics-decisions.com"


def seed():
    session = SessionLocal()
    try:
        existant = session.query(Employe).filter(Employe.mail == MAIL_ADMIN).first()
        if existant:
            print(f"Administrateur de test déjà présent : {existant.id_compte}")
            return

        admin = Employe(
            nom="Admin",
            prenom="Test",
            mail=MAIL_ADMIN,
            mot_de_passe=hash_password("adminpass123"),
            role="ADMINISTRATEUR",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        print(f"Administrateur de test créé : {admin.id_compte}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
