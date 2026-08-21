"""Tests unitaires des briques du pipeline (sans base de données ni IA réelle)."""

import json

import pytest

from app.extraction import extraire_texte, nettoyer_texte
from app.services import classifier, construire_prompt_systeme


def test_nettoyer_texte_supprime_lignes_vides_et_espaces():
    brut = "  Ligne 1  \n\n\n   \nLigne 2\t\n"
    assert nettoyer_texte(brut) == "Ligne 1\nLigne 2"


def test_extraire_texte_txt():
    assert extraire_texte("Bonjour".encode("utf-8"), "note.txt") == "Bonjour"


def test_extraire_texte_format_inconnu():
    with pytest.raises(ValueError):
        extraire_texte(b"data", "archive.zip")


def test_prompt_contient_les_categories_dynamiques():
    """EF-15 : les catégories injectées dans le prompt sont celles passées en argument."""
    prompt = construire_prompt_systeme(["Facture", "Devis"])
    assert "Facture, Devis" in prompt
    assert "Autre" in prompt  # consigne de repli (EF-16)


class _FausseReponseHTTP:
    def __init__(self, contenu: dict):
        self._contenu = contenu

    def raise_for_status(self):
        pass

    def json(self):
        return {"message": {"content": json.dumps(self._contenu)}}


def test_classifier_rejette_reponse_incomplete(monkeypatch):
    """Une réponse IA sans les 3 champs attendus doit lever ValueError (pas de KeyError plus loin)."""
    monkeypatch.setattr(
        "app.services.requests.post",
        lambda *args, **kwargs: _FausseReponseHTTP({"categorie": "Facture"}),
    )
    with pytest.raises(ValueError):
        classifier("texte de test", ["Facture", "Autre"])


def test_classifier_accepte_reponse_complete(monkeypatch):
    attendu = {"categorie": "Facture", "score": 0.9, "resume": "ok"}
    monkeypatch.setattr(
        "app.services.requests.post",
        lambda *args, **kwargs: _FausseReponseHTTP(attendu),
    )
    resultat = classifier("texte de test", ["Facture", "Autre"])
    assert {champ: resultat[champ] for champ in attendu} == attendu
    # La durée d'inférence est ajoutée (en ms) pour l'instrumentation
    assert isinstance(resultat["duree_ms"], int) and resultat["duree_ms"] >= 0
