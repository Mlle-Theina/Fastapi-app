from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app import models, schemas
from app.auth import get_current_active_user

router = APIRouter(
    prefix="/projects",
    tags=["Projets"]
)

def _get_project_or_404(db: Session, project_id: int) -> models.Project:
    project = db.query(models.Project).filter(
        models.Project.id == project_id
    ).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projet introuvable"
        )
    return project

def _ensure_owner(project: models.Project, current_user: models.User):
    if project.owner_id == current_user.id:
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Seul le proprietaire du projet peut effectuer cette action"
    )


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# CRÃ‰ER UN PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.post("/", response_model=schemas.ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    project: schemas.ProjectCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """CrÃ©er un nouveau projet"""
    
    # CrÃ©er le projet
    new_project = models.Project(
        nom=project.nom,
        description=project.description,
        statut=project.statut,
        couleur=project.couleur,
        owner_id=current_user.id
    )
    
    db.add(new_project)
    db.commit()
    db.refresh(new_project)
    
    # Ajouter automatiquement le crÃ©ateur comme membre
    member = models.ProjectMember(
        project_id=new_project.id,
        user_id=current_user.id,
        role_projet="owner",
        peut_valider=True,
        peut_uploader=True
    )
    
    db.add(member)
    db.commit()
    
    return new_project


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# LISTER MES PROJETS
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.get("/", response_model=List[schemas.ProjectResponse])
def get_my_projects(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """RÃ©cupÃ©rer tous les projets dont je suis membre"""
    
    # RÃ©cupÃ©rer les IDs des projets dont l'utilisateur est membre
    member_projects = db.query(models.ProjectMember).filter(
        models.ProjectMember.user_id == current_user.id
    ).all()
    
    project_ids = [m.project_id for m in member_projects]
    
    # RÃ©cupÃ©rer les projets
    projects = db.query(models.Project).filter(
        models.Project.id.in_(project_ids)
    ).all()
    
    return projects


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# DÃ‰TAILS D'UN PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.get("/{project_id}", response_model=schemas.ProjectResponse)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """RÃ©cupÃ©rer les dÃ©tails d'un projet"""
    
    # VÃ©rifier que l'utilisateur est membre du projet
    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()
    
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'Ãªtes pas membre de ce projet"
        )
    
    project = db.query(models.Project).filter(
        models.Project.id == project_id
    ).first()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projet introuvable"
        )
    
    return project


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# MODIFIER UN PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.put("/{project_id}", response_model=schemas.ProjectResponse)
def update_project(
    project_id: int,
    project_update: schemas.ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Modifier un projet (rÃ©servÃ© au propriÃ©taire)"""
    
    # RÃ©cupÃ©rer le projet
    project = _get_project_or_404(db, project_id)

    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seul le proprietaire peut modifier le projet"
        )
    
    # Mettre Ã  jour les champs
    old_status = project.statut
    if project_update.nom is not None:
        project.nom = project_update.nom
    if project_update.description is not None:
        project.description = project_update.description
    if project_update.statut is not None:
        project.statut = project_update.statut
    if project_update.couleur is not None:
        project.couleur = project_update.couleur

    status_changed = project_update.statut is not None and old_status != project.statut
    if status_changed:
        timeline_event = models.TimelineEvent(
            project_id=project.id,
            user_id=current_user.id,
            type_evenement="modification",
            action_description=f"Statut du projet modifie: {old_status} -> {project.statut}",
            meta_data={"from": old_status, "to": project.statut}
        )
        db.add(timeline_event)

    db.commit()
    db.refresh(project)
    
    return project


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# SUPPRIMER UN PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Supprimer un projet (rÃ©servÃ© au propriÃ©taire)"""
    
    # RÃ©cupÃ©rer le projet
    project = _get_project_or_404(db, project_id)

    _ensure_owner(project, current_user)
    
    db.delete(project)
    db.commit()
    
    return None


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# AJOUTER UN MEMBRE AU PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.post("/{project_id}/members", response_model=schemas.ProjectMemberResponse)
def add_project_member(
    project_id: int,
    member_data: schemas.ProjectMemberCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Ajouter un membre Ã  un projet"""
    
    # VÃ©rifier que le projet existe
    project = db.query(models.Project).filter(
        models.Project.id == project_id
    ).first()
    
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Projet introuvable"
        )
    
    # VÃ©rifier que l'utilisateur est propriÃ©taire
    if project.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seul le propriÃ©taire peut ajouter des membres"
        )
    
    # Resoudre l'utilisateur a ajouter (id ou email)
    user_to_add = None
    if member_data.user_id:
        user_to_add = db.query(models.User).filter(
            models.User.id == member_data.user_id
        ).first()
    elif member_data.user_email:
        email = member_data.user_email.strip().lower()
        user_to_add = db.query(models.User).filter(
            models.User.email == email
        ).first()
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Fournissez user_email (ou user_id)."
        )

    if not user_to_add:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur introuvable"
        )

    # Normaliser et valider le role projet
    requested_role = (member_data.role_projet or "collaborateur").strip().lower()
    role_aliases = {
        "developpeur": "developer"
    }
    normalized_role = role_aliases.get(requested_role, requested_role)
    allowed_roles = {"admin", "manager", "developer", "designer", "client", "collaborateur", "valideur", "observateur", "owner"}
    if normalized_role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Role projet invalide"
        )

    # Verifier qu'il n'est pas deja membre
    existing = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == user_to_add.id
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cet utilisateur est deja membre du projet"
        )

    # Ajouter le membre
    new_member = models.ProjectMember(
        project_id=project_id,
        user_id=user_to_add.id,
        role_projet=normalized_role,
        peut_valider=member_data.peut_valider,
        peut_uploader=member_data.peut_uploader
    )
    
    db.add(new_member)
    db.commit()
    db.refresh(new_member)
    
    return new_member


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# LISTER LES MEMBRES D'UN PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.get("/{project_id}/members", response_model=List[schemas.ProjectMemberResponse])
def get_project_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Lister les membres d'un projet"""
    
    # VÃ©rifier que l'utilisateur est membre du projet
    is_member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == current_user.id
    ).first()
    
    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'Ãªtes pas membre de ce projet"
        )
    
    members = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id
    ).all()
    
    return members


# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
# RETIRER UN MEMBRE DU PROJET
# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
@router.delete("/{project_id}/members/{user_id}")
def remove_project_member(
    project_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    """Retirer un membre d'un projet (owner ou manager uniquement)"""
    project = _get_project_or_404(db, project_id)
    _ensure_owner(project, current_user)

    if user_id == project.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible de retirer le proprietaire du projet"
        )

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == user_id
    ).first()

    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Membre introuvable dans ce projet"
        )

    db.delete(member)

    timeline_event = models.TimelineEvent(
        project_id=project.id,
        user_id=current_user.id,
        type_evenement="suppression",
        action_description="Retrait d'un membre du projet",
        meta_data={"removed_user_id": user_id}
    )
    db.add(timeline_event)

    db.commit()

    return {"message": "Membre retire avec succes"}
