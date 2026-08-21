# -*- coding: utf-8 -*-
"""Banc de mesure des performances de classification (Ollama).

Mesure, par modèle et sur des documents de tailles variées :
- temps de bout en bout (mur), moyenne / médiane / min / max ;
- jetons générés par seconde (eval_count / eval_duration renvoyés par Ollama) —
  la mesure la plus comparable d'une machine à l'autre ;
- nombre de cœurs effectivement utilisés pendant l'inférence (échantillonnage psutil).

Prérequis : Ollama démarré (http://localhost:11434) et modèles présents
(`ollama pull gemma3:1b`, `ollama pull gemma3`).

Usage :
    python bench_classification.py                 # gemma3:1b puis gemma3, 10 docs
    python bench_classification.py --modeles gemma3:1b
    python bench_classification.py --longueurs     # sweep 4000/2000/1500 sur gemma3:1b
"""
import argparse
import json
import statistics
import threading
import time

import psutil
import requests

from app.config import OLLAMA_URL
from app.services import construire_prompt_systeme

CATEGORIES = ["Facture", "Contrat", "Rapport", "Courrier", "Autre"]

# Fragment de texte réaliste répété pour atteindre une longueur cible
_FRAG = (
    "La présente facture concerne la prestation de conseil réalisée au cours du mois précédent. "
    "Le montant total hors taxes s'élève à quatre mille deux cents euros, payable à trente jours. "
    "Les modalités de règlement et les pénalités de retard sont précisées dans les conditions générales. "
)


def doc_de_taille(n: int) -> str:
    t = (_FRAG * ((n // len(_FRAG)) + 1))[:n]
    return t


def tailles(n=10, mini=500, maxi=4000):
    pas = (maxi - mini) / (n - 1)
    return [int(mini + i * pas) for i in range(n)]


def un_appel(modele: str, texte: str, timeout=300):
    payload = {
        "model": modele,
        "messages": [
            {"role": "system", "content": construire_prompt_systeme(CATEGORIES)},
            {"role": "user", "content": f"Document à classer :\n{texte[:4000]}"},
        ],
        "format": "json",
        "stream": False,
        "keep_alive": "30m",
    }
    t0 = time.perf_counter()
    r = requests.post(OLLAMA_URL, json=payload, timeout=timeout)
    mur = time.perf_counter() - t0
    r.raise_for_status()
    d = r.json()
    eval_count = d.get("eval_count") or 0
    eval_dur = d.get("eval_duration") or 0  # ns
    tps = eval_count / (eval_dur / 1e9) if eval_dur else None
    return {
        "mur_s": mur,
        "eval_count": eval_count,
        "prompt_eval_count": d.get("prompt_eval_count"),
        "load_ms": round((d.get("load_duration") or 0) / 1e6),
        "tps": tps,
    }


def mesurer_coeurs(modele: str, texte: str):
    """Échantillonne l'usage par cœur pendant une inférence (thread séparé)."""
    resultat = {}
    def tache():
        resultat["appel"] = un_appel(modele, texte)
    th = threading.Thread(target=tache)
    psutil.cpu_percent(percpu=True)  # amorce
    th.start()
    echantillons = []
    while th.is_alive():
        time.sleep(0.25)
        echantillons.append(psutil.cpu_percent(percpu=True))
    th.join()
    if echantillons:
        # cœurs "occupés" moyens = somme des % / 100, moyennée sur les échantillons
        coeurs = statistics.mean(sum(e) / 100.0 for e in echantillons)
    else:
        coeurs = None
    return coeurs, resultat.get("appel")


def resume(vals):
    return {
        "n": len(vals),
        "moyenne": round(statistics.mean(vals), 2),
        "mediane": round(statistics.median(vals), 2),
        "min": round(min(vals), 2),
        "max": round(max(vals), 2),
    }


def bench_modele(modele: str, docs):
    print(f"\n### Modèle {modele} — préchauffage…", flush=True)
    try:
        un_appel(modele, docs[0])  # charge le modèle en mémoire
    except Exception as e:
        print(f"  ÉCHEC (modèle absent ou Ollama arrêté ?) : {type(e).__name__}: {e}")
        return None
    coeurs, _ = mesurer_coeurs(modele, docs[len(docs) // 2])
    murs, tpss = [], []
    for i, doc in enumerate(docs):
        try:
            m = un_appel(modele, doc)
            murs.append(m["mur_s"])
            if m["tps"]:
                tpss.append(m["tps"])
            print(f"  doc {i+1:>2} ({len(doc):>4} car.) : {m['mur_s']:>6.1f}s  "
                  f"{m['tps']:.1f} j/s  ({m['eval_count']} jetons)", flush=True)
        except Exception as e:
            print(f"  doc {i+1:>2} ({len(doc):>4} car.) : ÉCHEC {type(e).__name__}: {e}", flush=True)
    return {
        "modele": modele,
        "temps_s": resume(murs) if murs else None,
        "jetons_par_s": resume(tpss) if tpss else None,
        "coeurs_utilises": round(coeurs, 2) if coeurs else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modeles", nargs="+", default=["gemma3:1b", "gemma3"])
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--longueurs", action="store_true",
                    help="Sweep 4000/2000/1500 caractères sur le premier modèle")
    args = ap.parse_args()

    print(f"CPU logiques : {psutil.cpu_count()} | physiques : {psutil.cpu_count(logical=False)} | "
          f"RAM : {psutil.virtual_memory().total/1e9:.1f} Go")
    print(f"Ollama : {OLLAMA_URL}")

    docs = [doc_de_taille(t) for t in tailles(args.n)]
    resultats = []
    for modele in args.modeles:
        r = bench_modele(modele, docs)
        if r:
            resultats.append(r)

    if args.longueurs and args.modeles:
        m = args.modeles[0]
        print(f"\n### Effet de la longueur de texte sur {m}")
        for L in (4000, 2000, 1500):
            try:
                a = un_appel(m, doc_de_taille(L))
                print(f"  {L} car. : {a['mur_s']:.1f}s  {a['tps']:.1f} j/s")
            except Exception as e:
                print(f"  {L} car. : ÉCHEC {e}")

    print("\n=== SYNTHÈSE ===")
    print(json.dumps(resultats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
