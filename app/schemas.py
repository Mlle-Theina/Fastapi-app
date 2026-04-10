from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS USER
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class UserBase(BaseModel):
    email: EmailStr
    nom: str
    prenom: Optional[str] = None
    avatar_url: Optional[str] = None
    role: Optional[str] = "developer"

class UserCreate(UserBase):
    password: str  # â† mot de passe en clair, sera hashÃ© dans le code

class UserUpdate(BaseModel):
    nom: Optional[str] = None
    prenom: Optional[str] = None
    avatar_url: Optional[str] = None
    role: Optional[str] = None
    est_actif: Optional[bool] = None

class UserResponse(UserBase):
    id: int
    date_inscription: Optional[datetime] = None
    derniere_connexion: Optional[datetime] = None
    est_actif: bool

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS PROJECT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class ProjectBase(BaseModel):
    nom: str
    description: Optional[str] = None
    statut: Optional[str] = "actif"
    couleur: Optional[str] = "#3B82F6"

class ProjectCreate(ProjectBase):
    pass  # â† owner_id sera rÃ©cupÃ©rÃ© depuis le token JWT

class ProjectUpdate(BaseModel):
    nom: Optional[str] = None
    description: Optional[str] = None
    statut: Optional[str] = None
    couleur: Optional[str] = None

class ProjectResponse(ProjectBase):
    id: int
    owner_id: int
    date_creation: Optional[datetime] = None
    date_modification: Optional[datetime] = None

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS PROJECT_MEMBER
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class ProjectMemberBase(BaseModel):
    role_projet: Optional[str] = "collaborateur"
    peut_valider: Optional[bool] = False
    peut_uploader: Optional[bool] = True
    statut_personnel: Optional[str] = "actif"
    est_favori: Optional[bool] = False

class ProjectMemberCreate(ProjectMemberBase):
    user_id: Optional[int] = None
    user_email: Optional[EmailStr] = None

class ProjectMemberUpdate(BaseModel):
    role_projet: Optional[str] = None
    peut_valider: Optional[bool] = None
    peut_uploader: Optional[bool] = None
    statut_personnel: Optional[str] = None
    est_favori: Optional[bool] = None

class ProjectMemberResponse(ProjectMemberBase):
    id: int
    project_id: int
    user_id: int
    date_ajout: Optional[datetime] = None
    user: Optional[UserResponse] = None

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS PHOTO
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class PhotoBase(BaseModel):
    titre: Optional[str] = None
    description: Optional[str] = None
    est_visible: Optional[bool] = True

class PhotoCreate(PhotoBase):
    pass  # â† le fichier sera gÃ©rÃ© sÃ©parÃ©ment via UploadFile

class PhotoUpdate(BaseModel):
    titre: Optional[str] = None
    description: Optional[str] = None
    est_visible: Optional[bool] = None

class PhotoResponse(PhotoBase):
    id: int
    fichier_path: str
    thumbnail_path: Optional[str] = None
    taille_fichier: Optional[int] = None
    largeur: Optional[int] = None
    hauteur: Optional[int] = None
    format: Optional[str] = None
    project_id: int
    uploaded_by: int
    date_upload: Optional[datetime] = None
    version: int
    photo_parent_id: Optional[int]
    nb_likes: int = 0
    nb_commentaires: int = 0

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS LIKE
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class LikeCreate(BaseModel):
    photo_id: int

class LikeResponse(BaseModel):
    id: int
    photo_id: int
    user_id: int
    date_like: Optional[datetime] = None

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS COMMENT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class CommentBase(BaseModel):
    contenu: str
    parent_comment_id: Optional[int] = None

class CommentCreate(CommentBase):
    pass

class CommentUpdate(BaseModel):
    contenu: str

class CommentResponse(CommentBase):
    id: int
    photo_id: int
    user_id: int
    date_creation: Optional[datetime] = None
    date_modification: Optional[datetime] = None
    est_modifie: bool = False
    est_supprime: bool = False
    user: Optional[UserResponse] = None

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS TIMELINE_EVENT
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class TimelineEventBase(BaseModel):
    type_evenement: str
    action_description: Optional[str] = None
    meta_data: Optional[dict] = None

class TimelineEventCreate(TimelineEventBase):
    photo_id: Optional[int] = None

class TimelineEventResponse(TimelineEventBase):
    id: int
    project_id: int
    photo_id: Optional[int] = None
    user_id: int
    date_evenement: Optional[datetime] = None
    user: Optional[UserResponse] = None

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS VALIDATION
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class ValidationBase(BaseModel):
    statut: Optional[str] = "en_attente"
    commentaire: Optional[str] = None
    priorite: Optional[str] = "normale"

class ValidationCreate(ValidationBase):
    photo_id: int
    validator_id: Optional[int] = None

class ValidationUpdate(BaseModel):
    statut: Optional[str] = None
    commentaire: Optional[str] = None
    priorite: Optional[str] = None
    date_validation: Optional[datetime] = None

class ValidationResponse(ValidationBase):
    id: int
    photo_id: int
    validator_id: int
    date_demande: Optional[datetime] = None
    date_validation: Optional[datetime] = None
    photo: Optional[PhotoResponse] = None
    validator: Optional[UserResponse] = None
    requester_id: Optional[int] = None
    requester_name: Optional[str] = None
    requester_role: Optional[str] = None

    class Config:
        from_attributes = True


class NotificationResponse(BaseModel):
    id: int
    type: Optional[str] = None
    project_id: int
    photo_id: Optional[int] = None
    photo_titre: Optional[str] = None
    statut: Optional[str] = None
    message: Optional[str] = None
    date_evenement: Optional[datetime] = None
    validator_name: Optional[str] = None
    requester_id: Optional[int] = None
    requester_name: Optional[str] = None

    class Config:
        from_attributes = True


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SCHEMAS AUTHENTIFICATION
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

