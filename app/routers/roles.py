from fastapi import APIRouter

router = APIRouter()

@router.get("/roles")
def get_roles():
    return [
        "admin",
        "chef de projet",
        "designer",
        "client",
        "developer",
        "developpeur_backend",
        "developpeur_frontend",
        "testeur"
    ]