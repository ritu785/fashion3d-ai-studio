from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.ai_models.reconstruction.external_adapters import get_ai_stack_capabilities
from app.api import analysis, auth, avatar, customization, export, projects, reconstruction, upload
from app.config import settings
from app.database import Base, engine

# Ensure database tables & storage folders exist
settings.ensure_storage_dirs()
Base.metadata.create_all(bind=engine)

limiter = Limiter(key_func=get_remote_address, default_limits=["240/minute"])

app = FastAPI(
    title=settings.APP_NAME,
    description="Universal AI Fashion Image-to-3D Model Generator API",
    version="1.0.0",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(GZipMiddleware, minimum_size=1024)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.netlify\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_private_network_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["Access-Control-Allow-Private-Network"] = "true"
    return response

# Serve generated 3D assets, textures, previews, and uploaded images
app.mount("/storage", StaticFiles(directory=str(settings.storage_path)), name="storage")

app.include_router(auth.router)
app.include_router(upload.router)
app.include_router(analysis.router)
app.include_router(avatar.router)
app.include_router(reconstruction.router)
app.include_router(customization.router)
app.include_router(export.router)
app.include_router(projects.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}


@app.get("/api/capabilities")
def capabilities():
    return get_ai_stack_capabilities()


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {str(exc)}"},
    )
