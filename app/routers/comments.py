from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user

router = APIRouter(
    prefix="/comments",
    tags=["Commentaires"]  
)


# -----------------------------------------
# HELPER: Verifier l'acces a la photo
# -----------------------------------------
def check_photo_access(db: Session, photo_id: int, user_id: int) -> models.Photo:
    """Verifie que la photo existe et que l'utilisateur est membre du projet."""
    photo = db.query(models.Photo).filter(models.Photo.id == photo_id).first()

    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == user_id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez etre membre du projet"
        )

    return photo


# -----------------------------------------
# CREER UN COMMENTAIRE
# -----------------------------------------
@router.post("/photo/{photo_id}", response_model=schemas.CommentResponse, status_code=status.HTTP_201_CREATED)
def create_comment(
    photo_id: int,
    comment_data: schemas.CommentCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Ajouter un commentaire sur une photo."""
    photo = check_photo_access(db, photo_id, current_user.id)

    contenu = comment_data.contenu.strip()
    if not contenu:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le commentaire ne peut pas etre vide"
        )

    if comment_data.parent_comment_id is not None:
        parent_comment = db.query(models.Comment).filter(
            models.Comment.id == comment_data.parent_comment_id,
            models.Comment.photo_id == photo_id,
            models.Comment.est_supprime == False
        ).first()

        if not parent_comment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Commentaire parent introuvable"
            )

    new_comment = models.Comment(
        photo_id=photo_id,
        user_id=current_user.id,
        contenu=contenu,
        parent_comment_id=comment_data.parent_comment_id
    )

    db.add(new_comment)
    photo.nb_commentaires += 1

    timeline_event = models.TimelineEvent(
        project_id=photo.project_id,
        photo_id=photo.id,
        user_id=current_user.id,
        type_evenement="commentaire",
        action_description=f"{current_user.nom} a commente la photo : {photo.titre}"
    )

    db.add(timeline_event)
    db.commit()
    db.refresh(new_comment)

    return new_comment


# -----------------------------------------
# LISTER LES COMMENTAIRES D'UNE PHOTO
# -----------------------------------------
@router.get("/photo/{photo_id}", response_model=list[schemas.CommentResponse])
def get_photo_comments(
    photo_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Recuperer tous les commentaires actifs d'une photo."""
    check_photo_access(db, photo_id, current_user.id)

    comments = db.query(models.Comment).filter(
        models.Comment.photo_id == photo_id,
        models.Comment.est_supprime == False
    ).order_by(models.Comment.date_creation.asc()).all()

    return comments


# -----------------------------------------
# MODIFIER UN COMMENTAIRE
# -----------------------------------------
@router.put("/{comment_id}", response_model=schemas.CommentResponse)
def update_comment(
    comment_id: int,
    comment_data: schemas.CommentUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Modifier son propre commentaire."""
    comment = db.query(models.Comment).filter(
        models.Comment.id == comment_id,
        models.Comment.est_supprime == False
    ).first()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commentaire introuvable"
        )

    check_photo_access(db, comment.photo_id, current_user.id)

    if comment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous ne pouvez modifier que vos propres commentaires"
        )

    contenu = comment_data.contenu.strip()
    if not contenu:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le commentaire ne peut pas etre vide"
        )

    comment.contenu = contenu
    comment.est_modifie = True
    comment.date_modification = datetime.utcnow()

    db.commit()
    db.refresh(comment)

    return comment


# -----------------------------------------
# SUPPRIMER UN COMMENTAIRE
# -----------------------------------------
@router.delete("/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Supprimer un commentaire (auteur ou owner du projet)."""
    comment = db.query(models.Comment).filter(
        models.Comment.id == comment_id,
        models.Comment.est_supprime == False
    ).first()

    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Commentaire introuvable"
        )

    photo = check_photo_access(db, comment.photo_id, current_user.id)
    project = db.query(models.Project).filter(models.Project.id == photo.project_id).first()

    if comment.user_id != current_user.id and project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'avez pas la permission de supprimer ce commentaire"
        )

    comment.est_supprime = True
    comment.contenu = "[commentaire supprime]"

    if photo.nb_commentaires > 0:
        photo.nb_commentaires -= 1

    db.commit()

    return None
