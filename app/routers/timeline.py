

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user

router = APIRouter(
    prefix="/timeline",
    tags=["Timeline"]
)


@router.get("/{project_id}", response_model=List[schemas.TimelineEventResponse])
def get_project_timeline(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Récupérer la timeline d'un projet"""
    
    # Vérifier que l'utilisateur est membre du projet
    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez ??tre membre du projet"
        )

    events = db.query(models.TimelineEvent).filter(
        models.TimelineEvent.project_id == project_id
    ).order_by(models.TimelineEvent.date_evenement.desc()).all()
    
    return events


@router.get("/{project_id}/approved-assets")
def get_project_approved_assets(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Recuperer les assets valides d'un projet (derniere validation approuvee par photo)."""

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez etre membre du projet"
        )

    approved_validations = db.query(models.Validation).join(
        models.Photo, models.Photo.id == models.Validation.photo_id
    ).filter(
        models.Photo.project_id == project_id,
        models.Validation.statut == "approuve"
    ).order_by(
        models.Validation.date_validation.desc(),
        models.Validation.date_demande.desc()
    ).all()

    assets_by_photo_id = {}
    for validation in approved_validations:
        photo = validation.photo
        if not photo or photo.id in assets_by_photo_id:
            continue

        validator = validation.validator
        validator_name = ""
        if validator:
            validator_name = f"{validator.prenom or ''} {validator.nom or ''}".strip()

        assets_by_photo_id[photo.id] = {
            "photo_id": photo.id,
            "photo_titre": photo.titre,
            "thumbnail_path": photo.thumbnail_path,
            "fichier_path": photo.fichier_path,
            "validated_at": validation.date_validation or validation.date_demande,
            "validator_id": validation.validator_id,
            "validator_name": validator_name or f"Utilisateur #{validation.validator_id}",
            "validation_comment": validation.commentaire
        }

    return list(assets_by_photo_id.values())
