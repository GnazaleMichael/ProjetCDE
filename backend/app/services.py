import json
import requests

from app.config import OLLAMA_URL
from app.database import SessionLocal
from app.models import Categorie

MODEL = "gemma3"
MAX_CARACTERES_TEXTE = 8000  # au-delà, on approche la fenêtre de contexte du modèle
CHAMPS_REPONSE_ATTENDUS = {"categorie", "score", "resume"}


def charger_categories_actives() -> list[str]:
    session = SessionLocal()
    try:
        resultats = session.query(Categorie.nom).filter(Categorie.active == True).all()
        return [nom for (nom,) in resultats]
    finally:
        session.close()


def construire_prompt_systeme(categories: list[str]) -> str:
    categories_str = ", ".join(categories)
    return f"""Tu es un assistant spécialisé dans la classification de documents d'entreprise.

Classe le document suivant dans l'une de ces catégories : {categories_str}.

Si le contenu ne correspond clairement à aucune catégorie, utilise "Autre".

Réponds uniquement en JSON, sans texte avant ni après, avec exactement ces trois champs :
- "categorie" : le nom exact de la catégorie (string)
- "score" : niveau de confiance entre 0.0 et 1.0 (float)
- "resume" : résumé du document en 2 à 3 phrases (string)"""


def classifier(texte: str, categories: list[str]) -> dict:
    texte_tronque = texte[:MAX_CARACTERES_TEXTE]
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": construire_prompt_systeme(categories)},
            {"role": "user", "content": f"Document à classer :\n{texte_tronque}"},
        ],
        "format": "json",
        "stream": False,
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    response.raise_for_status()
    contenu = response.json()["message"]["content"]
    resultat = json.loads(contenu)

    champs_manquants = CHAMPS_REPONSE_ATTENDUS - resultat.keys()
    if champs_manquants:
        raise ValueError(f"champs manquants {champs_manquants} — réponse brute : {contenu[:300]}")

    return resultat
