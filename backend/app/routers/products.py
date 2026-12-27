from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import IngredientCatalog, Product, User
from ..schemas import ProductCreate, ProductOut, ProductUpdate
from ..security import get_current_user
from ..utils import compute_freshness, normalize_ingredient_name

router = APIRouter(prefix="/api/products", tags=["products"])


def _to_product_out(product: Product) -> ProductOut:
    days, freshness = compute_freshness(product.expiration_date)
    return ProductOut(
        id=product.id,
        user_id=product.user_id,
        ingredient_id=product.ingredient_id,
        name=product.name,
        normalized_name=product.normalized_name,
        category=product.category,
        quantity=product.quantity,
        unit=product.unit,
        expiration_date=product.expiration_date,
        days_until_expiration=days,
        freshness_status=freshness,  # type: ignore[arg-type]
        created_at=product.created_at,
        updated_at=product.updated_at,
    )


@router.get("", response_model=list[ProductOut])
def list_products(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    freshness: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Product)
        .where(Product.user_id == current_user.id)
        .order_by(Product.expiration_date.asc(), Product.name.asc())
    )
    if category:
        stmt = stmt.where(Product.category.ilike(category.strip()))
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(Product.name.ilike(term))
    items = [_to_product_out(p) for p in db.scalars(stmt).all()]
    if freshness:
        items = [item for item in items if item.freshness_status == freshness.strip().lower()]
    return items


@router.delete("/expired", status_code=status.HTTP_200_OK)
def delete_expired_products(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    products = db.scalars(select(Product).where(Product.user_id == current_user.id)).all()
    expired_products = [p for p in products if compute_freshness(p.expiration_date)[1] == "expired"]
    expired_ids = [p.id for p in expired_products]
    for prod in expired_products:
        db.delete(prod)
    if expired_ids:
        db.commit()
    return {
        "deleted_count": len(expired_ids),
        "deleted_ids": expired_ids,
        "message": (
            f"Deleted {len(expired_ids)} expired product(s)."
            if expired_ids
            else "No expired products to delete."
        ),
    }


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return _to_product_out(product)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    norm = normalize_ingredient_name(name)
    if not norm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product name is invalid")
    ingredient_id = db.scalar(
        select(IngredientCatalog.id).where(IngredientCatalog.normalized_name == norm)
    )
    product = Product(
        user_id=current_user.id,
        ingredient_id=ingredient_id,
        name=name,
        normalized_name=norm,
        category=payload.category.strip(),
        quantity=payload.quantity,
        unit=payload.unit.strip(),
        expiration_date=payload.expiration_date,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return _to_product_out(product)


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: str,
    payload: ProductUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if payload.name is not None:
        product.name = payload.name.strip()
        product.normalized_name = normalize_ingredient_name(product.name)
        product.ingredient_id = db.scalar(
            select(IngredientCatalog.id).where(IngredientCatalog.normalized_name == product.normalized_name)
        )
    if payload.category is not None:
        product.category = payload.category.strip()
    if payload.quantity is not None:
        product.quantity = payload.quantity
    if payload.unit is not None:
        product.unit = payload.unit.strip()
    if payload.expiration_date is not None:
        product.expiration_date = payload.expiration_date
    db.commit()
    db.refresh(product)
    return _to_product_out(product)


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
def delete_product(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    db.delete(product)
    db.commit()
    return {"message": "Product deleted", "id": product_id}
