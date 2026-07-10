# Metrics & Decisions — Classification de documents par IA

Application SaaS de classification automatique de documents d'entreprise (factures,
contrats, rapports, courriers…) par un modèle d'IA **local** (confidentialité totale :
aucune donnée n'est envoyée à un service tiers).

| Couche | Technologie |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy |
| Frontend | Vite · React |
| Base de données | PostgreSQL 16 (Docker) |
| Moteur IA | Ollama + modèle `gemma3` (local) |
| OCR | Tesseract (images scannées) |
| Déploiement | Docker Compose |

---

## 1. Prérequis à installer

| Outil | Vérification | Installation (Windows) |
|---|---|---|
| Git | `git --version` | https://git-scm.com |
| Python 3.12+ | `python --version` | https://python.org (cocher « Add to PATH ») |
| Node.js 20+ | `node --version` | https://nodejs.org |
| Docker Desktop | `docker --version` | https://docker.com (nécessite WSL2 + virtualisation activée dans le BIOS) |
| Ollama | `ollama --version` | https://ollama.com |
| Tesseract OCR | `tesseract --list-langs` | `winget install --id UB-Mannheim.TesseractOCR` |

Après installation de Tesseract, vérifier que la langue `fra` est disponible :

```powershell
& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
```

Si `fra` manque, télécharger le modèle de langue (PowerShell **administrateur**) :

```powershell
Invoke-WebRequest -Uri "https://github.com/tesseract-ocr/tessdata/raw/main/fra.traineddata" -OutFile "C:\Program Files\Tesseract-OCR\tessdata\fra.traineddata"
```

> Sur Linux/macOS : `apt install tesseract-ocr tesseract-ocr-fra` (ou équivalent), puis
> définir la variable d'environnement `TESSERACT_CMD=/usr/bin/tesseract`.

## 2. Récupérer le projet

```powershell
git clone <url-du-depot> ProjetCDE
cd ProjetCDE
```

## 3. Télécharger le modèle IA

Ollama doit tourner (il se lance automatiquement après installation) :

```powershell
ollama pull gemma3
ollama run gemma3 "Réponds uniquement OK"   # doit répondre : OK
```

## 4. Lancer la base de données

```powershell
docker compose up -d db
docker ps    # projetcde-db-1 doit être « Up »
```

## 5. Configurer le backend

```powershell
cd backend
python -m venv env
.\env\Scripts\Activate.ps1
pip install -r requirements.txt
```

Créer le fichier `backend\.env` à partir du gabarit :

```powershell
Copy-Item .env.example .env
```

Puis éditer `backend\.env` avec les valeurs du docker-compose (par défaut) :

```
DATABASE_URL=postgresql+psycopg2://postgres:2006@localhost:5432/ProjetCDE?client_encoding=utf8
SECRET_KEY=<une-chaine-aleatoire-longue>
```

Créer le schéma et les données de démarrage (toujours depuis `backend\`, venv activé) :

```powershell
python -m app.create_tables       # crée les 4 tables
python -m app.seed_categories     # 5 catégories : Facture, Contrat, Rapport, Courrier, Autre
python -m app.seed_employee       # compte employé de test
python -m app.seed_admin          # compte administrateur de test
```

## 6. Lancer l'application (mode développement)

**Terminal 1 — backend** (depuis `backend\`, venv activé) :

```powershell
uvicorn app.main:app --reload
```

**Terminal 2 — frontend** :

```powershell
cd frontend
npm install
npm run dev
```

Application : **http://localhost:5173** · API + doc Swagger : http://127.0.0.1:8000/docs

### Comptes de test

| Rôle | Email | Mot de passe |
|---|---|---|
| Employé | `test@metrics-decisions.com` | `motdepasse123` |
| Administrateur | `admin@metrics-decisions.com` | `adminpass123` |

> ⚠️ À supprimer ou modifier avant toute mise en service réelle.

## 7. Lancer les tests

Docker (Postgres) doit tourner. Depuis `backend\`, venv activé :

```powershell
pip install pytest httpx
pytest -v
```

Les tests utilisent une base dédiée (`projetcde_test`) : les données de dev ne sont
jamais touchées, et le moteur IA est simulé (aucun besoin d'Ollama).

## 8. Alternative : pile complète sous Docker

Pour lancer l'ensemble (base + backend + frontend) en conteneurs, comme en production :

```powershell
docker compose up -d --build
```

Application : **http://localhost:8080** — Ollama reste natif sur la machine hôte
(joint via `host.docker.internal`).

> En développement actif, préférer le mode du §6 (rechargement à chaud) et arrêter
> les conteneurs applicatifs : `docker compose stop backend frontend` — sinon le
> conteneur backend occupe le port 8000 et masque le serveur de développement.

## 9. Structure du projet

```
ProjetCDE/
├── docker-compose.yml        # base + backend + frontend
├── jeu_de_test/              # 15 documents fictifs pour l'évaluation (F1)
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env                  # secrets locaux (jamais commité) — voir .env.example
│   ├── app/
│   │   ├── main.py           # endpoints FastAPI
│   │   ├── auth.py           # JWT, hachage, rôles
│   │   ├── models.py         # tables SQLAlchemy (Employé, Document, Classification, Catégorie)
│   │   ├── database.py       # connexion PostgreSQL
│   │   ├── services.py       # appel au moteur IA (prompt, catégories dynamiques)
│   │   ├── extraction.py     # extraction de texte (PDF, DOCX, XLSX, CSV, images/OCR)
│   │   ├── config.py         # lecture des variables d'environnement
│   │   └── create_tables.py / seed_*.py
│   └── tests/                # pytest (API + unitaires)
└── frontend/
    ├── Dockerfile
    └── src/
        ├── App.jsx           # coquille : navigation, thème, session
        ├── api.js            # fetch + gestion d'expiration de session
        ├── couleurs.js       # attribution des couleurs de catégories
        └── components/       # Depot, Historique, Comptes, CategoriesAdmin, Supervision…
```

## 10. Variables d'environnement (backend)

| Variable | Rôle | Défaut |
|---|---|---|
| `DATABASE_URL` | Connexion PostgreSQL | *(obligatoire)* |
| `SECRET_KEY` | Signature des jetons JWT | *(obligatoire)* |
| `OLLAMA_URL` | API du moteur IA | `http://localhost:11434/api/chat` |
| `OLLAMA_MODEL` | Modèle utilisé | `gemma3` |
| `TESSERACT_CMD` | Binaire Tesseract | `C:\Program Files\Tesseract-OCR\tesseract.exe` |

## Dépannage rapide

- **`Connection refused` au démarrage** → Docker Desktop n'est pas lancé, ou le
  conteneur `db` est arrêté (`docker compose up -d db`).
- **`ModuleNotFoundError`** → le venv n'est pas activé dans ce terminal
  (`.\env\Scripts\Activate.ps1` — le préfixe `(env)` doit apparaître).
- **Erreur 404 d'Ollama** → le modèle n'est pas téléchargé (`ollama pull gemma3`).
- **Le port 8000 est occupé** → la pile Docker tourne encore
  (`docker compose stop backend frontend`).
- **Documents « en attente de classification »** → Ollama est indisponible ; la file
  d'attente les classera automatiquement à son retour (cycle de 60 s).
