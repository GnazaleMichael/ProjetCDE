import json
import time

import requests

from app.config import OLLAMA_URL, OLLAMA_MODEL
from app.database import SessionLocal
from app.models import Categorie

MODEL = OLLAMA_MODEL
# 4000 caractères suffisent à identifier la nature d'un document ; chaque caractère
# supplémentaire allonge le temps de traitement du prompt (NFR Performance ≤ 10 s)
MAX_CARACTERES_TEXTE = 4000
CHAMPS_REPONSE_ATTENDUS = {"categorie", "score", "resume"}


def charger_categories_actives(entreprise_id) -> list[str]:
    """Catégories actives de l'entreprise donnée (cloisonnement EF-16d)."""
    session = SessionLocal()
    try:
        resultats = session.query(Categorie.nom).filter(
            Categorie.active == True,
            Categorie.entreprise_id == entreprise_id,
        ).all()
        return [nom for (nom,) in resultats]
    finally:
        session.close()


def construire_prompt_systeme(categories: list[str], mode: str = "supervise") -> str:
    categories_str = ", ".join(categories)
    if mode == "auto":
        # EF-16b : en mode automatique, l'IA peut proposer une nouvelle catégorie
        regle_repli = (
            'Si le contenu ne correspond clairement à aucune de ces catégories, propose le nom '
            'd\'une NOUVELLE catégorie, courte et générique (1 à 3 mots, ex. "Bon de commande", '
            '"Bulletin de paie"). N\'utilise "Autre" qu\'en dernier recours, si le document est '
            'vraiment inclassable.'
        )
    else:
        regle_repli = 'Si le contenu ne correspond clairement à aucune catégorie, utilise "Autre".'
    return f"""Tu es un assistant spécialisé dans la classification de documents d'entreprise.

Classe le document suivant dans l'une de ces catégories : {categories_str}.

{regle_repli}

Réponds uniquement en JSON, sans texte avant ni après, avec exactement ces trois champs :
- "categorie" : le nom exact de la catégorie (string)
- "score" : niveau de confiance entre 0.0 et 1.0 (float)
- "resume" : résumé du document en 2 à 3 phrases (string)"""


def classifier(texte: str, categories: list[str], mode: str = "supervise") -> dict:
    texte_tronque = texte[:MAX_CARACTERES_TEXTE]
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": construire_prompt_systeme(categories, mode)},
            {"role": "user", "content": f"Document à classer :\n{texte_tronque}"},
        ],
        "format": "json",
        "stream": False,
        "keep_alive": "30m",  # garde le modèle en mémoire : évite ~10 s de rechargement après une pause
    }
    debut = time.perf_counter()
    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    duree = time.perf_counter() - debut
    # NFR Performance : la classification ne doit pas dépasser 10 s — log de chaque mesure
    print(f"Classification IA : {duree:.1f}s ({len(texte_tronque)} caractères)")

    response.raise_for_status()
    contenu = response.json()["message"]["content"]
    resultat = json.loads(contenu)

    champs_manquants = CHAMPS_REPONSE_ATTENDUS - resultat.keys()
    if champs_manquants:
        raise ValueError(f"champs manquants {champs_manquants} — réponse brute : {contenu[:300]}")

    # Durée d'inférence (ms), persistée par l'appelant pour le suivi des performances
    resultat["duree_ms"] = round(duree * 1000)
    return resultat
