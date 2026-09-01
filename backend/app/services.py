import json
import time

import requests

from app.config import OLLAMA_URL, OLLAMA_MODEL, MOTEUR_IA, CLAUDE_MODEL
from app.database import SessionLocal
from app.models import Categorie

MODEL = OLLAMA_MODEL
# 4000 caractères suffisent à identifier la nature d'un document ; chaque caractère
# supplémentaire allonge le temps de traitement du prompt (NFR Performance ≤ 10 s)
MAX_CARACTERES_TEXTE = 1500
# L'API Claude accepte un contexte bien plus large que le moteur local : on lui envoie
# davantage de texte, ce qui fiabilise nettement le classement des documents longs.
MAX_CARACTERES_CLAUDE = 20000
CHAMPS_REPONSE_ATTENDUS = {"categorie", "score", "resume"}

# Schéma imposé à la réponse de Claude : garantit les trois champs, sans post-traitement
SCHEMA_REPONSE = {
    "type": "object",
    "properties": {
        "categorie": {"type": "string"},
        "score": {"type": "number"},
        "resume": {"type": "string"},
    },
    "required": ["categorie", "score", "resume"],
    "additionalProperties": False,
}

_client_claude = None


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


def _client():
    """Client Anthropic construit une seule fois (lit ANTHROPIC_API_KEY dans l'environnement)."""
    global _client_claude
    if _client_claude is None:
        import os

        import anthropic
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise RuntimeError(
                "MOTEUR_IA=claude mais ANTHROPIC_API_KEY est vide : renseignez la clé "
                "dans backend/.env, ou repassez MOTEUR_IA=ollama pour le moteur local."
            )
        _client_claude = anthropic.Anthropic()
    return _client_claude


def _appel_ollama(texte_tronque: str, categories: list[str], mode: str) -> tuple[str, float]:
    """Moteur local. Renvoie le JSON brut produit par le modèle et la durée en secondes."""
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": construire_prompt_systeme(categories, mode)},
            {"role": "user", "content": f"Document à classer :\n{texte_tronque}"},
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0,
            # temperature 0 ne suffit pas : sans graine fixe, Ollama rend des réponses
            # différentes d'un appel à l'autre sur un même document. La graine rend la
            # classification reproductible — indispensable pour diagnostiquer un écart.
            "seed": 1,
            # Plafonne la génération du résumé, poste de loin le plus coûteux en CPU.
            # En dessous de ~120, le JSON se retrouve tronqué et devient illisible.
            "num_predict": 150,
        },
        "keep_alive": "30m",  # garde le modèle en mémoire : évite ~10 s de rechargement après une pause
    }
    debut = time.perf_counter()
    response = requests.post(OLLAMA_URL, json=payload, timeout=120)
    duree = time.perf_counter() - debut
    response.raise_for_status()
    return response.json()["message"]["content"], duree


def _appel_claude(texte_tronque: str, categories: list[str], mode: str) -> tuple[str, float]:
    """Moteur en ligne. Le schéma JSON garantit la forme de la réponse, sans parsing hasardeux."""
    debut = time.perf_counter()
    reponse = _client().messages.create(
        model=CLAUDE_MODEL,
        max_tokens=1024,
        system=construire_prompt_systeme(categories, mode),
        messages=[{"role": "user", "content": f"Document à classer :\n{texte_tronque}"}],
        output_config={
            # Classer un document ne demande pas de réflexion profonde : effort minimal,
            # c'est ce qui garde la réponse sous la seconde.
            "effort": "low",
            "format": {"type": "json_schema", "schema": SCHEMA_REPONSE},
        },
    )
    duree = time.perf_counter() - debut
    if reponse.stop_reason == "refusal":
        raise ValueError("Claude a refusé de traiter ce document")
    contenu = next(bloc.text for bloc in reponse.content if bloc.type == "text")
    return contenu, duree


def classifier(texte: str, categories: list[str], mode: str = "supervise") -> dict:
    if MOTEUR_IA == "claude":
        texte_tronque = texte[:MAX_CARACTERES_CLAUDE]
        contenu, duree = _appel_claude(texte_tronque, categories, mode)
    else:
        texte_tronque = texte[:MAX_CARACTERES_TEXTE]
        contenu, duree = _appel_ollama(texte_tronque, categories, mode)

    # NFR Performance : la classification ne doit pas dépasser 10 s — log de chaque mesure
    print(f"Classification IA [{MOTEUR_IA}] : {duree:.1f}s ({len(texte_tronque)} caractères)")

    resultat = json.loads(contenu)
    champs_manquants = CHAMPS_REPONSE_ATTENDUS - resultat.keys()
    if champs_manquants:
        raise ValueError(f"champs manquants {champs_manquants} — réponse brute : {contenu[:300]}")

    # Durée d'inférence (ms), persistée par l'appelant pour le suivi des performances
    resultat["duree_ms"] = round(duree * 1000)
    return resultat
