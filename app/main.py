from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.database import engine
from app import models
from app.routers import roles
from app.routers import auth, projects, photos, likes, comments, validations, timeline, admin
from app.routers import versions

# Creer toutes les tables dans PostgreSQL si elles n'existent pas
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Photo Collaboration API",
    description="API pour la gestion collaborative de photos pour equipes agiles",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Enregistrer les routers
app.include_router(auth.router)
app.include_router(roles.router, prefix="/api")
app.include_router(projects.router)
app.include_router(photos.router)
app.include_router(likes.router)
app.include_router(comments.router)
app.include_router(validations.router)
app.include_router(timeline.router)
app.include_router(admin.router)
app.include_router(versions.router)
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


@app.get("/")
def read_root():
    return {"message": "Bienvenue sur l'API Photo Collaboration !"}


@app.get("/health")
def health_check():
    return {"status": "OK", "message": "L'API fonctionne correctement"}
