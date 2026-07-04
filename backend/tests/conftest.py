"""Prépare l'environnement de test AVANT d'importer l'application :
- bascule DATABASE_URL vers une base dédiée (projetcde_test), créée si absente ;
- recrée le schéma à chaque session de test ;
- fournit un client HTTP de test et des jetons pour trois profils (2 employés, 1 admin)."""

import os

import psycopg2
import pytest
from dotenv import load_dotenv
from sqlalchemy.engine import make_url

load_dotenv()

NOM_BASE_TEST = "projetcde_test"

_url_dev = make_url(os.environ["DATABASE_URL"])
_url_test = _url_dev.set(database=NOM_BASE_TEST)
# Doit être fait avant tout import de app.* : app.config lit la variable à l'import
os.environ["DATABASE_URL"] = _url_test.render_as_string(hide_password=False)


def _creer_base_test_si_absente():
    connexion = psycopg2.connect(
        host=_url_dev.host,
        port=_url_dev.port or 5432,
        user=_url_dev.username,
        password=_url_dev.password,
        dbname="postgres",  # base d'administration, toujours présente
    )
    connexion.autocommit = True
    with connexion.cursor() as curseur:
        curseur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (NOM_BASE_TEST,))
        if curseur.fetchone() is None:
            curseur.execute(f'CREATE DATABASE "{NOM_BASE_TEST}"')
    connexion.close()


_creer_base_test_si_absente()

from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402, F401 — enregistre les modèles sur Base
from app.auth import hash_password  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Categorie, Employe  # noqa: E402

MDP_TEST = "motdepasse-test"


@pytest.fixture(scope="session", autouse=True)
def base_de_test():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    session = SessionLocal()
    try:
        session.add_all([
            Employe(nom="Un", prenom="Employe", mail="employe1@test.com",
                    mot_de_passe=hash_password(MDP_TEST), role="EMPLOYE"),
            Employe(nom="Deux", prenom="Employe", mail="employe2@test.com",
                    mot_de_passe=hash_password(MDP_TEST), role="EMPLOYE"),
            Employe(nom="Admin", prenom="Test", mail="admin@test.com",
                    mot_de_passe=hash_password(MDP_TEST), role="ADMINISTRATEUR"),
        ])
        for nom in ["Facture", "Contrat", "Rapport", "Courrier", "Autre"]:
            session.add(Categorie(nom=nom, description="catégorie de test"))
        session.commit()
    finally:
        session.close()
    yield


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def _connexion(client: TestClient, mail: str) -> dict:
    reponse = client.post("/auth/login", data={"username": mail, "password": MDP_TEST})
    assert reponse.status_code == 200, reponse.text
    return {"Authorization": f"Bearer {reponse.json()['access_token']}"}


@pytest.fixture(scope="session")
def entetes_employe1(client, base_de_test):
    return _connexion(client, "employe1@test.com")


@pytest.fixture(scope="session")
def entetes_employe2(client, base_de_test):
    return _connexion(client, "employe2@test.com")


@pytest.fixture(scope="session")
def entetes_admin(client, base_de_test):
    return _connexion(client, "admin@test.com")
