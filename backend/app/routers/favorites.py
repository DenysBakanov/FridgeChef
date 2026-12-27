from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import FavoriteRecipe, PlannedRecipe, Recipe, User
from ..schemas import RecipeSummaryOut
from ..security import get_current_user

router = APIRouter(prefix="/api/favorites", tags=["favorites"])


@router.get("", response_model=list[RecipeSummaryOut])
def list_favorites(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    planned_ids = set(
        db.scalars(select(PlannedRecipe.recipe_id).where(PlannedRecipe.user_id == current_user.id)).all()
    )
    recipes = db.scalars(
        select(Recipe)
        .join(FavoriteRecipe, FavoriteRecipe.recipe_id == Recipe.id)
        .where(FavoriteRecipe.user_id == current_user.id)
        .order_by(FavoriteRecipe.created_at.desc())
    ).all()
    return [
        RecipeSummaryOut(
            id=r.id,
            author_id=r.author_id,
            title=r.title,
            description=r.description,
            image_url=r.image_url,
            cuisine=r.cuisine,
            category=r.category,
            difficulty=r.difficulty,
            prep_time_minutes=r.prep_time_minutes,
            servings=r.servings,
            calories=r.calories,
            proteins=r.proteins,
            fats=r.fats,
            carbs=r.carbs,
            dietary_tags=list(r.dietary_tags or []),
            is_public=r.is_public,
            average_rating=r.average_rating,
            ratings_count=r.ratings_count,
            is_favorite=True,
            is_planned=r.id in planned_ids,
        )
        for r in recipes
    ]


@router.post("/{recipe_id}", status_code=status.HTTP_201_CREATED)
def add_favorite(
    recipe_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")
    existing = db.get(FavoriteRecipe, (current_user.id, recipe_id))
    if not existing:
        db.add(FavoriteRecipe(user_id=current_user.id, recipe_id=recipe_id))
        db.commit()
    return {"message": "Added to favorites", "recipe_id": recipe_id}


@router.delete("/{recipe_id}")
def remove_favorite(
    recipe_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.get(FavoriteRecipe, (current_user.id, recipe_id))
    if existing:
        db.delete(existing)
        db.commit()
    return {"message": "Removed from favorites", "recipe_id": recipe_id}
