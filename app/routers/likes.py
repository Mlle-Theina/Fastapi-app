from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user

router = APIRouter(
    prefix="/likes",
    tags=["Likes"]
)


# ─────────────────────────────────────────
# LIKER UNE PHOTO
# ─────────────────────────────────────────
@router.post("/", response_model=schemas.LikeResponse, status_code=status.HTTP_201_CREATED)
def like_photo(
    like_data: schemas.LikeCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Liker une photo"""
    
    # Vérifier que la photo existe
    photo = db.query(models.Photo).filter(
        models.Photo.id == like_data.photo_id
    ).first()
    
    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )
    
    # Vérifier que l'utilisateur est membre du projet
    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez être membre du projet pour liker"
        )
    
    # Vérifier si déjà liké
    existing_like = db.query(models.Like).filter(
        models.Like.photo_id == like_data.photo_id,
        models.Like.user_id == current_user.id
    ).first()
    
    if existing_like:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vous avez déjà liké cette photo"
        )
    
    # Créer le like
    new_like = models.Like(
        photo_id=like_data.photo_id,
        user_id=current_user.id
    )
    
    db.add(new_like)
    
    # Incrémenter le compteur de likes
    photo.nb_likes += 1
    
    # Créer un événement timeline
    timeline_event = models.TimelineEvent(
        project_id=photo.project_id,
        photo_id=photo.id,
        user_id=current_user.id,
        type_evenement="like",
        action_description=f"{current_user.nom} a liké la photo : {photo.titre}"
    )
    
    db.add(timeline_event)
    db.commit()
    db.refresh(new_like)
    
    return new_like


# ─────────────────────────────────────────
# UNLIKER UNE PHOTO
# ─────────────────────────────────────────
@router.delete("/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def unlike_photo(
    photo_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Retirer son like d'une photo"""
    
    # Vérifier que la photo existe
    photo = db.query(models.Photo).filter(
        models.Photo.id == photo_id
    ).first()
    
    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )
    
    # Chercher le like
    like = db.query(models.Like).filter(
        models.Like.photo_id == photo_id,
        models.Like.user_id == current_user.id
    ).first()
    
    if not like:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vous n'avez pas liké cette photo"
        )
    
    # Supprimer le like
    db.delete(like)
    
    # Décrémenter le compteur de likes
    if photo.nb_likes > 0:
        photo.nb_likes -= 1
    
    db.commit()
    
    return None


# ─────────────────────────────────────────
# LISTER LES LIKES D'UNE PHOTO
# ─────────────────────────────────────────
@router.get("/photo/{photo_id}", response_model=list[schemas.LikeResponse])
def get_photo_likes(
    photo_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Récupérer tous les likes d'une photo"""
    
    # Vérifier que la photo existe
    photo = db.query(models.Photo).filter(
        models.Photo.id == photo_id
    ).first()
    
    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )
    
    # Vérifier que l'utilisateur est membre du projet
    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez être membre du projet"
        )
    
    # Récupérer les likes
    likes = db.query(models.Like).filter(
        models.Like.photo_id == photo_id
    ).all()
    
    return likes