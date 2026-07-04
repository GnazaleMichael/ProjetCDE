"""Répare les classifications en double créées par la course entre la tâche de lot
et la boucle de reprise (avant l'ajout du verrou) :
- supprime les classifications automatiques excédentaires (on garde la plus ancienne,
  qui est la vraie prédiction d'origine du modèle) ;
- s'assure qu'une seule classification par document porte est_actuelle=True
  (la plus récente, correction manuelle incluse)."""

from app.database import SessionLocal
from app.models import Document


def nettoyer():
    session = SessionLocal()
    try:
        doublons_supprimes = 0
        actuelles_corrigees = 0

        for document in session.query(Document).all():
            classifs = sorted(document.classifications, key=lambda c: c.date_classification)
            if not classifs:
                continue

            automatiques = [c for c in classifs if not c.corrige_manuellement]
            doublons = automatiques[1:]  # on garde la première prédiction du modèle
            for doublon in doublons:
                session.delete(doublon)
                doublons_supprimes += 1

            restantes = [c for c in classifs if c not in doublons]
            for c in restantes:
                if c.est_actuelle:
                    c.est_actuelle = False
                    actuelles_corrigees += 1
            restantes[-1].est_actuelle = True  # la plus récente redevient l'actuelle

        session.commit()
        print(f"Doublons supprimés : {doublons_supprimes}")
        print(f"Documents re-pointés sur leur classification la plus récente : OK")
    finally:
        session.close()


if __name__ == "__main__":
    nettoyer()
