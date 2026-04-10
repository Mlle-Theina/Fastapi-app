# Importation des outils FastAPI :
# - APIRouter : permet de regrouper des routes dans un module
# - Depends : permet d'utiliser l'injection de dépendances (DB, auth, etc.)
# - HTTPException : permet de renvoyer des erreurs HTTP personnalisées
# - status : contient des codes HTTP prédéfinis (403, 404, etc.)
from fastapi import APIRouter, Depends, HTTPException, status

# Session SQLAlchemy pour interagir avec la base de données
from sqlalchemy.orm import Session

# List sert à typer les listes (ex: liste d'utilisateurs)
from typing import List

# get_db : fonction qui fournit une connexion/session à la base de données
from app.database import get_db

# models : contient les classes SQLAlchemy (User, Project, Photo, etc.)
# schemas : contient les schémas Pydantic pour valider / formater les réponses
from app import models, schemas

# Fonction d'authentification qui récupère l'utilisateur connecté et actif
from app.auth import get_current_active_user


# Création d'un routeur FastAPI dédié aux routes admin
# Toutes les routes commenceront par /admin
# Elles seront regroupées sous le tag "Admin" dans la doc Swagger
router = APIRouter(prefix="/admin", tags=["Admin"])


def check_admin(current_user: models.User = Depends(get_current_active_user)):
    """
    Vérifier que l'utilisateur connecté est bien un administrateur.
    
    Cette fonction est utilisée comme dépendance sur les routes admin.
    Si l'utilisateur n'a pas le rôle 'admin', on bloque l'accès.
    """
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,  # Code 403 = accès interdit
            detail="Accès réservé aux administrateurs"
        )
    return current_user  # Si tout va bien, on retourne l'utilisateur connecté


# ==================== GESTION UTILISATEURS ====================

@router.get("/users", response_model=List[schemas.UserResponse])
def get_all_users(
    db: Session = Depends(get_db),  # Injection de la session DB
    current_user: models.User = Depends(check_admin)  # Vérifie que l'utilisateur est admin
):
    """
    Récupérer tous les utilisateurs de la base de données.
    
    Route : GET /admin/users
    Retourne une liste d'utilisateurs, formatée selon le schéma UserResponse.
    """
    users = db.query(models.User).all()  # SELECT * FROM users
    return users


@router.put("/users/{user_id}/toggle-active")
def toggle_user_active(
    user_id: int,  # ID de l'utilisateur à modifier (dans l'URL)
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Activer ou désactiver un compte utilisateur.
    
    Route : PUT /admin/users/{user_id}/toggle-active
    Si l'utilisateur est actif, il devient inactif.
    Si l'utilisateur est inactif, il devient actif.
    """
    # Rechercher l'utilisateur par son ID
    user = db.query(models.User).filter(models.User.id == user_id).first()

    # Si l'utilisateur n'existe pas, erreur 404
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    
    # Inversion de l'état actif/inactif
    user.est_actif = not user.est_actif

    # Sauvegarde en base
    db.commit()
    
    # Retour d'un message de confirmation
    return {
        "message": f"Utilisateur {'activé' if user.est_actif else 'désactivé'}",
        "est_actif": user.est_actif
    }


@router.put("/users/{user_id}/role")
def change_user_role(
    user_id: int,  # ID de l'utilisateur à modifier
    new_role: str,  # Nouveau rôle à attribuer
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Changer le rôle d'un utilisateur.
    
    Route : PUT /admin/users/{user_id}/role
    Exemple de rôles autorisés : admin, manager, designer, developer
    """
    # Vérification que le rôle demandé est autorisé
    if new_role not in ["admin", "manager", "designer", "developer"]:
        raise HTTPException(status_code=400, detail="Rôle invalide")
    
    # Recherche de l'utilisateur
    user = db.query(models.User).filter(models.User.id == user_id).first()

    # Si introuvable -> erreur 404
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    
    # Mise à jour du rôle
    user.role = new_role

    # Sauvegarde
    db.commit()
    
    # Réponse de succès
    return {
        "message": "Rôle modifié avec succès",
        "new_role": new_role
    }


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,  # ID de l'utilisateur à supprimer
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Supprimer un utilisateur.
    
    Route : DELETE /admin/users/{user_id}
    Un admin ne peut pas se supprimer lui-même.
    """
    # Sécurité : empêcher l'admin connecté de supprimer son propre compte
    if user_id == current_user.id:
        raise HTTPException(
            status_code=400,
            detail="Vous ne pouvez pas vous supprimer vous-même"
        )
    
    # Rechercher l'utilisateur
    user = db.query(models.User).filter(models.User.id == user_id).first()

    # Si introuvable -> erreur 404
    if not user:
        raise HTTPException(status_code=404, detail="Utilisateur non trouvé")
    
    # Suppression de l'utilisateur
    db.delete(user)

    # Validation de la suppression
    db.commit()
    
    # Réponse de confirmation
    return {"message": "Utilisateur supprimé avec succès"}


# ==================== GESTION PROJETS ====================

@router.get("/projects")
def get_all_projects(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Récupérer tous les projets avec quelques statistiques.
    
    Route : GET /admin/projects
    Pour chaque projet, on retourne :
    - ses infos principales
    - le nombre de membres
    - le nombre de photos
    """
    # Récupérer tous les projets
    projects = db.query(models.Project).all()
    
    # Liste finale à retourner
    result = []

    # Parcourir chaque projet pour construire une réponse enrichie
    for project in projects:
        # Compter combien de membres appartiennent à ce projet
        nb_membres = db.query(models.ProjectMember).filter(
            models.ProjectMember.project_id == project.id
        ).count()
        
        # Compter combien de photos sont liées à ce projet
        nb_photos = db.query(models.Photo).filter(
            models.Photo.project_id == project.id
        ).count()
        
        # Ajouter les infos du projet + statistiques dans la liste finale
        result.append({
            "id": project.id,
            "nom": project.nom,
            "description": project.description,
            "owner_id": project.owner_id,
            "statut": project.statut,
            "date_creation": project.date_creation,
            "nb_membres": nb_membres,
            "nb_photos": nb_photos
        })
    
    return result


@router.get("/projects/{project_id}/members")
def get_project_members_admin(
    project_id: int,  # ID du projet concerné
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Voir les membres d'un projet donné.
    
    Route : GET /admin/projects/{project_id}/members
    Retourne toutes les entrées de la table ProjectMember pour ce projet.
    """
    members = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id
    ).all()
    
    return members


@router.delete("/projects/{project_id}/members/{user_id}")
def remove_project_member_admin(
    project_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Retirer un membre d'un projet en tant qu'administrateur.

    Route : DELETE /admin/projects/{project_id}/members/{user_id}
    """
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")

    if user_id == project.owner_id:
        raise HTTPException(
            status_code=400,
            detail="Impossible de retirer le proprietaire du projet"
        )

    member = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == project_id,
        models.ProjectMember.user_id == user_id
    ).first()

    if not member:
        raise HTTPException(status_code=404, detail="Membre non trouvé")

    db.delete(member)
    db.commit()

    return {"message": "Membre retiré avec succès"}


@router.get("/members/removed", response_model=List[schemas.UserResponse])
def get_removed_members(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Lister les utilisateurs retirés d'un ou plusieurs projets.

    Route : GET /admin/members/removed
    On se base sur ProjectMember.statut_personnel != 'actif'.
    """
    removed_ids = db.query(models.ProjectMember.user_id).filter(
        models.ProjectMember.statut_personnel != "actif"
    ).distinct().all()

    user_ids = [row[0] for row in removed_ids]
    if not user_ids:
        return []

    users = db.query(models.User).filter(
        models.User.id.in_(user_ids)
    ).all()

    return users


@router.delete("/projects/{project_id}")
def delete_project_admin(
    project_id: int,  # ID du projet à supprimer
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Supprimer un projet en tant qu'administrateur.
    
    Route : DELETE /admin/projects/{project_id}
    """
    # Rechercher le projet
    project = db.query(models.Project).filter(models.Project.id == project_id).first()

    # Si le projet n'existe pas -> erreur 404
    if not project:
        raise HTTPException(status_code=404, detail="Projet non trouvé")
    
    # Suppression
    db.delete(project)

    # Validation
    db.commit()
    
    # Réponse de confirmation
    return {"message": "Projet supprimé avec succès"}


# ==================== STATISTIQUES GLOBALES ====================

@router.get("/stats")
def get_global_stats(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(check_admin)
):
    """
    Retourner les statistiques globales pour le tableau de bord admin.
    
    Route : GET /admin/stats
    
    On calcule :
    - nombre total d'utilisateurs
    - nombre total de projets
    - nombre total de photos
    - nombre de validations en attente
    """
    # Compter tous les utilisateurs
    total_users = db.query(models.User).count()

    # Compter tous les projets
    total_projects = db.query(models.Project).count()

    # Compter toutes les photos
    total_photos = db.query(models.Photo).count()

    # Compter les validations dont le statut est "en_attente"
    pending_validations = db.query(models.Validation).filter(
        models.Validation.statut == "en_attente"
    ).count()

    # Compter tous les commentaires non supprimes
    total_commentaires = db.query(models.Comment).filter(
        models.Comment.est_supprime == False
    ).count()
    
    # Retourner les statistiques sous forme de dictionnaire JSON
    return {
        "total_utilisateurs": total_users,
        "total_projets": total_projects,
        "total_photos": total_photos,
        "validations_en_attente": pending_validations,
        "total_commentaires": total_commentaires
    }
