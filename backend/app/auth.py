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

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def hash_password(mot_de_passe: str) -> str:
    return pwd_context.hash(mot_de_passe)


def verifier_mot_de_passe(mot_de_passe: str, hash_stocke: str) -> bool:
    return pwd_context.verify(mot_de_passe, hash_stocke)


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

    return employe


def get_current_admin(employe: Employe = Depends(get_current_employe)) -> Employe:
    if employe.role != "ADMINISTRATEUR":
        raise HTTPException(status_code=403, detail="Accès réservé aux administrateurs")
    return employe
