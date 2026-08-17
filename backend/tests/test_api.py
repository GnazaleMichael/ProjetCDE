"""Tests d'API de bout en bout : sécurité, isolation des documents, règles métier.
L'appel au moteur IA est simulé (monkeypatch) : on teste notre logique, pas le modèle."""

FAUSSE_REPONSE_IA = {"categorie": "Facture", "score": 0.9, "resume": "Résumé de test."}


def _token_2fa(client, mail, mot_de_passe):
    """Login en deux temps (mot de passe puis OTP fixé à 000000 en test)."""
    client.post("/auth/login", data={"username": mail, "password": mot_de_passe})
    reponse = client.post("/auth/verifier-otp", json={"mail": mail, "code": "000000"})
    assert reponse.status_code == 200, reponse.text
    return reponse.json()["access_token"]


def _deposer_txt(client, entetes, monkeypatch, reponse_ia=None, contenu=b"FACTURE N 123 montant 100 EUR"):
    monkeypatch.setattr(
        "app.main.classifier",
        lambda texte, categories, mode="supervise": reponse_ia or FAUSSE_REPONSE_IA,
    )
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
    """EF-16 : en mode supervisé, une catégorie renvoyée par l'IA mais absente => repli « Autre »."""
    reponse = _deposer_txt(
        client, entetes_employe1, monkeypatch,
        reponse_ia={"categorie": "CategorieInventee", "score": 0.7, "resume": "x"},
    )
    assert reponse.json()["resultats"][0]["categorie"] == "Autre"


def test_mode_auto_cree_une_categorie(client, entetes_employe1, entetes_admin, monkeypatch):
    """EF-16b/16c : en mode auto, une catégorie inconnue est créée (origine AUTO) au lieu d'« Autre »."""
    monkeypatch.setattr(
        "app.main.classifier",
        lambda texte, categories, mode="supervise": {
            "categorie": "Note de frais", "score": 0.8, "resume": "r",
        },
    )
    reponse = client.post(
        "/documents",
        headers=entetes_employe1,
        data={"mode": "auto"},
        files=[("fichiers", ("nf.txt", b"Note de frais deplacement 42 EUR", "text/plain"))],
    )
    resultat = reponse.json()["resultats"][0]
    assert resultat["statut"] == "classe"
    assert resultat["categorie"] == "Note de frais"

    # La catégorie apparaît côté admin avec origine AUTO
    categories = client.get("/categories/toutes", headers=entetes_admin).json()
    creee = next((c for c in categories if c["nom"] == "Note de frais"), None)
    assert creee is not None
    assert creee["origine"] == "AUTO"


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


def test_cloisonnement_entre_entreprises(client, entetes_admin):
    """EF-16d / NFR Cloisonnement : deux entreprises ne partagent ni catégories ni comptes,
    et un admin ne peut pas agir sur les catégories d'une autre entreprise."""
    from app.auth import hash_password
    from app.database import SessionLocal
    from app.models import Categorie, Employe, Entreprise

    session = SessionLocal()
    try:
        entreprise_b = Entreprise(nom="Autre Entreprise SA")
        session.add(entreprise_b)
        session.commit()
        session.refresh(entreprise_b)
        eid_b = entreprise_b.id_entreprise
        session.add(Employe(
            nom="AdminB", prenom="Test", mail="adminb@autre.com",
            mot_de_passe=hash_password("motdepasse-b"), role="ADMINISTRATEUR", entreprise_id=eid_b,
        ))
        session.add(Categorie(nom="SecretB", description="cat B", entreprise_id=eid_b))
        session.commit()
    finally:
        session.close()

    jeton_b = _token_2fa(client, "adminb@autre.com", "motdepasse-b")
    entetes_b = {"Authorization": f"Bearer {jeton_b}"}

    # Admin B ne voit que ses catégories, pas celles de l'entreprise de test
    categories_b = client.get("/categories/toutes", headers=entetes_b).json()
    noms_b = {c["nom"] for c in categories_b}
    assert "SecretB" in noms_b
    assert "Facture" not in noms_b

    # Admin B ne voit pas les comptes de l'autre entreprise
    mails_b = {c["mail"] for c in client.get("/comptes", headers=entetes_b).json()}
    assert "adminb@autre.com" in mails_b
    assert "admin@test.com" not in mails_b

    # Admin A (entreprise de test) ne peut pas modifier une catégorie de l'entreprise B : 404
    id_cat_b = next(c["id_categorie"] for c in categories_b if c["nom"] == "SecretB")
    reponse = client.patch(
        f"/categories/{id_cat_b}/statut", headers=entetes_admin, json={"active": False}
    )
    assert reponse.status_code == 404


def test_superadmin_entreprises_et_suspension(client, entetes_admin):
    """EF-06b : le super-admin crée/suspend des entreprises ; un admin normal n'y a pas accès ;
    suspendre une entreprise bloque la connexion de ses employés."""
    import uuid

    from app.auth import hash_password
    from app.database import SessionLocal
    from app.models import Employe

    session = SessionLocal()
    try:
        if not session.query(Employe).filter(Employe.mail == "super@md.com").first():
            session.add(Employe(
                nom="Super", prenom="Admin", mail="super@md.com",
                mot_de_passe=hash_password("super-mdp"), role="SUPERADMIN", entreprise_id=None,
            ))
            session.commit()
    finally:
        session.close()

    jeton = _token_2fa(client, "super@md.com", "super-mdp")
    entetes_super = {"Authorization": f"Bearer {jeton}"}

    # Un admin d'entreprise n'accède pas à la gestion des entreprises
    assert client.get("/entreprises", headers=entetes_admin).status_code == 403

    # Le super-admin crée une entreprise cliente + son premier administrateur
    rep = client.post("/entreprises", headers=entetes_super, json={
        "nom": "Cliente Test SA",
        "admin_prenom": "Awa", "admin_nom": "Diallo", "admin_mail": "admin@cliente.com",
    })
    assert rep.status_code == 200
    id_ent = rep.json()["id_entreprise"]

    # L'entreprise apparaît avec son administrateur (1 employé)
    liste = {e["nom"]: e for e in client.get("/entreprises", headers=entetes_super).json()}
    assert "Cliente Test SA" in liste
    assert liste["Cliente Test SA"]["nb_employes"] == 1

    # L'administrateur créé est en attente d'activation (aucun mot de passe défini)
    assert client.post(
        "/auth/login", data={"username": "admin@cliente.com", "password": "peu importe"}
    ).status_code == 401

    # Créer une entreprise avec un e-mail d'admin déjà pris échoue
    doublon = client.post("/entreprises", headers=entetes_super, json={
        "nom": "Autre Cliente", "admin_prenom": "X", "admin_nom": "Y", "admin_mail": "admin@cliente.com",
    })
    assert doublon.status_code == 400

    # Un employé de cette entreprise peut se connecter...
    session = SessionLocal()
    try:
        session.add(Employe(
            nom="Emp", prenom="C", mail="emp@cliente.com",
            mot_de_passe=hash_password("emp-mdp"), role="EMPLOYE", entreprise_id=uuid.UUID(id_ent),
        ))
        session.commit()
    finally:
        session.close()
    assert client.post(
        "/auth/login", data={"username": "emp@cliente.com", "password": "emp-mdp"}
    ).status_code == 200

    # ...jusqu'à ce que le super-admin suspende l'entreprise
    assert client.patch(
        f"/entreprises/{id_ent}/statut", headers=entetes_super, json={"statut": False}
    ).status_code == 200
    assert client.post(
        "/auth/login", data={"username": "emp@cliente.com", "password": "emp-mdp"}
    ).status_code == 403


def test_admin_modifie_compte(client, entetes_admin):
    """EF-02 : l'admin modifie un compte de son entreprise ; un e-mail déjà pris est refusé."""
    comptes = client.get("/comptes", headers=entetes_admin).json()
    cible = next(c for c in comptes if c["mail"] == "employe1@test.com")

    ok = client.patch(f"/comptes/{cible['id_compte']}", headers=entetes_admin,
                      json={"prenom": "Prenom-Modifie"})
    assert ok.status_code == 200
    assert ok.json()["prenom"] == "Prenom-Modifie"

    conflit = client.patch(f"/comptes/{cible['id_compte']}", headers=entetes_admin,
                           json={"mail": "employe2@test.com"})
    assert conflit.status_code == 400


def test_demande_acces(client):
    """Formulaire public : une demande complète est acceptée, une demande incomplète refusée."""
    ok = client.post("/demandes", json={
        "entreprise": "ACME", "prenom": "Awa", "nom": "Diallo", "mail": "awa@acme.com",
        "telephone": "0102030405", "message": "Nous traitons 500 factures par mois.",
    })
    assert ok.status_code == 200
    incomplet = client.post("/demandes", json={
        "entreprise": "", "prenom": "Awa", "nom": "Diallo", "mail": "awa@acme.com",
    })
    assert incomplet.status_code == 400


def test_2fa_exige_un_code(client):
    """EF-01b : le login n'ouvre pas de session, il exige un second facteur (OTP)."""
    r = client.post("/auth/login", data={"username": "admin@test.com", "password": "motdepasse-test"})
    assert r.status_code == 200
    assert r.json().get("otp_requis") is True
    assert "access_token" not in r.json()

    # code erroné refusé
    mauvais = client.post("/auth/verifier-otp", json={"mail": "admin@test.com", "code": "999999"})
    assert mauvais.status_code == 401
    # bon code (fixé à 000000 en test) : session ouverte
    bon = client.post("/auth/verifier-otp", json={"mail": "admin@test.com", "code": "000000"})
    assert bon.status_code == 200 and bon.json()["access_token"]


def test_activation_compte(client, entetes_admin):
    """EF-02b : compte créé sans mot de passe (en attente d'activation), activé via le lien."""
    import re

    import app.main

    captures = {}

    def faux_email(dest, sujet, corps):
        captures["corps"] = corps

    original = app.main.envoyer_email
    app.main.envoyer_email = faux_email
    try:
        rep = client.post("/comptes", headers=entetes_admin, json={
            "nom": "Nouveau", "prenom": "Venu", "mail": "nouveau@test.com", "role": "EMPLOYE",
        })
        assert rep.status_code == 200
        assert rep.json()["en_attente_activation"] is True
    finally:
        app.main.envoyer_email = original

    # Le token d'activation est dans le lien envoyé par e-mail
    token = re.search(r"[?&]token=([^&\s]+)", captures["corps"]).group(1)

    # Activation : l'utilisateur définit son mot de passe
    act = client.post("/auth/activer", json={
        "mail": "nouveau@test.com", "token": token, "mot_de_passe": "monNouveauMdp1",
    })
    assert act.status_code == 200

    # Le compte peut désormais se connecter (via 2FA)
    assert _token_2fa(client, "nouveau@test.com", "monNouveauMdp1")

    # Un token d'activation déjà consommé est refusé
    rejet = client.post("/auth/activer", json={
        "mail": "nouveau@test.com", "token": token, "mot_de_passe": "autreMdp123",
    })
    assert rejet.status_code == 400
