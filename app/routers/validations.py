from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user

router = APIRouter(
    prefix="/validations",
    tags=["Validations"]
)


def _attach_requester_info(db: Session, validation: models.Validation):
    requester_id = None
    requester_name = None
    requester_role = None

    events = db.query(models.TimelineEvent).filter(
        models.TimelineEvent.type_evenement == "validation",
        models.TimelineEvent.photo_id == validation.photo_id
    ).order_by(models.TimelineEvent.date_evenement.desc()).all()

    for event in events:
        meta = event.meta_data if isinstance(event.meta_data, dict) else {}
        if meta.get("validation_id") == validation.id and meta.get("validation_status") == "en_attente":
            requester_id = meta.get("requester_id") or event.user_id
            requester_name = meta.get("requester_name")
            requester_role = meta.get("requester_role")
            break

    if requester_id and not requester_role:
        photo = validation.photo or db.query(models.Photo).filter(models.Photo.id == validation.photo_id).first()
        if photo:
            member = db.query(models.ProjectMember).filter(
                models.ProjectMember.project_id == photo.project_id,
                models.ProjectMember.user_id == requester_id
            ).first()
            if member:
                requester_role = member.role_projet

    requester_user = None
    if requester_id:
        requester_user = db.query(models.User).filter(models.User.id == requester_id).first()

    if requester_id and not requester_name and requester_user:
        requester_name = f"{requester_user.prenom or ''} {requester_user.nom or ''}".strip()

    if requester_user and (not requester_role or requester_role == "collaborateur"):
        requester_role = requester_user.role or requester_role

    setattr(validation, "requester_id", requester_id)
    setattr(validation, "requester_name", requester_name)
    setattr(validation, "requester_role", requester_role)


@router.post("/", response_model=schemas.ValidationResponse, status_code=status.HTTP_201_CREATED)
def create_validation(
    validation_data: schemas.ValidationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Demander une validation pour une photo"""

    photo = db.query(models.Photo).filter(
        models.Photo.id == validation_data.photo_id
    ).first()

    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez etre membre du projet"
        )

    project_members = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id
    ).all()

    primary_validators = [
        m for m in project_members
        if (m.role_projet or "").lower() in {"client", "manager"} and m.peut_valider
    ]

    target_member = None
    if validation_data.validator_id is not None:
        target_member = next(
            (m for m in project_members if m.user_id == validation_data.validator_id),
            None
        )
        if not target_member:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Validateur introuvable dans ce projet"
            )
        if not target_member.peut_valider:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le membre selectionne ne peut pas valider"
            )
        if primary_validators and target_member.user_id not in [m.user_id for m in primary_validators]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="La premiere validation doit etre assignee a un client ou chef de projet"
            )
    else:
        if primary_validators:
            target_member = primary_validators[0]
        else:
            default_validators = [m for m in project_members if m.peut_valider]
            if not default_validators:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Aucun membre validateur disponible"
                )
            target_member = default_validators[0]

    target_validator_id = target_member.user_id

    existing = db.query(models.Validation).filter(
        models.Validation.photo_id == validation_data.photo_id,
        models.Validation.validator_id == target_validator_id,
        models.Validation.statut == "en_attente"
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vous avez deja une demande de validation en attente pour cette photo"
        )

    new_validation = models.Validation(
        photo_id=validation_data.photo_id,
        validator_id=target_validator_id,
        statut=validation_data.statut,
        commentaire=validation_data.commentaire,
        priorite=validation_data.priorite
    )

    db.add(new_validation)
    db.flush()

    requester_name = f"{current_user.prenom or ''} {current_user.nom or ''}".strip() or f"Utilisateur #{current_user.id}"

    timeline_event = models.TimelineEvent(
        project_id=photo.project_id,
        photo_id=photo.id,
        user_id=current_user.id,
        type_evenement="validation",
        action_description=f"{current_user.nom} a demande une validation pour : {photo.titre}",
        meta_data={
            "photo_id": photo.id,
            "photo_titre": photo.titre,
            "validation_id": new_validation.id,
            "validation_status": "en_attente",
            "validator_id": target_validator_id,
            "requester_id": current_user.id,
            "requester_name": requester_name,
            "requester_role": member.role_projet
        }
    )

    db.add(timeline_event)
    db.commit()
    db.refresh(new_validation)
    _attach_requester_info(db, new_validation)

    return new_validation


@router.get("/photo/{photo_id}", response_model=List[schemas.ValidationResponse])
def get_photo_validations(
    photo_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Recuperer toutes les validations d'une photo"""

    photo = db.query(models.Photo).filter(
        models.Photo.id == photo_id
    ).first()

    if not photo:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Photo introuvable"
        )

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous devez etre membre du projet"
        )

    validations = db.query(models.Validation).filter(
        models.Validation.photo_id == photo_id
    ).order_by(models.Validation.date_demande.desc()).all()

    for validation in validations:
        _attach_requester_info(db, validation)

    return validations


@router.get("/pending", response_model=List[schemas.ValidationResponse])
def get_my_pending_validations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Recuperer toutes mes validations en attente"""

    validations = db.query(models.Validation).filter(
        models.Validation.validator_id == current_user.id,
        models.Validation.statut == "en_attente"
    ).order_by(
        models.Validation.priorite.desc(),
        models.Validation.date_demande.asc()
    ).all()

    for validation in validations:
        _attach_requester_info(db, validation)

    return validations


@router.get("/assigned", response_model=List[schemas.ValidationResponse])
def get_my_assigned_validations(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Recuperer toutes mes validations (tous statuts)"""

    validations = db.query(models.Validation).filter(
        models.Validation.validator_id == current_user.id
    ).order_by(
        models.Validation.date_demande.desc()
    ).all()

    for validation in validations:
        _attach_requester_info(db, validation)

    return validations


@router.get("/notifications", response_model=List[schemas.NotificationResponse])
def get_my_validation_notifications(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Recuperer les notifications de decisions de validation pour le demandeur"""

    events = db.query(models.TimelineEvent).filter(
        models.TimelineEvent.type_evenement == "validation"
    ).order_by(models.TimelineEvent.date_evenement.desc()).limit(300).all()

    notifications = []
    for event in events:
        meta = event.meta_data if isinstance(event.meta_data, dict) else {}
        status = meta.get("validation_status")
        if not status:
            continue

        requester_id = meta.get("requester_id")
        validator_id = meta.get("validator_id")

        if not requester_id or not validator_id:
            if meta.get("validation_id"):
                validation = db.query(models.Validation).filter(
                    models.Validation.id == meta.get("validation_id")
                ).first()
                if validation:
                    _attach_requester_info(db, validation)
                    if not requester_id:
                        requester_id = getattr(validation, "requester_id", None)
                        meta["requester_id"] = requester_id
                        meta["requester_name"] = getattr(validation, "requester_name", None)
                    if not validator_id:
                        validator_id = validation.validator_id
                        meta["validator_id"] = validator_id

        photo_titre = meta.get("photo_titre")
        if not photo_titre and event.photo:
            photo_titre = event.photo.titre

        validator_user = event.user
        validator_name = ""
        if validator_user:
            validator_name = f"{validator_user.prenom or ''} {validator_user.nom or ''}".strip()
        if not validator_name:
            validator_name = f"Utilisateur #{event.user_id}"

        requester_name = meta.get("requester_name")

        # Notification au validateur quand une demande arrive
        if status == "en_attente" and validator_id == current_user.id:
            notifications.append({
                "id": event.id,
                "type": "request",
                "project_id": event.project_id,
                "photo_id": event.photo_id,
                "photo_titre": photo_titre,
                "statut": status,
                "message": event.action_description,
                "date_evenement": event.date_evenement,
                "validator_name": validator_name,
                "requester_id": requester_id,
                "requester_name": requester_name
            })
            continue

        # Notification au demandeur quand une decision est rendue
        if status != "en_attente" and requester_id == current_user.id:
            notifications.append({
                "id": event.id,
                "type": "decision",
                "project_id": event.project_id,
                "photo_id": event.photo_id,
                "photo_titre": photo_titre,
                "statut": status,
                "message": event.action_description,
                "date_evenement": event.date_evenement,
                "validator_name": validator_name,
                "requester_id": requester_id,
                "requester_name": requester_name
            })

    return notifications


@router.delete("/notifications/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notification(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Supprimer une notification pour l'utilisateur courant"""

    event = db.query(models.TimelineEvent).filter(
        models.TimelineEvent.id == event_id,
        models.TimelineEvent.type_evenement == "validation"
    ).first()

    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification introuvable"
        )

    meta = event.meta_data if isinstance(event.meta_data, dict) else {}
    status = meta.get("validation_status")
    if not status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Notification invalide"
        )

    requester_id = meta.get("requester_id")
    validator_id = meta.get("validator_id")
    if (requester_id is None or validator_id is None) and meta.get("validation_id"):
        validation = db.query(models.Validation).filter(
            models.Validation.id == meta.get("validation_id")
        ).first()
        if validation:
            _attach_requester_info(db, validation)
            requester_id = requester_id or getattr(validation, "requester_id", None)
            validator_id = validator_id or validation.validator_id

    allowed = False
    if status == "en_attente" and validator_id == current_user.id:
        allowed = True
    if status != "en_attente" and requester_id == current_user.id:
        allowed = True

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous ne pouvez pas supprimer cette notification"
        )

    db.delete(event)
    db.commit()
    return None


@router.delete("/notifications", status_code=status.HTTP_204_NO_CONTENT)
def clear_notifications(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Supprimer toutes les notifications de l'utilisateur courant"""

    events = db.query(models.TimelineEvent).filter(
        models.TimelineEvent.type_evenement == "validation"
    ).all()

    to_delete = []
    for event in events:
        meta = event.meta_data if isinstance(event.meta_data, dict) else {}
        status = meta.get("validation_status")
        if not status:
            continue

        requester_id = meta.get("requester_id")
        validator_id = meta.get("validator_id")
        if (requester_id is None or validator_id is None) and meta.get("validation_id"):
            validation = db.query(models.Validation).filter(
                models.Validation.id == meta.get("validation_id")
            ).first()
            if validation:
                _attach_requester_info(db, validation)
                requester_id = requester_id or getattr(validation, "requester_id", None)
                validator_id = validator_id or validation.validator_id

        if status == "en_attente" and validator_id == current_user.id:
            to_delete.append(event)
        if status != "en_attente" and requester_id == current_user.id:
            to_delete.append(event)

    for event in to_delete:
        db.delete(event)

    db.commit()
    return None


@router.put("/{validation_id}", response_model=schemas.ValidationResponse)
def update_validation(
    validation_id: int,
    validation_update: schemas.ValidationUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Mettre a jour le statut d'une validation"""

    validation = db.query(models.Validation).filter(
        models.Validation.id == validation_id
    ).first()

    if not validation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Validation introuvable"
        )

    photo = db.query(models.Photo).filter(
        models.Photo.id == validation.photo_id
    ).first()

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()

    if not member or not member.peut_valider:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'avez pas la permission de valider"
        )

    if validation_update.statut is not None:
        validation.statut = validation_update.statut
        validation.date_validation = datetime.utcnow()

    if validation_update.commentaire is not None:
        validation.commentaire = validation_update.commentaire

    if validation_update.priorite is not None:
        validation.priorite = validation_update.priorite

    db.commit()
    db.refresh(validation)
    _attach_requester_info(db, validation)

    if validation_update.statut:
        status_labels = {
            "approuve": "approuve",
            "rejete": "rejete",
            "revisions_demandees": "demande des revisions",
            "en_attente": "remis en attente"
        }
        action = status_labels.get(validation.statut, validation.statut)
        timeline_event = models.TimelineEvent(
            project_id=photo.project_id,
            photo_id=photo.id,
            user_id=current_user.id,
            type_evenement="validation",
            action_description=f"{current_user.nom} a {action} la photo : {photo.titre}",
            meta_data={
                "photo_id": photo.id,
                "photo_titre": photo.titre,
                "validation_status": validation.statut,
                "validation_id": validation.id,
                "requester_id": getattr(validation, "requester_id", None),
                "requester_name": getattr(validation, "requester_name", None)
            }
        )
        db.add(timeline_event)
        db.commit()

    return validation


@router.delete("/{validation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_validation(
    validation_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Supprimer une demande de validation"""

    validation = db.query(models.Validation).filter(
        models.Validation.id == validation_id
    ).first()

    if not validation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Validation introuvable"
        )

    photo = db.query(models.Photo).filter(
        models.Photo.id == validation.photo_id
    ).first()

    project = db.query(models.Project).filter(
        models.Project.id == photo.project_id
    ).first()

    if validation.validator_id != current_user.id and project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous ne pouvez supprimer que vos propres demandes"
        )

    db.delete(validation)
    db.commit()

    return None
