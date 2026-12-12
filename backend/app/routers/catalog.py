from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Cuisine, IngredientCatalog, RecipeCategory
from ..schemas import CatalogAllOut, CuisineOut, IngredientCatalogOut, RecipeCategoryOut

router = APIRouter(prefix="/api/catalog", tags=["catalog"])


@router.get("/cuisines", response_model=list[CuisineOut])
def list_cuisines(db: Session = Depends(get_db)):
    return db.scalars(select(Cuisine).order_by(Cuisine.name.asc())).all()


@router.get("/categories", response_model=list[RecipeCategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(RecipeCategory).order_by(RecipeCategory.name.asc())).all()


@router.get("/ingredients", response_model=list[IngredientCatalogOut])
def list_ingredients(db: Session = Depends(get_db)):
    return db.scalars(
        select(IngredientCatalog).order_by(
            IngredientCatalog.product_category.asc(),
            IngredientCatalog.name.asc(),
        )
    ).all()


@router.get("/all", response_model=CatalogAllOut)
def get_all_catalog(db: Session = Depends(get_db)):
    return CatalogAllOut(
        cuisines=list_cuisines(db),
        categories=list_categories(db),
        ingredients=list_ingredients(db),
    )
