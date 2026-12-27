from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .routers import auth, catalog, favorites, notifications, planned_recipes, products, profile, recipes, reviews, shopping_list

app = FastAPI(
    title="FridgeChef API (Project B)",
    description="Python FastAPI + PostgreSQL 19 REST API for FridgeChef",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

app.include_router(auth.router)
app.include_router(catalog.router)
app.include_router(profile.router)
app.include_router(products.router)
app.include_router(recipes.router)
app.include_router(shopping_list.router)
app.include_router(favorites.router)
app.include_router(planned_recipes.router)
app.include_router(reviews.router)
app.include_router(notifications.router)


@app.get("/api/health", tags=["health"])
def health_check():
    return {"status": "ok", "service": "fridgechef-b"}


FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
