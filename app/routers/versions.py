from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
import shutil
from pathlib import Path
from app.database import get_db
from app import models
from app.auth import get_current_active_user
from PIL import Image
import os

router = APIRouter(prefix="/photos", tags=["Versions Photos"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

# ==================== OBTENIR HISTORIQUE DES VERSIONS ====================

@router.get("/{photo_id}/versions")
def obtenir_versions_photo(
    photo_id: int,
    db: Session = Depends(get_db),
    utilisateur_actuel: models.User = Depends(get_current_active_user)
):
    """Obtenir toutes les versions d'une photo (historique complet)"""
    
    # Récupérer la photo demandée
    photo = db.query(models.Photo).filter(models.Photo.id == photo_id).first()
    if not photo:
        raise HTTPException(status_code=404, detail="Photo non trouvée")
    
    # Vérifier que l'utilisateur a accès au projet
    membre = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo.project_id,
        models.ProjectMember.user_id == utilisateur_actuel.id
    ).first()
    
    if not membre:
        raise HTTPException(status_code=403, detail="Accès interdit")
    
    # Déterminer la photo parent (racine de l'arbre de versions)
    photo_parent_id = photo.photo_parent_id if photo.photo_parent_id else photo.id
    
    # Récupérer TOUTES les versions (photo parent + toutes ses versions)
    versions = db.query(models.Photo).filter(
        (models.Photo.id == photo_parent_id) |  # Photo originale
        (models.Photo.photo_parent_id == photo_parent_id)  # Toutes les versions
    ).order_by(models.Photo.version.asc()).all()
    
    # Enrichir avec info de l'uploadeur
    resultat = []
    for version in versions:
        uploadeur = db.query(models.User).filter(
            models.User.id == version.uploaded_by
        ).first()
        
        resultat.append({
            "id": version.id,
            "titre": version.titre,
            "version": version.version,
            "fichier_path": version.fichier_path,
            "thumbnail_path": version.thumbnail_path,
            "date_upload": version.date_upload,
            "est_version_actuelle": version.id == photo_id,
            "uploadeur": {
                "id": uploadeur.id,
                "nom": uploadeur.nom,
                "prenom": uploadeur.prenom,
                "email": uploadeur.email
            } if uploadeur else None
        })
    
    return {
        "photo_parent_id": photo_parent_id,
        "nombre_versions": len(resultat),
        "versions": resultat
    }

# ==================== UPLOADER UNE NOUVELLE VERSION ====================

@router.post("/{photo_id}/nouvelle-version")
async def uploader_nouvelle_version(
    photo_id: int,
    fichier: UploadFile = File(...),
    titre: str = None,
    db: Session = Depends(get_db),
    utilisateur_actuel: models.User = Depends(get_current_active_user)
):
    """Uploader une nouvelle version d'une photo existante"""
    
    # Récupérer la photo originale
    photo_originale = db.query(models.Photo).filter(
        models.Photo.id == photo_id
    ).first()
    
    if not photo_originale:
        raise HTTPException(status_code=404, detail="Photo non trouvée")
    
    # Vérifier les permissions
    membre = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == photo_originale.project_id,
        models.ProjectMember.user_id == utilisateur_actuel.id
    ).first()
    
    if not membre or not membre.peut_uploader:
        raise HTTPException(
            status_code=403,
            detail="Vous n'avez pas la permission d'uploader dans ce projet"
        )
    
    # Déterminer la photo parent (racine)
    photo_parent_id = (photo_originale.photo_parent_id 
                       if photo_originale.photo_parent_id 
                       else photo_originale.id)
    
    # Calculer le numéro de version (max actuel + 1)
    version_max = db.query(models.Photo).filter(
        (models.Photo.id == photo_parent_id) |
        (models.Photo.photo_parent_id == photo_parent_id)
    ).count()
    
    nouvelle_version_numero = version_max + 1
    
    # Valider le type de fichier
    extension = fichier.filename.split('.')[-1].lower()
    if extension not in ['jpg', 'jpeg', 'png', 'webp']:
        raise HTTPException(
            status_code=400,
            detail="Format non supporté. Utilisez jpg, png ou webp"
        )
    
    # Générer nom de fichier unique
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nom_fichier = f"{utilisateur_actuel.id}_{timestamp}_v{nouvelle_version_numero}.{extension}"
    fichier_path = UPLOAD_DIR / nom_fichier
    
    # Sauvegarder le fichier
    with fichier_path.open("wb") as buffer:
        shutil.copyfileobj(fichier.file, buffer)
    
    # Ouvrir image pour obtenir dimensions
    with Image.open(fichier_path) as img:
        largeur, hauteur = img.size
    
    # Générer thumbnail
    thumbnail_nom = f"thumb_{nom_fichier}"
    thumbnail_path = UPLOAD_DIR / thumbnail_nom
    
    try:
        with Image.open(fichier_path) as img:
            # Créer thumbnail 300x300
            img.thumbnail((300, 300))
            img.save(thumbnail_path)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erreur génération thumbnail: {str(e)}"
        )
    
    # Créer la nouvelle version dans la DB
    nouvelle_photo = models.Photo(
        titre=titre or f"{photo_originale.titre} - v{nouvelle_version_numero}",
        description=f"Version {nouvelle_version_numero}",
        fichier_path=str(fichier_path),
        thumbnail_path=str(thumbnail_path),
        taille_fichier=fichier_path.stat().st_size,
        largeur=largeur,
        hauteur=hauteur,
        format=extension,
        project_id=photo_originale.project_id,
        uploaded_by=utilisateur_actuel.id,
        version=nouvelle_version_numero,
        photo_parent_id=photo_parent_id,  # Lien vers la photo racine
        est_visible=True
    )
    
    db.add(nouvelle_photo)
    db.commit()
    db.refresh(nouvelle_photo)
    
    # Créer événement timeline
    evenement = models.TimelineEvent(
        project_id=photo_originale.project_id,
        photo_id=nouvelle_photo.id,
        user_id=utilisateur_actuel.id,
        type_evenement="upload",
        action_description=f"Nouvelle version (v{nouvelle_version_numero}) uploadée"
    )
    db.add(evenement)
    db.commit()
    
    return {
        "message": "Nouvelle version créée avec succès",
        "photo": {
            "id": nouvelle_photo.id,
            "titre": nouvelle_photo.titre,
            "version": nouvelle_photo.version,
            "fichier_path": nouvelle_photo.fichier_path,
            "thumbnail_path": nouvelle_photo.thumbnail_path
        },
        "version": nouvelle_version_numero
    }

# ==================== RESTAURER UNE VERSION ANTÉRIEURE ====================

@router.post("/{photo_id}/restaurer-version/{version_id}")
def restaurer_version(
    photo_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    utilisateur_actuel: models.User = Depends(get_current_active_user)
):
    """Restaurer une version antérieure (crée une nouvelle version identique)"""
    
    # Récupérer la version à restaurer
    version_a_restaurer = db.query(models.Photo).filter(
        models.Photo.id == version_id
    ).first()
    
    if not version_a_restaurer:
        raise HTTPException(status_code=404, detail="Version non trouvée")
    
    # Vérifier permissions
    membre = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == version_a_restaurer.project_id,
        models.ProjectMember.user_id == utilisateur_actuel.id
    ).first()
    
    if not membre or not membre.peut_uploader:
        raise HTTPException(status_code=403, detail="Permission refusée")
    
    # Déterminer photo parent
    photo_parent_id = (version_a_restaurer.photo_parent_id 
                       if version_a_restaurer.photo_parent_id 
                       else version_a_restaurer.id)
    
    # Calculer nouveau numéro de version
    version_max = db.query(models.Photo).filter(
        (models.Photo.id == photo_parent_id) |
        (models.Photo.photo_parent_id == photo_parent_id)
    ).count()
    
    nouvelle_version_numero = version_max + 1
    
    # Copier le fichier de la version à restaurer
    fichier_original = Path(version_a_restaurer.fichier_path)
    extension = fichier_original.suffix
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nouveau_nom = f"{utilisateur_actuel.id}_{timestamp}_restaure_v{nouvelle_version_numero}{extension}"
    nouveau_fichier_path = UPLOAD_DIR / nouveau_nom
    
    # Copier fichier
    shutil.copy2(fichier_original, nouveau_fichier_path)
    
    # Copier thumbnail
    thumbnail_original = Path(version_a_restaurer.thumbnail_path)
    nouveau_thumb_nom = f"thumb_{nouveau_nom}"
    nouveau_thumb_path = UPLOAD_DIR / nouveau_thumb_nom
    shutil.copy2(thumbnail_original, nouveau_thumb_path)
    
    # Créer nouvelle entrée DB (restauration = nouvelle version)
    photo_restauree = models.Photo(
        titre=f"{version_a_restaurer.titre} - Restaurée",
        description=f"Restauration de la version {version_a_restaurer.version}",
        fichier_path=str(nouveau_fichier_path),
        thumbnail_path=str(nouveau_thumb_path),
        taille_fichier=version_a_restaurer.taille_fichier,
        largeur=version_a_restaurer.largeur,
        hauteur=version_a_restaurer.hauteur,
        format=version_a_restaurer.format,
        project_id=version_a_restaurer.project_id,
        uploaded_by=utilisateur_actuel.id,
        version=nouvelle_version_numero,
        photo_parent_id=photo_parent_id,
        est_visible=True
    )
    
    db.add(photo_restauree)
    db.commit()
    db.refresh(photo_restauree)
    
    # Timeline
    evenement = models.TimelineEvent(
        project_id=version_a_restaurer.project_id,
        photo_id=photo_restauree.id,
        user_id=utilisateur_actuel.id,
        type_evenement="modification",
        action_description=f"Version {version_a_restaurer.version} restaurée"
    )
    db.add(evenement)
    db.commit()
    
    return {
        "message": f"Version {version_a_restaurer.version} restaurée avec succès",
        "nouvelle_photo": {
            "id": photo_restauree.id,
            "titre": photo_restauree.titre,
            "version": photo_restauree.version,
            "fichier_path": photo_restauree.fichier_path
        },
        "version_restauree": version_a_restaurer.version,
        "nouvelle_version_numero": nouvelle_version_numero
    }

# ==================== SUPPRIMER UNE VERSION ====================

@router.delete("/{photo_id}/versions/{version_id}")
def supprimer_version(
    photo_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    utilisateur_actuel: models.User = Depends(get_current_active_user)
):
    """Supprimer une version spécifique (sauf si c'est la version originale v1)"""
    
    version = db.query(models.Photo).filter(
        models.Photo.id == version_id
    ).first()
    
    if not version:
        raise HTTPException(status_code=404, detail="Version non trouvée")
    
    # Empêcher suppression de la version originale
    if version.version == 1 and version.photo_parent_id is None:
        raise HTTPException(
            status_code=400,
            detail="Impossible de supprimer la version originale"
        )
    
    # Vérifier permissions (admin projet ou uploadeur de cette version)
    membre = db.query(models.ProjectMember).filter(
        models.ProjectMember.project_id == version.project_id,
        models.ProjectMember.user_id == utilisateur_actuel.id
    ).first()
    
    est_uploadeur = version.uploaded_by == utilisateur_actuel.id
    est_owner = membre and membre.role_projet == "owner"
    
    if not (est_uploadeur or est_owner):
        raise HTTPException(
            status_code=403,
            detail="Seul l'uploadeur ou le propriétaire peut supprimer"
        )
    
    # Supprimer les fichiers physiques
    try:
        if os.path.exists(version.fichier_path):
            os.remove(version.fichier_path)
        if os.path.exists(version.thumbnail_path):
            os.remove(version.thumbnail_path)
    except Exception as e:
        print(f"Erreur suppression fichiers: {e}")
    
    # Supprimer de la DB
    db.delete(version)
    db.commit()
    
    return {"message": f"Version {version.version} supprimée"}