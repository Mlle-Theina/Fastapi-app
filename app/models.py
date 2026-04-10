

from sqlalchemy import (
    Column, Integer, BigInteger, String, Boolean,
    DateTime, Text, ForeignKey, UniqueConstraint, JSON, CheckConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base

# ─────────────────────────────────────────
# 1. MODÈLE USER
# ─────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id                 = Column(Integer, primary_key=True, index=True)
    email              = Column(String(255), unique=True, nullable=False, index=True)
    password_hash      = Column(String(255), nullable=False)
    nom                = Column(String(100), nullable=False)
    prenom             = Column(String(100))
    avatar_url         = Column(String(500))
    role               = Column(String(50))
    date_inscription   = Column(DateTime, server_default=func.now())
    derniere_connexion = Column(DateTime)
    est_actif          = Column(Boolean, default=True)

    __table_args__ = (
        CheckConstraint(
            "role IN ('admin','chef de projet','designer','client', 'developer', 'developpeur_backend', 'developpeur_frontend', 'testeur')",
            name="check_user_role"
        ),
    )

    # Relations
    projets_possedes = relationship("Project", back_populates="owner")
    membres_projets  = relationship("ProjectMember", back_populates="user")
    photos_uploadees = relationship("Photo", back_populates="uploader")
    likes            = relationship("Like", back_populates="user")
    commentaires     = relationship("Comment", back_populates="user")
    validations      = relationship("Validation", back_populates="validator")
    evenements       = relationship("TimelineEvent", back_populates="user")


# ─────────────────────────────────────────
# 2. MODÈLE PROJECT
# ─────────────────────────────────────────
class Project(Base):
    __tablename__ = "projects"

    id                = Column(Integer, primary_key=True, index=True)
    nom               = Column(String(200), nullable=False)
    description       = Column(Text)
    date_creation     = Column(DateTime, server_default=func.now())
    date_modification = Column(DateTime, server_default=func.now())
    owner_id          = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    statut            = Column(String(50), default="actif")
    couleur           = Column(String(7))

    __table_args__ = (
        CheckConstraint(
            "statut IN ('actif','archive','en_pause')",
            name="check_project_statut"
        ),
    )

    # Relations
    owner    = relationship("User", back_populates="projets_possedes")
    membres  = relationship("ProjectMember", back_populates="project")
    photos   = relationship("Photo", back_populates="project")
    timeline = relationship("TimelineEvent", back_populates="project")


# ─────────────────────────────────────────
# 3. MODÈLE PROJECT_MEMBER
# ─────────────────────────────────────────
class ProjectMember(Base):
    __tablename__ = "project_members"

    id               = Column(Integer, primary_key=True, index=True)
    project_id       = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id          = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role_projet      = Column(String(50), default="collaborateur")
    date_ajout       = Column(DateTime, server_default=func.now())
    peut_valider     = Column(Boolean, default=False)
    peut_uploader    = Column(Boolean, default=True)
    statut_personnel = Column(String(50), default="actif")
    est_favori       = Column(Boolean, default=False)

    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="unique_project_member"),
    )

    # Relations
    project = relationship("Project", back_populates="membres")
    user    = relationship("User", back_populates="membres_projets")


# ───────────────
# 4. MODÈLE PHOTO
# ───────────────
class Photo(Base):
    __tablename__ = "photos"

    id              = Column(Integer, primary_key=True, index=True)
    titre           = Column(String(200))
    description     = Column(Text)
    fichier_path    = Column(String(500), nullable=False)
    thumbnail_path  = Column(String(500))
    taille_fichier  = Column(BigInteger)
    largeur         = Column(Integer)
    hauteur         = Column(Integer)
    format          = Column(String(10))
    project_id      = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    uploaded_by     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date_upload     = Column(DateTime, server_default=func.now())
    est_visible     = Column(Boolean, default=True)
    nb_likes        = Column(Integer, default=0)
    nb_commentaires = Column(Integer, default=0)
    version = Column(Integer, default=1)
    photo_parent_id = Column(Integer, ForeignKey("photos.id", ondelete="CASCADE"), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "format IN ('jpg','png','webp')",
            name="check_photo_format"
        ),
    )

    # Relations
    project      = relationship("Project", back_populates="photos")
    uploader     = relationship("User", back_populates="photos_uploadees")

    # auto-référence pour versioning
    versions = relationship("Photo", 
                           back_populates="photo_parente",
                           cascade="all, delete-orphan")
    photo_parente = relationship("Photo", remote_side=[id], back_populates="versions")
                           
    likes        = relationship("Like", back_populates="photo")
    commentaires = relationship("Comment", back_populates="photo")
    validations  = relationship("Validation", back_populates="photo")
    timeline     = relationship("TimelineEvent", back_populates="photo")


# ─────────────────────────────────────────
# 5. MODÈLE LIKE
# ─────────────────────────────────────────
class Like(Base):
    __tablename__ = "likes"

    id        = Column(Integer, primary_key=True, index=True)
    photo_id  = Column(Integer, ForeignKey("photos.id", ondelete="CASCADE"), nullable=False)
    user_id   = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date_like = Column(DateTime, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("photo_id", "user_id", name="unique_like"),
    )

    # Relations
    photo = relationship("Photo", back_populates="likes")
    user  = relationship("User", back_populates="likes")


# ─────────────────────────────────────────
# 6. MODÈLE COMMENT
# ─────────────────────────────────────────
class Comment(Base):
    __tablename__ = "comments"

    id                = Column(Integer, primary_key=True, index=True)
    photo_id          = Column(Integer, ForeignKey("photos.id", ondelete="CASCADE"), nullable=False)
    user_id           = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    contenu           = Column(Text, nullable=False)
    date_creation     = Column(DateTime, server_default=func.now())
    date_modification = Column(DateTime)
    parent_comment_id = Column(Integer, ForeignKey("comments.id", ondelete="CASCADE"), nullable=True)
    est_modifie       = Column(Boolean, default=False)
    est_supprime      = Column(Boolean, default=False)

    # Relations
    photo    = relationship("Photo", back_populates="commentaires")
    user     = relationship("User", back_populates="commentaires")
    reponses = relationship("Comment", backref="parent", remote_side=[id])


# ─────────────────────────────────────────
# 7. MODÈLE TIMELINE_EVENT
# ─────────────────────────────────────────
class TimelineEvent(Base):
    __tablename__ = "timeline_events"

    id                 = Column(Integer, primary_key=True, index=True)
    project_id         = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    photo_id           = Column(Integer, ForeignKey("photos.id", ondelete="SET NULL"), nullable=True)
    user_id            = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type_evenement     = Column(String(50), nullable=False)
    action_description = Column(Text)
    meta_data          = Column(JSON)
    date_evenement     = Column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "type_evenement IN ('upload','validation','commentaire','like','modification','suppression')",
            name="check_type_evenement"
        ),
    )

    # Relations
    project = relationship("Project", back_populates="timeline")
    photo   = relationship("Photo", back_populates="timeline")
    user    = relationship("User", back_populates="evenements")


# ─────────────────────────────────────────
# 8. MODÈLE VALIDATION
# ─────────────────────────────────────────
class Validation(Base):
    __tablename__ = "validations"

    id              = Column(Integer, primary_key=True, index=True)
    photo_id        = Column(Integer, ForeignKey("photos.id", ondelete="CASCADE"), nullable=False)
    validator_id    = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    statut          = Column(String(50), default="en_attente")
    commentaire     = Column(Text)
    date_demande    = Column(DateTime, server_default=func.now())
    date_validation = Column(DateTime)
    priorite        = Column(String(20), default="normale")

    __table_args__ = (
        CheckConstraint(
            "statut IN ('en_attente','approuve','rejete','revisions_demandees')",
            name="check_validation_statut"
        ),
        CheckConstraint(
            "priorite IN ('basse','normale','haute')",
            name="check_validation_priorite"
        ),
    )

    # Relations
    photo     = relationship("Photo", back_populates="validations")
    validator = relationship("User", back_populates="validations")