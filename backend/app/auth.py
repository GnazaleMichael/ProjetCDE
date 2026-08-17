import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import SECRET_KEY
from app.database import get_db
from app.models import Employe

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
OTP_VALIDITE_MINUTES = 10
ACTIVATION_VALIDITE_HEURES = 48

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def hash_password(mot_de_passe: str) -> str:
    return pwd_context.hash(mot_de_passe)


def verifier_mot_de_passe(mot_de_passe: str, hash_stocke: str) -> bool:
    return pwd_context.verify(mot_de_passe, hash_stocke)


def generer_code_otp() -> str:
    """Code à 6 chiffres pour le second facteur (EF-01b)."""
    return f"{secrets.randbelow(1_000_000):06d}"


def generer_token_activation() -> str:
    """Jeton d'activation de compte à usage unique (EF-02b)."""
    return secrets.token_urlsafe(32)


def hacher_secret(valeur: str) -> str:
    return pwd_context.hash(valeur)


def verifier_secret(valeur: str, hash_stocke: str | None) -> bool:
    if not hash_stocke:
        return False
    return pwd_context.verify(valeur, hash_stocke)


def est_expire(expiration: datetime | None) -> bool:
    """Vrai si l'échéance est absente ou dépassée. Gère les datetimes naïfs venus de la base."""
    if expiration is None:
        return True
    if expiration.tzinfo is None:
        expiration = expiration.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) > expiration


def creer_token_acces(employe: Employe) -> str:
    expiration = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(employe.id_compte),
        "role": employe.role,
        "exp": expiration,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_employe(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Employe:
    erreur_auth = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Session invalide ou expirée",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        employe_id = payload.get("sub")
        if employe_id is None:
            raise erreur_auth
    except JWTError:
        raise erreur_auth

    employe = db.get(Employe, employe_id)
    if employe is None or not employe.statut:
        raise erreur_auth
    # Cloisonnement : suspendre une entreprise coupe immédiatement l'accès de ses employés
    if employe.entreprise_id is not None and employe.entreprise is not None \
            and not employe.entreprise.statut:
        raise erreur_auth

    return employe


def get_current_admin(employe: Employe = Depends(get_current_employe)) -> Employe:
    if employe.role != "ADMINISTRATEUR":
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs")
    return employe


def get_current_superadmin(employe: Employe = Depends(get_current_employe)) -> Employe:
    if employe.role != "SUPERADMIN":
        raise HTTPException(status_code=403, detail="Accès réservé au super-administrateur")
    return employe
