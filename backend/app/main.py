import asyncio
import csv
import io
import mimetypes
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import requests
from fastapi import FastAPI, UploadFile, File, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.auth import creer_token_acces, verifier_mot_de_passe, hash_password, get_current_employe, get_current_admin
from app.database import get_db, SessionLocal
from app.models import Document, Classification, Categorie, Employe
from app.extraction import extraire_texte, nettoyer_texte
from app.services import charger_categories_actives, classifier

INTERVALLE_REPRISE_SECONDES = 60

# Un seul « travailleur » de classification à la fois : sans ce verrou, la tâche
# de lot et la boucle de reprise peuvent classer le même document en double
verrou_classification = asyncio.Lock()


MIN_CARACTERES_POUR_CLASSIFIER = 20


def _classifier_et_enregistrer(document: Document, db: Session) -> Classification:
    """Classe un document via l'IA et enregistre le résultat. Lève une exception si l'IA échoue."""
    texte = (document.texte_extrait or "").strip()

    # Trop peu de texte (image sans texte, fichier vide, OCR raté) : on ne demande
    # pas à l'IA de classer du vide — elle inventerait une réponse avec aplomb.
    # Repli explicite sur « Autre » avec un score nul, corrigeable manuellement.
    if len(texte) < MIN_CARACTERES_POUR_CLASSIFIER:
        resultat_ia = {
            "categorie": "Autre",
            "score": 0.0,
            "resume": "Aucun texte exploitable n'a pu être extrait de ce document "
                      "(fichier vide ou image sans texte lisible) : classement par défaut.",
        }
        print(f"Classification : texte insuffisant pour {document.nom_fichier}, repli sur Autre.")
    else:
        categories = charger_categories_actives()
        resultat_ia = classifier(texte, categories)

    categorie = db.query(Categorie).filter(Categorie.nom == resultat_ia["categorie"]).first()
    if categorie is None:
        categorie = db.query(Categorie).filter(Categorie.nom == "Autre").first()
    if categorie is None:  # « Autre » supprimée ou renommée : dernier filet de sécurité
        categorie = db.query(Categorie).filter(Categorie.active == True).first()

    document.resume = resultat_ia["resume"]
    classification = Classification(
        document_id=document.id_doc,
        categorie_id=categorie.id_categorie,
        score_confiance=resultat_ia["score"],
        resume=resultat_ia["resume"],
        est_actuelle=True,
    )
    db.add(classification)
    db.commit()
    return classification


async def reclassifier_documents_en_attente():
    """Tâche de fond : réessaie régulièrement de classer les documents en attente (NFR Fiabilité)."""
    while True:
        await asyncio.sleep(INTERVALLE_REPRISE_SECONDES)
        db = SessionLocal()
        try:
            en_attente = db.query(Document).filter(~Document.classifications.any()).all()
            for document in en_attente:
                async with verrou_classification:
                    db.refresh(document)
                    if document.classifications:
                        continue  # déjà classé par une autre tâche pendant l'attente du verrou
                    try:
                        # to_thread : l'appel IA (bloquant, jusqu'à 120s) part dans un thread
                        # séparé pour ne pas geler les requêtes HTTP pendant ce temps
                        await asyncio.to_thread(_classifier_et_enregistrer, document, db)
                        print(f"File d'attente : document {document.nom_fichier} classé.")
                    except Exception as exc:
                        db.rollback()
                        print(f"File d'attente : échec pour {document.nom_fichier} ({exc!r}), nouvel essai au prochain cycle.")
                        break  # IA toujours indisponible : on réessaiera au prochain cycle
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    tache_reprise = asyncio.create_task(reclassifier_documents_en_attente())
    yield
    tache_reprise.cancel()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8080"],
    allow_methods=["*"],
    allow_headers=["*"],
)

EXTENSIONS_AUTORISEES = {".txt", ".pdf", ".docx", ".csv", ".xlsx", ".png", ".jpg", ".jpeg"}
TAILLE_MAX_OCTETS = 10 * 1024 * 1024  # 10 Mo
MAX_FICHIERS_PAR_DEPOT = 20

STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage"
STORAGE_DIR.mkdir(exist_ok=True)


@app.get("/health")
def health():
    return {"status": "C'est michael qui a developpé"}


@app.get("/categories")
def lister_categories(employe: Employe = Depends(get_current_employe)):
    return charger_categories_actives()


def _serialiser_categorie(categorie: Categorie) -> dict:
    return {
        "id_categorie": str(categorie.id_categorie),
        "nom": categorie.nom,
        "description": categorie.description,
        "active": categorie.active,
    }


@app.get("/categories/toutes")
def lister_toutes_categories(admin: Employe = Depends(get_current_admin), db: Session = Depends(get_db)):
    categories = db.query(Categorie).order_by(Categorie.nom).all()
    # Nombre de documents actuellement rattachés à chaque catégorie (classification courante)
    volumes = dict(
        db.query(Classification.categorie_id, func.count())
        .filter(Classification.est_actuelle == True)
        .group_by(Classification.categorie_id)
        .all()
    )
    return [
        {**_serialiser_categorie(c), "nb_documents": volumes.get(c.id_categorie, 0)}
        for c in categories
    ]


class CreationCategorie(BaseModel):
    nom: str
    description: str | None = None


@app.post("/categories")
def creer_categorie(
    donnees: CreationCategorie,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if db.query(Categorie).filter(Categorie.nom == donnees.nom).first():
        raise HTTPException(status_code=400, detail="Cette catégorie existe déjà")

    categorie = Categorie(nom=donnees.nom, description=donnees.description)
    db.add(categorie)
    db.commit()
    db.refresh(categorie)
    return _serialiser_categorie(categorie)


class ModificationCategorie(BaseModel):
    nom: str | None = None
    description: str | None = None


@app.patch("/categories/{id_categorie}")
def modifier_categorie(
    id_categorie: uuid.UUID,
    modification: ModificationCategorie,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    categorie = db.get(Categorie, id_categorie)
    if categorie is None:
        raise HTTPException(status_code=404, detail="Catégorie introuvable")

    donnees = modification.model_dump(exclude_unset=True)
    for champ, valeur in donnees.items():
        setattr(categorie, champ, valeur)

    db.commit()
    return _serialiser_categorie(categorie)


class ChangementStatutCategorie(BaseModel):
    active: bool


@app.patch("/categories/{id_categorie}/statut")
def changer_statut_categorie(
    id_categorie: uuid.UUID,
    changement: ChangementStatutCategorie,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    categorie = db.get(Categorie, id_categorie)
    if categorie is None:
        raise HTTPException(status_code=404, detail="Catégorie introuvable")

    categorie.active = changement.active
    db.commit()
    return _serialiser_categorie(categorie)


@app.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    employe = db.query(Employe).filter(Employe.mail == form.username).first()
    if employe is None or not verifier_mot_de_passe(form.password, employe.mot_de_passe):
        raise HTTPException(status_code=401, detail="Email ou mot de passe incorrect")
    if not employe.statut:
        raise HTTPException(status_code=403, detail="Compte désactivé")

    employe.derniere_connexion = datetime.now(timezone.utc)
    db.commit()

    token = creer_token_acces(employe)
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": employe.role,
        "prenom": employe.prenom,
        "nom": employe.nom,
    }


async def _classer_lot_en_arriere_plan(ids_documents: list[uuid.UUID]):
    """Classe une liste de documents juste après un dépôt multiple, sans bloquer la réponse."""
    db = SessionLocal()
    try:
        for id_doc in ids_documents:
            async with verrou_classification:
                document = db.get(Document, id_doc)
                if document is not None:
                    db.refresh(document)
                if document is None or document.classifications:
                    continue  # supprimé ou déjà classé entre-temps
                try:
                    await asyncio.to_thread(_classifier_et_enregistrer, document, db)
                    print(f"Lot : document {document.nom_fichier} classé.")
                except Exception as exc:
                    db.rollback()
                    print(f"Lot : échec pour {document.nom_fichier} ({exc!r}), la file d'attente reprendra.")
                    break  # la boucle périodique de reprise s'en chargera
    finally:
        db.close()


@app.post("/documents")
async def deposer_documents(
    fichiers: list[UploadFile] = File(...),
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    if len(fichiers) > MAX_FICHIERS_PAR_DEPOT:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {MAX_FICHIERS_PAR_DEPOT} fichiers par dépôt ({len(fichiers)} reçus)",
        )

    resultats = []
    ids_a_classer: list[uuid.UUID] = []

    for fichier in fichiers:
        extension = Path(fichier.filename).suffix.lower()
        if extension not in EXTENSIONS_AUTORISEES:
            resultats.append({
                "nom_fichier": fichier.filename,
                "statut": "refuse",
                "detail": f"Format non supporté : {extension}",
            })
            continue

        # Taille vérifiée AVANT de charger le fichier en mémoire :
        # un fichier de 2 Go est rejeté sans jamais occuper la RAM
        if fichier.size is not None and fichier.size > TAILLE_MAX_OCTETS:
            resultats.append({
                "nom_fichier": fichier.filename,
                "statut": "refuse",
                "detail": "Fichier trop volumineux (max 10 Mo)",
            })
            continue

        contenu = await fichier.read()
        if len(contenu) > TAILLE_MAX_OCTETS:  # filet de sécurité si size était absent
            resultats.append({
                "nom_fichier": fichier.filename,
                "statut": "refuse",
                "detail": "Fichier trop volumineux (max 10 Mo)",
            })
            continue

        try:
            texte = nettoyer_texte(extraire_texte(contenu, fichier.filename))
        except Exception as exc:
            resultats.append({
                "nom_fichier": fichier.filename,
                "statut": "refuse",
                "detail": f"Extraction du texte impossible : {exc}",
            })
            continue

        chemin_stockage = STORAGE_DIR / f"{uuid.uuid4()}_{fichier.filename}"
        chemin_stockage.write_bytes(contenu)

        # Le document est enregistré AVANT la classification : même si l'IA
        # est indisponible, le dépôt n'est jamais perdu (NFR Fiabilité)
        document = Document(
            employe_id=employe.id_compte,
            nom_fichier=fichier.filename,
            format=extension.lstrip("."),
            taille=len(contenu),
            chemin_stockage=str(chemin_stockage),
            texte_extrait=texte,
        )
        db.add(document)
        db.commit()
        db.refresh(document)
        ids_a_classer.append(document.id_doc)

        resultats.append({
            "id_doc": str(document.id_doc),
            "nom_fichier": document.nom_fichier,
            "statut": "en_attente",
            "detail": "Classification en cours...",
        })

    # Un seul fichier accepté : classification immédiate, l'employé voit le résultat directement
    if len(fichiers) == 1 and len(ids_a_classer) == 1:
        document = db.get(Document, ids_a_classer[0])
        try:
            async with verrou_classification:
                classification = await asyncio.to_thread(_classifier_et_enregistrer, document, db)
            resultats[-1] = {
                "id_doc": str(document.id_doc),
                "nom_fichier": document.nom_fichier,
                "statut": "classe",
                "categorie": classification.categorie.nom,
                "score": float(classification.score_confiance),
                "resume": classification.resume,
            }
        except (requests.exceptions.RequestException, ValueError):
            db.rollback()
            resultats[-1]["detail"] = (
                "Le moteur IA est indisponible : le document est en file d'attente "
                "et sera classé automatiquement dès son retour."
            )
    elif ids_a_classer:
        # Plusieurs fichiers : classification en tâche de fond, la réponse part tout de suite
        asyncio.create_task(_classer_lot_en_arriere_plan(ids_a_classer))

    return {"resultats": resultats}


def _classification_actuelle(document: Document) -> Classification | None:
    return next((c for c in document.classifications if c.est_actuelle), None)


def _serialiser_document(document: Document) -> dict:
    classification = _classification_actuelle(document)
    return {
        "id_doc": str(document.id_doc),
        "nom_fichier": document.nom_fichier,
        "date_depot": document.date_depot.isoformat(),
        "categorie": classification.categorie.nom if classification else None,
        "score": float(classification.score_confiance) if classification else None,
        "resume": classification.resume if classification else None,
        "corrige_manuellement": classification.corrige_manuellement if classification else False,
    }


def _recuperer_document_de_l_employe(id_doc: uuid.UUID, employe: Employe, db: Session) -> Document:
    document = db.get(Document, id_doc)
    if document is None or document.employe_id != employe.id_compte:
        # NFR Sécurité : ne pas distinguer "n'existe pas" de "appartient à quelqu'un d'autre"
        raise HTTPException(status_code=404, detail="Document introuvable")
    return document


@app.get("/documents")
def lister_documents(
    recherche: str | None = None,
    categorie: str | None = None,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    requete = db.query(Document).filter(Document.employe_id == employe.id_compte)
    if recherche:
        motif = f"%{recherche}%"
        requete = requete.filter(
            or_(Document.nom_fichier.ilike(motif), Document.texte_extrait.ilike(motif))
        )
    documents = requete.order_by(Document.date_depot.desc()).all()
    resultats = [_serialiser_document(doc) for doc in documents]
    if categorie:
        resultats = [d for d in resultats if d["categorie"] == categorie]
    return resultats


# Déclarée AVANT /documents/{id_doc} : sinon « archive » serait interprété comme un UUID
@app.get("/documents/archive")
def telecharger_archive(
    recherche: str | None = None,
    categorie: str | None = None,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    requete = db.query(Document).filter(Document.employe_id == employe.id_compte)
    if recherche:
        motif = f"%{recherche}%"
        requete = requete.filter(
            or_(Document.nom_fichier.ilike(motif), Document.texte_extrait.ilike(motif))
        )
    documents = requete.order_by(Document.date_depot.desc()).all()
    if categorie:
        documents = [
            d for d in documents
            if (c := _classification_actuelle(d)) and c.categorie.nom == categorie
        ]

    tampon = io.BytesIO()
    nb_fichiers = 0
    noms_utilises: set[str] = set()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as archive:
        for document in documents:
            chemin = Path(document.chemin_stockage)
            if not chemin.exists():
                continue
            # Deux documents peuvent porter le même nom d'origine : on suffixe (2), (3)…
            nom = document.nom_fichier
            base, ext = Path(nom).stem, Path(nom).suffix
            compteur = 2
            while nom in noms_utilises:
                nom = f"{base} ({compteur}){ext}"
                compteur += 1
            noms_utilises.add(nom)
            archive.write(chemin, arcname=nom)
            nb_fichiers += 1

    if nb_fichiers == 0:
        raise HTTPException(status_code=404, detail="Aucun fichier à télécharger pour cette sélection")

    tampon.seek(0)
    return StreamingResponse(
        tampon,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="documents.zip"'},
    )


@app.get("/documents/{id_doc}")
def detail_document(
    id_doc: uuid.UUID,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    document = _recuperer_document_de_l_employe(id_doc, employe, db)
    return {
        **_serialiser_document(document),
        "format": document.format,
        "taille": document.taille,
        "texte_extrait": document.texte_extrait,
    }


@app.get("/documents/{id_doc}/fichier")
def recuperer_fichier(
    id_doc: uuid.UUID,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    document = _recuperer_document_de_l_employe(id_doc, employe, db)
    chemin = Path(document.chemin_stockage)
    if not chemin.exists():
        raise HTTPException(status_code=404, detail="Fichier absent du stockage")
    type_mime = mimetypes.guess_type(document.nom_fichier)[0] or "application/octet-stream"
    return FileResponse(chemin, media_type=type_mime, filename=document.nom_fichier)


class CorrectionClassification(BaseModel):
    nouvelle_categorie: str


@app.post("/documents/{id_doc}/corriger")
def corriger_classification(
    id_doc: uuid.UUID,
    correction: CorrectionClassification,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    document = _recuperer_document_de_l_employe(id_doc, employe, db)

    categorie = db.query(Categorie).filter(
        Categorie.nom == correction.nouvelle_categorie, Categorie.active == True
    ).first()
    if categorie is None:
        raise HTTPException(status_code=400, detail="Catégorie inconnue ou inactive")

    ancienne_classification = _classification_actuelle(document)
    if ancienne_classification:
        ancienne_classification.est_actuelle = False

    nouvelle_classification = Classification(
        document_id=document.id_doc,
        categorie_id=categorie.id_categorie,
        score_confiance=1.0,
        resume=ancienne_classification.resume if ancienne_classification else document.resume,
        corrige_manuellement=True,
        est_actuelle=True,
    )
    db.add(nouvelle_classification)
    db.commit()

    return _serialiser_document(document)


class ModificationDocument(BaseModel):
    nom_fichier: str


@app.patch("/documents/{id_doc}")
def modifier_document(
    id_doc: uuid.UUID,
    modification: ModificationDocument,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    document = _recuperer_document_de_l_employe(id_doc, employe, db)
    document.nom_fichier = modification.nom_fichier
    db.commit()
    return _serialiser_document(document)


@app.delete("/documents/{id_doc}")
def supprimer_document(
    id_doc: uuid.UUID,
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    document = _recuperer_document_de_l_employe(id_doc, employe, db)
    Path(document.chemin_stockage).unlink(missing_ok=True)
    db.delete(document)
    db.commit()
    return {"detail": "Document supprimé"}


ROLES_VALIDES = {"EMPLOYE", "ADMINISTRATEUR"}


def _serialiser_compte(employe: Employe) -> dict:
    return {
        "id_compte": str(employe.id_compte),
        "nom": employe.nom,
        "prenom": employe.prenom,
        "mail": employe.mail,
        "telephone": employe.telephone,
        "role": employe.role,
        "statut": employe.statut,
        "date_creation": employe.date_creation.isoformat(),
        "derniere_connexion": employe.derniere_connexion.isoformat() if employe.derniere_connexion else None,
    }


@app.get("/comptes")
def lister_comptes(admin: Employe = Depends(get_current_admin), db: Session = Depends(get_db)):
    comptes = db.query(Employe).order_by(Employe.date_creation.desc()).all()
    return [_serialiser_compte(c) for c in comptes]


class CreationCompte(BaseModel):
    nom: str
    prenom: str
    mail: str
    telephone: str | None = None
    mot_de_passe: str
    role: str = "EMPLOYE"


@app.post("/comptes")
def creer_compte(
    donnees: CreationCompte,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if donnees.role not in ROLES_VALIDES:
        raise HTTPException(status_code=400, detail=f"Rôle invalide, attendu : {ROLES_VALIDES}")

    if db.query(Employe).filter(Employe.mail == donnees.mail).first():
        raise HTTPException(status_code=400, detail="Cet email est déjà utilisé")

    nouveau_compte = Employe(
        nom=donnees.nom,
        prenom=donnees.prenom,
        mail=donnees.mail,
        telephone=donnees.telephone,
        mot_de_passe=hash_password(donnees.mot_de_passe),
        role=donnees.role,
    )
    db.add(nouveau_compte)
    db.commit()
    db.refresh(nouveau_compte)
    return _serialiser_compte(nouveau_compte)


class ModificationCompte(BaseModel):
    nom: str | None = None
    prenom: str | None = None
    mail: str | None = None
    telephone: str | None = None


@app.patch("/comptes/{id_compte}")
def modifier_compte(
    id_compte: uuid.UUID,
    modification: ModificationCompte,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    compte = db.get(Employe, id_compte)
    if compte is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    donnees = modification.model_dump(exclude_unset=True)
    for champ, valeur in donnees.items():
        setattr(compte, champ, valeur)

    db.commit()
    return _serialiser_compte(compte)


class ChangementStatut(BaseModel):
    statut: bool


@app.patch("/comptes/{id_compte}/statut")
def changer_statut_compte(
    id_compte: uuid.UUID,
    changement: ChangementStatut,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if id_compte == admin.id_compte and not changement.statut:
        raise HTTPException(
            status_code=400,
            detail="Un administrateur ne peut pas désactiver son propre compte",
        )

    compte = db.get(Employe, id_compte)
    if compte is None:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    compte.statut = changement.statut
    db.commit()
    return _serialiser_compte(compte)


def _documents_periode(
    db: Session, date_debut: datetime | None, date_fin: datetime | None
) -> list[Document]:
    requete = db.query(Document)
    if date_debut:
        requete = requete.filter(Document.date_depot >= date_debut)
    if date_fin:
        requete = requete.filter(Document.date_depot <= date_fin)
    return requete.order_by(Document.date_depot.desc()).all()


@app.get("/metriques")
def obtenir_metriques(
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    documents = _documents_periode(db, date_debut, date_fin)

    total = len(documents)
    documents_corriges = sum(
        1 for doc in documents if any(c.corrige_manuellement for c in doc.classifications)
    )
    taux_precision = (total - documents_corriges) / total if total else None

    repartition: dict[str, int] = {}
    for doc in documents:
        classification = _classification_actuelle(doc)
        if classification:
            nom = classification.categorie.nom
            repartition[nom] = repartition.get(nom, 0) + 1

    return {
        "periode": {
            "debut": date_debut.isoformat() if date_debut else None,
            "fin": date_fin.isoformat() if date_fin else None,
        },
        "volume_total": total,
        "documents_corriges": documents_corriges,
        "taux_precision_global": round(taux_precision, 4) if taux_precision is not None else None,
        "repartition_par_categorie": repartition,
    }


def _classification_origine(document: Document) -> Classification | None:
    """La prédiction initiale du modèle IA (jamais une correction humaine)."""
    automatiques = [c for c in document.classifications if not c.corrige_manuellement]
    if not automatiques:
        return None
    return min(automatiques, key=lambda c: c.date_classification)


@app.get("/metriques/evaluation")
def evaluer_classification(
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    documents = _documents_periode(db, date_debut, date_fin)

    # Paires (prédiction du modèle, catégorie validée par l'humain)
    paires: list[tuple[str, str]] = []
    for doc in documents:
        origine = _classification_origine(doc)
        actuelle = _classification_actuelle(doc)
        if origine and actuelle:
            paires.append((origine.categorie.nom, actuelle.categorie.nom))

    categories = sorted({nom for paire in paires for nom in paire})

    resultats = {}
    somme_f1 = 0.0
    for cat in categories:
        vrais_positifs = sum(1 for pred, vrai in paires if pred == cat and vrai == cat)
        faux_positifs = sum(1 for pred, vrai in paires if pred == cat and vrai != cat)
        faux_negatifs = sum(1 for pred, vrai in paires if pred != cat and vrai == cat)

        precision = vrais_positifs / (vrais_positifs + faux_positifs) if (vrais_positifs + faux_positifs) else None
        rappel = vrais_positifs / (vrais_positifs + faux_negatifs) if (vrais_positifs + faux_negatifs) else None
        f1 = (
            2 * precision * rappel / (precision + rappel)
            if precision and rappel
            else (0.0 if precision is not None or rappel is not None else None)
        )

        resultats[cat] = {
            "precision": round(precision, 4) if precision is not None else None,
            "rappel": round(rappel, 4) if rappel is not None else None,
            "f1": round(f1, 4) if f1 is not None else None,
            "support": vrais_positifs + faux_negatifs,  # nb de documents réellement dans cette catégorie
        }
        somme_f1 += f1 or 0.0

    f1_macro = round(somme_f1 / len(categories), 4) if categories else None

    return {
        "nb_documents_evalues": len(paires),
        "par_categorie": resultats,
        "f1_macro": f1_macro,
        "objectif_f1": 0.80,
        "objectif_atteint": f1_macro >= 0.80 if f1_macro is not None else None,
    }


@app.get("/metriques/export")
def exporter_metriques_csv(
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    documents = _documents_periode(db, date_debut, date_fin)

    tampon = io.StringIO()
    # BOM UTF-8 : sans lui, Excel n'identifie pas l'encodage et abîme les accents
    tampon.write("﻿")
    # Point-virgule : le séparateur attendu par Excel en configuration française
    ecrivain = csv.writer(tampon, delimiter=";")
    ecrivain.writerow(
        ["nom_fichier", "date_depot", "categorie", "score_confiance", "corrige_manuellement"]
    )
    for doc in documents:
        classification = _classification_actuelle(doc)
        ecrivain.writerow([
            doc.nom_fichier,
            doc.date_depot.isoformat(),
            classification.categorie.nom if classification else "",
            float(classification.score_confiance) if classification else "",
            classification.corrige_manuellement if classification else "",
        ])
    tampon.seek(0)

    return StreamingResponse(
        tampon,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=rapport_metriques.csv"},
    )
