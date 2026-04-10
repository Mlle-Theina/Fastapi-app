

from datetime import datetime, timedelta  # Gérer l'expiration des tokens
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer # Indique comment récuperer le token dans la requête
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from dotenv import load_dotenv
import os

load_dotenv()

# ─────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────
SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM  = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))

# Configuration du hashage de mot de passe
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Indique à FastAPI où trouver le token dans les requêtes
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ─────────────────────────────────────────
# FONCTIONS MOT DE PASSE
# ─────────────────────────────────────────

def hash_password(password: str) -> str:
    """Transforme un mot de passe en clair en hash sécurisé"""
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie qu'un mot de passe correspond à son hash"""
    return pwd_context.verify(plain_password, hashed_password)


# ─────────────────────────────────────────
# FONCTIONS TOKEN JWT
# ─────────────────────────────────────────

# Pour génerer un JWT avec une date d’expiration

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Génère un token JWT"""
    to_encode = data.copy()

    # Définir la durée d'expiration
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire})

    # Encoder le token
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> Optional[str]:
    """Vérifie un token JWT et retourne l'email de l'utilisateur"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            return None
        return email
    except JWTError:
        return None


# ─────────────────────────────────────────
# FONCTIONS UTILISATEUR
# ─────────────────────────────────────────

def get_user_by_email(db: Session, email: str):
    """Récupère un utilisateur par son email"""
    return db.query(models.User).filter(models.User.email == email).first()

def authenticate_user(db: Session, email: str, password: str):
    """Vérifie les credentials d'un utilisateur"""
    user = get_user_by_email(db, email)

    if not user:
        return None
    if not verify_password(password, user.password_hash):
        return None
    if not user.est_actif:
        return None

    return user


# ─────────────────────────────────────────
# DÉPENDANCE : UTILISATEUR CONNECTÉ
# ─────────────────────────────────────────

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    """Récupère l'utilisateur connecté depuis le token JWT"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalide ou expiré",
        headers={"WWW-Authenticate": "Bearer"},
    )

    email = verify_token(token)
    if email is None:
        raise credentials_exception

    user = get_user_by_email(db, email)
    if user is None:
        raise credentials_exception

    return user

def get_current_active_user(
    current_user: models.User = Depends(get_current_user)
):
    """Vérifie que l'utilisateur connecté est actif"""
    if not current_user.est_actif:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Utilisateur inactif"
        )
    return current_user

def require_admin(
    current_user: models.User = Depends(get_current_active_user)
):
    """Vérifie que l'utilisateur est admin"""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès réservé aux administrateurs"
        )
    return current_user