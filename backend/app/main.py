import asyncio
import csv
import io
import mimetypes
import uuid
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from urllib.parse import quote

import requests
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.auth import (
    creer_token_acces, verifier_mot_de_passe, hash_password,
    get_current_employe, get_current_admin, get_current_superadmin,
    generer_code_otp, generer_token_activation, hacher_secret, verifier_secret, est_expire,
    OTP_VALIDITE_MINUTES, ACTIVATION_VALIDITE_HEURES,
)
from app.config import FRONTEND_URL, DEMANDE_DEST
from app.database import get_db, SessionLocal
from app.email import envoyer_email
from app.models import Document, Classification, Categorie, Employe, Entreprise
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
    # Cloisonnement (EF-16d) : la classification n'utilise que les catégories de l'entreprise
    # à laquelle appartient le propriétaire du document
    entreprise_id = document.proprietaire.entreprise_id

    mode = document.mode_classification  # "supervise" | "auto" (choisi au dépôt)

    # Trop peu de texte (image sans texte, fichier vide, OCR raté) : on ne demande
    # pas à l'IA de classer du vide — elle inventerait une réponse avec aplomb.
    # Repli explicite sur « Autre » avec un score nul, corrigeable manuellement.
    # On ne crée jamais de catégorie à partir d'un document vide, même en mode auto.
    if len(texte) < MIN_CARACTERES_POUR_CLASSIFIER:
        resultat_ia = {
            "categorie": "Autre",
            "score": 0.0,
            "resume": "Aucun texte exploitable n'a pu être extrait de ce document "
                      "(fichier vide ou image sans texte lisible) : classement par défaut.",
        }
        mode = "supervise"
        print(f"Classification : texte insuffisant pour {document.nom_fichier}, repli sur Autre.")
    else:
        categories = charger_categories_actives(entreprise_id)
        resultat_ia = classifier(texte, categories, mode)

    nom_propose = (resultat_ia["categorie"] or "").strip()

    # Correspondance à une catégorie existante de l'entreprise, insensible à la casse
    # (évite les doublons « Facture » / « facture »)
    categorie = db.query(Categorie).filter(
        Categorie.entreprise_id == entreprise_id,
        func.lower(Categorie.nom) == nom_propose.lower(),
    ).first()

    if categorie is None and mode == "auto" and nom_propose and nom_propose.lower() != "autre":
        # EF-16b : aucune catégorie existante ne correspond -> l'IA en crée une nouvelle
        # (origine AUTO), immédiatement disponible pour les dépôts suivants
        categorie = Categorie(
            nom=nom_propose,
            description="Créée automatiquement par l'IA",
            entreprise_id=entreprise_id,
            origine="AUTO",
        )
        db.add(categorie)
        db.flush()  # obtenir l'id avant de créer la classification
        print(f"Mode auto : nouvelle catégorie « {nom_propose} » créée pour {document.nom_fichier}.")

    if categorie is None:  # mode supervisé, ou repli après un « Autre » proposé
        categorie = db.query(Categorie).filter(
            Categorie.entreprise_id == entreprise_id, Categorie.nom == "Autre"
        ).first()
    if categorie is None:  # « Autre » supprimée ou renommée : dernier filet de sécurité
        categorie = db.query(Categorie).filter(
            Categorie.entreprise_id == entreprise_id, Categorie.active == True
        ).first()

    document.resume = resultat_ia["resume"]
    classification = Classification(
        document_id=document.id_doc,
        categorie_id=categorie.id_categorie,
        score_confiance=resultat_ia["score"],
        resume=resultat_ia["resume"],
        est_actuelle=True,
        duree_ms=resultat_ia.get("duree_ms"),  # None pour le repli « texte insuffisant »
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
    return {"status": "ok"}


class DemandeAcces(BaseModel):
    entreprise: str
    prenom: str
    nom: str
    mail: str
    telephone: str | None = None
    message: str | None = None


@app.post("/demandes")
def demander_acces(donnees: DemandeAcces):
    """Formulaire public de la landing : envoie une demande d'ouverture d'espace à l'éditeur."""
    entreprise = donnees.entreprise.strip()
    prenom = donnees.prenom.strip()
    nom = donnees.nom.strip()
    mail = donnees.mail.strip()
    if not (entreprise and prenom and nom and mail):
        raise HTTPException(
            status_code=400, detail="Entreprise, prénom, nom et e-mail sont obligatoires"
        )

    corps = (
        "Nouvelle demande d'ouverture d'espace depuis le site.\n\n"
        f"Entreprise : {entreprise}\n"
        f"Contact : {prenom} {nom}\n"
        f"E-mail : {mail}\n"
        f"Téléphone : {donnees.telephone.strip() if donnees.telephone else 'non renseigné'}\n\n"
        f"Message :\n{donnees.message.strip() if donnees.message else '(aucun)'}\n"
    )
    try:
        envoyer_email(DEMANDE_DEST, f"Demande d'accès : {entreprise}", corps)
    except Exception as exc:
        print(f"Échec d'envoi de la demande d'accès ({mail}) : {exc!r}")
        raise HTTPException(
            status_code=503,
            detail="Impossible d'envoyer la demande pour le moment. Réessayez plus tard.",
        )
    return {"detail": "Demande envoyée"}


@app.get("/categories")
def lister_categories(employe: Employe = Depends(get_current_employe)):
    return charger_categories_actives(employe.entreprise_id)


def _serialiser_categorie(categorie: Categorie) -> dict:
    return {
        "id_categorie": str(categorie.id_categorie),
        "nom": categorie.nom,
        "description": categorie.description,
        "active": categorie.active,
        "origine": categorie.origine,
    }


@app.get("/categories/toutes")
def lister_toutes_categories(admin: Employe = Depends(get_current_admin), db: Session = Depends(get_db)):
    categories = (
        db.query(Categorie)
        .filter(Categorie.entreprise_id == admin.entreprise_id)
        .order_by(Categorie.nom)
        .all()
    )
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
    existe = db.query(Categorie).filter(
        Categorie.nom == donnees.nom,
        Categorie.entreprise_id == admin.entreprise_id,
    ).first()
    if existe:
        raise HTTPException(status_code=400, detail="Cette catégorie existe déjà")

    categorie = Categorie(
        nom=donnees.nom,
        description=donnees.description,
        entreprise_id=admin.entreprise_id,
    )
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
    if categorie is None or categorie.entreprise_id != admin.entreprise_id:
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
    if categorie is None or categorie.entreprise_id != admin.entreprise_id:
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
    if employe.entreprise_id is not None and employe.entreprise is not None \
            and not employe.entreprise.statut:
        raise HTTPException(status_code=403, detail="Entreprise suspendue")

    # EF-01b : second facteur obligatoire — on n'ouvre pas encore la session,
    # on envoie un code OTP à usage unique par e-mail
    code = generer_code_otp()
    employe.otp_hash = hacher_secret(code)
    employe.otp_expiration = datetime.now(timezone.utc) + timedelta(minutes=OTP_VALIDITE_MINUTES)
    db.commit()
    try:
        envoyer_email(
            employe.mail,
            "Votre code de connexion",
            f"Bonjour {employe.prenom},\n\n"
            f"Votre code de vérification est : {code}\n"
            f"Il est valable {OTP_VALIDITE_MINUTES} minutes.\n\n"
            "Si vous n'êtes pas à l'origine de cette connexion, ignorez ce message.",
        )
    except Exception as exc:
        # Un e-mail qui échoue ne doit pas remonter une erreur 500 illisible
        print(f"Échec d'envoi de l'e-mail OTP à {employe.mail} : {exc!r}")
        raise HTTPException(
            status_code=503,
            detail="Impossible d'envoyer le code de vérification pour le moment. Réessaie plus tard.",
        )
    return {"otp_requis": True, "mail": employe.mail}


def _reponse_session(employe: Employe) -> dict:
    return {
        "access_token": creer_token_acces(employe),
        "token_type": "bearer",
        "role": employe.role,
        "prenom": employe.prenom,
        "nom": employe.nom,
    }


class VerificationOTP(BaseModel):
    mail: str
    code: str


@app.post("/auth/verifier-otp")
def verifier_otp(donnees: VerificationOTP, db: Session = Depends(get_db)):
    employe = db.query(Employe).filter(Employe.mail == donnees.mail).first()
    erreur = HTTPException(status_code=401, detail="Code invalide ou expiré")
    if (employe is None or est_expire(employe.otp_expiration)
            or not verifier_secret(donnees.code, employe.otp_hash)):
        raise erreur

    # Code correct : usage unique (on l'efface) et ouverture de la session
    employe.otp_hash = None
    employe.otp_expiration = None
    employe.derniere_connexion = datetime.now(timezone.utc)
    db.commit()
    return _reponse_session(employe)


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
    mode: str = Form("supervise"),  # "supervise" (repli Autre) ou "auto" (EF-16b)
    employe: Employe = Depends(get_current_employe),
    db: Session = Depends(get_db),
):
    if mode not in ("supervise", "auto"):
        mode = "supervise"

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
            mode_classification=mode,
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
        "format": document.format,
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


@app.get("/documents/archive/entreprise")
def telecharger_archive_entreprise(
    categorie: str | None = None,
    employe_id: uuid.UUID | None = None,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Archive zip de tous les documents de l'entreprise (tous employés confondus),
    filtrable par catégorie et/ou par employé. Réservé aux administrateurs."""
    requete = (
        db.query(Document)
        .join(Employe, Document.employe_id == Employe.id_compte)
        .filter(Employe.entreprise_id == admin.entreprise_id)
    )
    if employe_id:
        requete = requete.filter(Document.employe_id == employe_id)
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
        Categorie.nom == correction.nouvelle_categorie,
        Categorie.active == True,
        Categorie.entreprise_id == employe.entreprise_id,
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
        "en_attente_activation": employe.activation_hash is not None,
        "date_creation": employe.date_creation.isoformat(),
        "derniere_connexion": employe.derniere_connexion.isoformat() if employe.derniere_connexion else None,
    }


@app.get("/comptes")
def lister_comptes(admin: Employe = Depends(get_current_admin), db: Session = Depends(get_db)):
    comptes = (
        db.query(Employe)
        .filter(Employe.entreprise_id == admin.entreprise_id)
        .order_by(Employe.date_creation.desc())
        .all()
    )
    return [_serialiser_compte(c) for c in comptes]


def _provisionner_compte(db, *, nom, prenom, mail, role, entreprise_id, telephone=None):
    """Crée un compte sans mot de passe utilisable et envoie le lien d'activation (EF-02b).
    Le compte reçoit un mot de passe aléatoire inutilisable tant qu'il n'est pas activé."""
    token = generer_token_activation()
    compte = Employe(
        nom=nom,
        prenom=prenom,
        mail=mail,
        telephone=telephone,
        mot_de_passe=hash_password(generer_token_activation()),  # inutilisable tant que non activé
        role=role,
        entreprise_id=entreprise_id,
        activation_hash=hacher_secret(token),
        activation_expiration=datetime.now(timezone.utc) + timedelta(hours=ACTIVATION_VALIDITE_HEURES),
    )
    db.add(compte)
    db.commit()
    db.refresh(compte)

    lien = f"{FRONTEND_URL}/activer?token={token}&mail={quote(mail)}"
    try:
        envoyer_email(
            mail,
            "Activez votre compte",
            f"Bonjour {prenom},\n\n"
            "Un compte a été créé pour vous sur la plateforme de classification de documents.\n"
            "Cliquez sur le lien ci-dessous pour définir votre mot de passe et activer votre compte :\n\n"
            f"{lien}\n\n"
            f"Ce lien est valable {ACTIVATION_VALIDITE_HEURES} heures.",
        )
    except Exception as exc:
        # Le compte est créé ; l'e-mail est au mieux — on n'échoue pas la requête pour autant
        print(f"Échec d'envoi de l'e-mail d'activation à {mail} : {exc!r}")

    return compte


class CreationCompte(BaseModel):
    nom: str
    prenom: str
    mail: str
    telephone: str | None = None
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

    compte = _provisionner_compte(
        db, nom=donnees.nom, prenom=donnees.prenom, mail=donnees.mail,
        role=donnees.role, entreprise_id=admin.entreprise_id, telephone=donnees.telephone,
    )
    return _serialiser_compte(compte)


class ActivationCompte(BaseModel):
    mail: str
    token: str
    mot_de_passe: str


@app.post("/auth/activer")
def activer_compte(donnees: ActivationCompte, db: Session = Depends(get_db)):
    employe = db.query(Employe).filter(Employe.mail == donnees.mail).first()
    erreur = HTTPException(status_code=400, detail="Lien d'activation invalide ou expiré")
    if (employe is None or est_expire(employe.activation_expiration)
            or not verifier_secret(donnees.token, employe.activation_hash)):
        raise erreur
    if len(donnees.mot_de_passe) < 8:
        raise HTTPException(
            status_code=400, detail="Le mot de passe doit contenir au moins 8 caractères"
        )

    employe.mot_de_passe = hash_password(donnees.mot_de_passe)
    employe.activation_hash = None
    employe.activation_expiration = None
    employe.statut = True
    db.commit()
    return {"detail": "Compte activé. Vous pouvez maintenant vous connecter."}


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
    if compte is None or compte.entreprise_id != admin.entreprise_id:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    donnees = modification.model_dump(exclude_unset=True)
    nouveau_mail = donnees.get("mail")
    if nouveau_mail and nouveau_mail != compte.mail:
        if db.query(Employe).filter(Employe.mail == nouveau_mail).first():
            raise HTTPException(status_code=400, detail="Cet email est déjà utilisé")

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
    if compte is None or compte.entreprise_id != admin.entreprise_id:
        raise HTTPException(status_code=404, detail="Compte introuvable")

    compte.statut = changement.statut
    db.commit()
    return _serialiser_compte(compte)


def _documents_periode(
    db: Session, date_debut: datetime | None, date_fin: datetime | None, entreprise_id
) -> list[Document]:
    # Cloisonnement : ne comptabiliser que les documents des employés de l'entreprise
    requete = (
        db.query(Document)
        .join(Employe, Document.employe_id == Employe.id_compte)
        .filter(Employe.entreprise_id == entreprise_id)
    )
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
    documents = _documents_periode(db, date_debut, date_fin, admin.entreprise_id)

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


@app.get("/metriques/par-employe")
def metriques_par_employe(
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    """Volume déposé, corrections et répartition par catégorie, ventilés par employé —
    donne à l'administrateur une vision du travail réalisé par chacun."""
    documents = _documents_periode(db, date_debut, date_fin, admin.entreprise_id)

    par_employe: dict[uuid.UUID, dict] = {}
    for doc in documents:
        emp = doc.proprietaire
        entree = par_employe.setdefault(emp.id_compte, {
            "id_compte": str(emp.id_compte),
            "nom": emp.nom,
            "prenom": emp.prenom,
            "mail": emp.mail,
            "role": emp.role,
            "statut": emp.statut,
            "volume_total": 0,
            "documents_corriges": 0,
            "repartition_par_categorie": {},
        })
        entree["volume_total"] += 1
        if any(c.corrige_manuellement for c in doc.classifications):
            entree["documents_corriges"] += 1
        classification = _classification_actuelle(doc)
        if classification:
            nom_cat = classification.categorie.nom
            entree["repartition_par_categorie"][nom_cat] = (
                entree["repartition_par_categorie"].get(nom_cat, 0) + 1
            )

    # Inclure aussi les employés n'ayant déposé aucun document sur la période,
    # pour que l'admin voie l'équipe entière et pas seulement les contributeurs actifs
    employes_entreprise = (
        db.query(Employe)
        .filter(Employe.entreprise_id == admin.entreprise_id, Employe.role != "SUPERADMIN")
        .all()
    )
    for emp in employes_entreprise:
        par_employe.setdefault(emp.id_compte, {
            "id_compte": str(emp.id_compte),
            "nom": emp.nom,
            "prenom": emp.prenom,
            "mail": emp.mail,
            "role": emp.role,
            "statut": emp.statut,
            "volume_total": 0,
            "documents_corriges": 0,
            "repartition_par_categorie": {},
        })

    resultats = list(par_employe.values())
    for e in resultats:
        e["taux_precision"] = (
            round((e["volume_total"] - e["documents_corriges"]) / e["volume_total"], 4)
            if e["volume_total"] else None
        )
    resultats.sort(key=lambda e: e["volume_total"], reverse=True)

    return {
        "periode": {
            "debut": date_debut.isoformat() if date_debut else None,
            "fin": date_fin.isoformat() if date_fin else None,
        },
        "employes": resultats,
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
    documents = _documents_periode(db, date_debut, date_fin, admin.entreprise_id)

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


def _export_csv(documents: list[Document]) -> StreamingResponse:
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


def _export_pdf(
    documents: list[Document], date_debut: datetime | None, date_fin: datetime | None
) -> StreamingResponse:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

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

    styles = getSampleStyleSheet()
    style_cellule = ParagraphStyle("cellule", fontSize=8, leading=10)
    bleu, gris = colors.HexColor("#274060"), colors.HexColor("#c9c9c9")

    def _tableau(donnees, largeurs, entete=True):
        t = Table(donnees, colWidths=largeurs, repeatRows=1 if entete else 0)
        style = [
            ("GRID", (0, 0), (-1, -1), 0.5, gris),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        if entete:
            style += [
                ("BACKGROUND", (0, 0), (-1, 0), bleu),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8fa")]),
            ]
        t.setStyle(TableStyle(style))
        return t

    elements = [Paragraph("Rapport de métriques — Classification IA", styles["Title"])]
    debut = date_debut.strftime("%d/%m/%Y") if date_debut else "origine"
    fin = date_fin.strftime("%d/%m/%Y") if date_fin else "aujourd'hui"
    elements.append(Paragraph(f"Période : {debut} → {fin}", styles["Normal"]))
    elements.append(Spacer(1, 8 * mm))

    taux_txt = f"{taux_precision * 100:.1f} %" if taux_precision is not None else "—"
    synthese = [
        ["Documents traités", str(total)],
        ["Corrigés manuellement", str(documents_corriges)],
        ["Taux de précision global", taux_txt],
    ]
    synth = _tableau(synthese, [80 * mm, 40 * mm], entete=False)
    synth.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, gris),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f0f3f7")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(synth)
    elements.append(Spacer(1, 8 * mm))

    if repartition:
        elements.append(Paragraph("Répartition par catégorie", styles["Heading2"]))
        data = [["Catégorie", "Documents"]] + [
            [nom, str(n)] for nom, n in sorted(repartition.items(), key=lambda x: -x[1])
        ]
        elements.append(_tableau(data, [80 * mm, 40 * mm]))
        elements.append(Spacer(1, 8 * mm))

    elements.append(Paragraph("Détail des documents", styles["Heading2"]))
    lignes = [["Fichier", "Date", "Catégorie", "Score", "Corrigé"]]
    for doc in documents:
        classification = _classification_actuelle(doc)
        lignes.append([
            Paragraph(doc.nom_fichier, style_cellule),
            doc.date_depot.strftime("%d/%m/%Y %H:%M"),
            Paragraph(classification.categorie.nom if classification else "—", style_cellule),
            f"{float(classification.score_confiance):.2f}" if classification else "—",
            "Oui" if (classification and classification.corrige_manuellement) else "Non",
        ])
    elements.append(_tableau(lignes, [52 * mm, 30 * mm, 40 * mm, 16 * mm, 18 * mm]))

    tampon = io.BytesIO()
    SimpleDocTemplate(
        tampon, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
    ).build(elements)
    tampon.seek(0)

    return StreamingResponse(
        tampon,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=rapport_metriques.pdf"},
    )


@app.get("/metriques/export")
def exporter_metriques(
    format: str = "csv",
    date_debut: datetime | None = None,
    date_fin: datetime | None = None,
    admin: Employe = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if format not in ("csv", "pdf"):
        raise HTTPException(status_code=400, detail="Format invalide, attendu : csv ou pdf")

    documents = _documents_periode(db, date_debut, date_fin, admin.entreprise_id)
    if format == "pdf":
        return _export_pdf(documents, date_debut, date_fin)
    return _export_csv(documents)


# --- Gestion des entreprises (EF-06b) : réservée au super-administrateur ---

def _serialiser_entreprise(entreprise: Entreprise, nb_employes: int = 0, nb_documents: int = 0) -> dict:
    return {
        "id_entreprise": str(entreprise.id_entreprise),
        "nom": entreprise.nom,
        "statut": entreprise.statut,
        "date_creation": entreprise.date_creation.isoformat(),
        "nb_employes": nb_employes,
        "nb_documents": nb_documents,
    }


@app.get("/entreprises")
def lister_entreprises(
    superadmin: Employe = Depends(get_current_superadmin), db: Session = Depends(get_db)
):
    entreprises = db.query(Entreprise).order_by(Entreprise.date_creation.desc()).all()
    # Volumes par entreprise : le super-admin supervise sans accéder aux documents eux-mêmes
    nb_emp = dict(
        db.query(Employe.entreprise_id, func.count(Employe.id_compte))
        .group_by(Employe.entreprise_id).all()
    )
    nb_doc = dict(
        db.query(Employe.entreprise_id, func.count(Document.id_doc))
        .join(Document, Document.employe_id == Employe.id_compte)
        .group_by(Employe.entreprise_id).all()
    )
    return [
        _serialiser_entreprise(e, nb_emp.get(e.id_entreprise, 0), nb_doc.get(e.id_entreprise, 0))
        for e in entreprises
    ]


class CreationEntreprise(BaseModel):
    nom: str
    admin_nom: str
    admin_prenom: str
    admin_mail: str


@app.post("/entreprises")
def creer_entreprise(
    donnees: CreationEntreprise,
    superadmin: Employe = Depends(get_current_superadmin),
    db: Session = Depends(get_db),
):
    nom = donnees.nom.strip()
    admin_nom = donnees.admin_nom.strip()
    admin_prenom = donnees.admin_prenom.strip()
    admin_mail = donnees.admin_mail.strip()

    if not nom:
        raise HTTPException(status_code=400, detail="Le nom de l'entreprise est obligatoire")
    if not (admin_nom and admin_prenom and admin_mail):
        raise HTTPException(
            status_code=400,
            detail="Le nom, le prénom et l'e-mail de l'administrateur sont obligatoires",
        )
    if db.query(Entreprise).filter(Entreprise.nom == nom).first():
        raise HTTPException(status_code=400, detail="Cette entreprise existe déjà")
    # Vérifié AVANT de créer l'entreprise, pour ne pas laisser une entreprise sans administrateur
    if db.query(Employe).filter(Employe.mail == admin_mail).first():
        raise HTTPException(status_code=400, detail="Cet e-mail est déjà utilisé")

    entreprise = Entreprise(nom=nom)
    db.add(entreprise)
    db.commit()
    db.refresh(entreprise)

    # Premier administrateur de l'entreprise : créé et invité par e-mail (lien d'activation)
    _provisionner_compte(
        db, nom=admin_nom, prenom=admin_prenom, mail=admin_mail,
        role="ADMINISTRATEUR", entreprise_id=entreprise.id_entreprise,
    )
    return _serialiser_entreprise(entreprise)


class ChangementStatutEntreprise(BaseModel):
    statut: bool


@app.patch("/entreprises/{id_entreprise}/statut")
def changer_statut_entreprise(
    id_entreprise: uuid.UUID,
    changement: ChangementStatutEntreprise,
    superadmin: Employe = Depends(get_current_superadmin),
    db: Session = Depends(get_db),
):
    entreprise = db.get(Entreprise, id_entreprise)
    if entreprise is None:
        raise HTTPException(status_code=404, detail="Entreprise introuvable")

    entreprise.statut = changement.statut
    db.commit()
    return _serialiser_entreprise(entreprise)
