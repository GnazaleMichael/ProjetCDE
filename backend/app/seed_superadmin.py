from app.auth import hash_password
from app.database import SessionLocal
from app.models import Employe

MAIL_SUPERADMIN = "superadmin@metrics-decisions.com"


def seed():
    session = SessionLocal()
    try:
        existant = session.query(Employe).filter(Employe.mail == MAIL_SUPERADMIN).first()
        if existant:
            print(f"Super-administrateur déjà présent : {existant.id_compte}")
            return

        # entreprise_id volontairement NULL : le super-admin est l'éditeur de la
        # plateforme, il n'appartient à aucune entreprise cliente (EF-06b)
        superadmin = Employe(
            nom="Super",
            prenom="Admin",
            mail=MAIL_SUPERADMIN,
            mot_de_passe=hash_password("superadmin123"),
            role="SUPERADMIN",
            entreprise_id=None,
        )
        session.add(superadmin)
        session.commit()
        session.refresh(superadmin)
        print(f"Super-administrateur créé : {superadmin.id_compte}")
    finally:
        session.close()


if __name__ == "__main__":
    seed()
