from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List
import os
import shutil
from PIL import Image
from datetime import datetime
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user  ## Pour récuperer l'utilisateur connecté

router = APIRouter(
    prefix="/photos",
    tags=["Photos"]
)

# Répertoires de stockage
UPLOAD_DIR = "uploads/originals"
THUMBNAIL_DIR = "uploads/thumbnails"

# Créer les dossiers s'ils n'existent pas
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(THUMBNAIL_DIR, exist_ok=True)


# ─────────────────────────────────────────
# HELPER : Vérifier si l'utilisateur est membre du projet
# ─────────────────────────────────────────
def check_project_member(db: Session, project_id: int, user_id: int):
    """Vérifie que l'utilisateur est membre du projet"""
    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == user_id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'êtes pas membre de ce projet"
        )
    
    return member


# ─────────────────────────────────────────
# UPLOAD UNE PHOTO
# ─────────────────────────────────────────
@router.post("/", response_model=schemas.PhotoResponse, status_code=status.HTTP_201_CREATED)
async def upload_photo(
    project_id: int = Form(...),
    file: UploadFile = File(...),
    titre: str | None = Form(None),
    description: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Upload une photo dans un projet"""
    
    # Vérifier que l'utilisateur est membre et peut uploader
    member = check_project_member(db, project_id, current_user.id)
    
    if not member.peut_uploader:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'avez pas la permission d'uploader des photos"
        )
    
    # Vérifier le format du fichier
    allowed_formats = ["image/jpeg", "image/png", "image/webp"]
    if file.content_type not in allowed_formats:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Format non supporté. Utilisez JPG, PNG ou WebP"
        )
    
    # Générer un nom de fichier unique
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_extension = file.filename.split(".")[-1]
    filename = f"{current_user.id}_{timestamp}.{file_extension}"
    
    # Chemins complets
    file_path = os.path.join(UPLOAD_DIR, filename)
    thumbnail_path = os.path.join(THUMBNAIL_DIR, f"thumb_{filename}")
    
    # Sauvegarder le fichier original
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    # Créer la miniature avec Pillow
    try:
        img = Image.open(file_path)
        width, height = img.size
        
        # Créer thumbnail (max 300x300)
        img.thumbnail((300, 300))
        img.save(thumbnail_path)
        
        # Déterminer le format
        format_map = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
        photo_format = format_map.get(img.format, file_extension)
        
        # Taille du fichier
        file_size = os.path.getsize(file_path)
        
    except Exception as e:
        # Supprimer le fichier si erreur
        os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du traitement de l'image: {str(e)}"
        )
    
    # Créer l'entrée en base de données
    new_photo = models.Photo(
        titre=titre or file.filename,
        description=description,
        fichier_path=file_path,
        thumbnail_path=thumbnail_path,
        taille_fichier=file_size,
        largeur=width,
        hauteur=height,
        format=photo_format,
        project_id=project_id,
        uploaded_by=current_user.id
    )
    
    db.add(new_photo)
    db.commit()
    db.refresh(new_photo)
    
    # Créer un événement timeline
    timeline_event = models.TimelineEvent(
        project_id=project_id,
        photo_id=new_photo.id,
        user_id=current_user.id,
        type_evenement="upload",
        action_description=f"{current_user.nom} a uploadé une photo : {new_photo.titre}"
    )
    
    db.add(timeline_event)
    db.commit()
    
    return new_photo


# ─────────────────────────────────────────
# LISTER LES PHOTOS D'UN PROJET
# ─────────────────────────────────────────
@router.get("/project/{project_id}", response_model=List[schemas.PhotoResponse])
def get_project_photos(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Récupérer toutes les photos d'un projet"""
    
    # Vérifier que l'utilisateur est membre du projet
    check_project_member(db, project_id, current_user.id)
    
    # Récupérer les photos visibles du projet
    photos = db.query(models.Photo).filter(
        models.Photo.project_id == project_id,
        models.Photo.est_visible == True
    ).order_by(models.Photo.date_upload.desc()).all()
    
    return photos


# ─────────────────────────────────────────
# DÉTAILS D'UNE PHOTO
# ─────────────────────────────────────────
@router.get("/{photo_id}", response_model=schemas.PhotoResponse)
def get_photo(
    photo_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Récupérer les détails d'une photo"""
    
    photo = db.query(models.Photo).filter(models.Photo.id == photo_id).first()
    
    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )
    
    # Vérifier que l'utilisateur est membre du projet
    check_project_member(db, photo.project_id, current_user.id)
    
    return photo


# ─────────────────────────────────────────
# MODIFIER UNE PHOTO
# ─────────────────────────────────────────
@router.put("/{photo_id}", response_model=schemas.PhotoResponse)
def update_photo(
    photo_id: int,
    photo_update: schemas.PhotoUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Modifier les métadonnées d'une photo"""
    
    photo = db.query(models.Photo).filter(models.Photo.id == photo_id).first()
    
    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )
    
    # Vérifier que l'utilisateur est membre du projet
    check_project_member(db, photo.project_id, current_user.id)
    
    # Seul l'uploader peut modifier
    if photo.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seul l'auteur peut modifier cette photo"
        )
    
    # Mettre à jour les champs
    has_changes = False
    if photo_update.titre is not None:
        has_changes = has_changes or (photo.titre != photo_update.titre)
        photo.titre = photo_update.titre
    if photo_update.description is not None:
        has_changes = has_changes or (photo.description != photo_update.description)
        photo.description = photo_update.description
    if photo_update.est_visible is not None:
        has_changes = has_changes or (photo.est_visible != photo_update.est_visible)
        photo.est_visible = photo_update.est_visible
    
    db.commit()
    db.refresh(photo)

    if has_changes:
        timeline_event = models.TimelineEvent(
            project_id=photo.project_id,
            photo_id=photo.id,
            user_id=current_user.id,
            type_evenement="modification",
            action_description=f"{current_user.nom} a modifie la photo : {photo.titre}",
            meta_data={
                "photo_id": photo.id,
                "photo_titre": photo.titre
            }
        )
        db.add(timeline_event)
        db.commit()
    
    return photo


# ─────────────────────────────────────────
# SUPPRIMER UNE PHOTO
# ─────────────────────────────────────────
@router.delete("/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_photo(
    photo_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Supprimer une photo"""
    
    photo = db.query(models.Photo).filter(models.Photo.id == photo_id).first()
    
    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )
    
    # Vérifier que l'utilisateur est membre du projet
    member = check_project_member(db, photo.project_id, current_user.id)
    
    # Seul l'uploader ou le owner du projet peut supprimer
    project = db.query(models.Project).filter(models.Project.id == photo.project_id).first()
    
    if photo.uploaded_by != current_user.id and project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'avez pas la permission de supprimer cette photo"
        )
    
    photo_id_deleted = photo.id
    photo_title_deleted = photo.titre
    project_id = photo.project_id

    # Supprimer les fichiers physiques
    try:
        if os.path.exists(photo.fichier_path):
            os.remove(photo.fichier_path)
        if os.path.exists(photo.thumbnail_path):
            os.remove(photo.thumbnail_path)
    except Exception as e:
        print(f"Erreur lors de la suppression des fichiers : {e}")
    
    # Supprimer de la base de données
    db.delete(photo)
    db.commit()

    timeline_event = models.TimelineEvent(
        project_id=project_id,
        photo_id=None,
        user_id=current_user.id,
        type_evenement="suppression",
        action_description=f"{current_user.nom} a supprime la photo : {photo_title_deleted}",
        meta_data={
            "photo_id": photo_id_deleted,
            "photo_titre": photo_title_deleted
        }
    )
    db.add(timeline_event)
    db.commit()
    
    return None
