"""Tests d'API de bout en bout : sécurité, isolation des documents, règles métier.
L'appel au moteur IA est simulé (monkeypatch) : on teste notre logique, pas le modèle."""

FAUSSE_REPONSE_IA = {"categorie": "Facture", "score": 0.9, "resume": "Résumé de test."}


def _deposer_txt(client, entetes, monkeypatch, reponse_ia=None, contenu=b"FACTURE N 123 montant 100 EUR"):
    monkeypatch.setattr("app.main.classifier", lambda texte, categories: reponse_ia or FAUSSE_REPONSE_IA)
    return client.post(
        "/documents",
        headers=entetes,
        files=[("fichiers", ("doc_test.txt", contenu, "text/plain"))],
    )


def test_health(client):
    assert client.get("/health").status_code == 200


def test_login_identifiants_invalides(client):
    reponse = client.post("/auth/login", data={"username": "employe1@test.com", "password": "faux"})
    assert reponse.status_code == 401


def test_acces_refuse_sans_token(client):
    assert client.get("/documents").status_code == 401
    assert client.get("/metriques").status_code == 401


def test_depot_et_classification(client, entetes_employe1, monkeypatch):
    reponse = _deposer_txt(client, entetes_employe1, monkeypatch)
    assert reponse.status_code == 200
    resultat = reponse.json()["resultats"][0]
    assert resultat["statut"] == "classe"
    assert resultat["categorie"] == "Facture"
    assert resultat["score"] == 0.9


def test_categorie_inconnue_retombe_sur_autre(client, entetes_employe1, monkeypatch):
    """EF-16 : une catégorie renvoyée par l'IA mais absente de la base => repli « Autre »."""
    reponse = _deposer_txt(
        client, entetes_employe1, monkeypatch,
        reponse_ia={"categorie": "CategorieInventee", "score": 0.7, "resume": "x"},
    )
    assert reponse.json()["resultats"][0]["categorie"] == "Autre"


def test_texte_insuffisant_classe_en_autre_score_nul(client, entetes_employe1):
    """Un fichier sans texte exploitable ne doit pas être envoyé à l'IA :
    repli « Autre » avec score 0 (pas de mock nécessaire : l'IA ne doit pas être appelée)."""
    reponse = client.post(
        "/documents",
        headers=entetes_employe1,
        files=[("fichiers", ("vide.txt", b"", "text/plain"))],
    )
    resultat = reponse.json()["resultats"][0]
    assert resultat["statut"] == "classe"
    assert resultat["categorie"] == "Autre"
    assert resultat["score"] == 0.0


def test_format_non_supporte_refuse(client, entetes_employe1):
    reponse = client.post(
        "/documents",
        headers=entetes_employe1,
        files=[("fichiers", ("script.exe", b"binaire", "application/octet-stream"))],
    )
    assert reponse.json()["resultats"][0]["statut"] == "refuse"


def test_isolation_entre_employes(client, entetes_employe1, entetes_employe2, monkeypatch):
    """NFR Sécurité : un employé ne voit ni ne modifie les documents d'un autre."""
    id_doc = _deposer_txt(client, entetes_employe1, monkeypatch).json()["resultats"][0]["id_doc"]

    ids_visibles_par_2 = {d["id_doc"] for d in client.get("/documents", headers=entetes_employe2).json()}
    assert id_doc not in ids_visibles_par_2

    # Suppression et correction par un autre employé : 404 (sans révéler l'existence du document)
    assert client.delete(f"/documents/{id_doc}", headers=entetes_employe2).status_code == 404
    reponse = client.post(
        f"/documents/{id_doc}/corriger",
        headers=entetes_employe2,
        json={"nouvelle_categorie": "Contrat"},
    )
    assert reponse.status_code == 404


def test_correction_conserve_historique(client, entetes_employe1, monkeypatch):
    """EF-20/21 : la correction change la catégorie et marque corrige_manuellement."""
    id_doc = _deposer_txt(client, entetes_employe1, monkeypatch).json()["resultats"][0]["id_doc"]

    reponse = client.post(
        f"/documents/{id_doc}/corriger",
        headers=entetes_employe1,
        json={"nouvelle_categorie": "Contrat"},
    )
    assert reponse.status_code == 200
    corrige = reponse.json()
    assert corrige["categorie"] == "Contrat"
    assert corrige["corrige_manuellement"] is True


def test_comptes_reserves_aux_admins(client, entetes_employe1):
    assert client.get("/comptes", headers=entetes_employe1).status_code == 403


def test_admin_ne_peut_pas_se_desactiver(client, entetes_admin):
    """EF-05 : protection contre l'auto-verrouillage."""
    comptes = client.get("/comptes", headers=entetes_admin).json()
    id_admin = next(c["id_compte"] for c in comptes if c["mail"] == "admin@test.com")

    reponse = client.patch(f"/comptes/{id_admin}/statut", headers=entetes_admin, json={"statut": False})
    assert reponse.status_code == 400


def test_metriques_accessibles_admin_seulement(client, entetes_admin, entetes_employe1):
    assert client.get("/metriques", headers=entetes_admin).status_code == 200
    assert client.get("/metriques", headers=entetes_employe1).status_code == 403
