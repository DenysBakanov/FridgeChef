from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models import IngredientCatalog, Product, Recipe, ShoppingListItem, User
from ..schemas import (
    MoveCheckedToFridgeOut,
    MoveCheckedToFridgeRequest,
    ProductOut,
    ShoppingItemCreate,
    ShoppingItemOut,
    ShoppingItemUpdate,
)
from ..security import get_current_user
from ..utils import compute_freshness, normalize_ingredient_name
from .notifications import sync_user_notifications
from .products import _to_product_out

router = APIRouter(prefix="/api/shopping-list", tags=["shopping-list"])

VALID_FRIDGE_CATEGORIES = {"Dairy", "Vegetables", "Fruits", "Meat", "Fish", "Grains", "Pantry", "Other"}
CATEGORY_SHELF_LIFE_DAYS = {
    "Fish": 2,
    "Meat": 3,
    "Vegetables": 5,
    "Fruits": 5,
    "Dairy": 7,
    "Grains": 90,
    "Pantry": 120,
    "Other": 7,
}


@router.get("", response_model=list[ShoppingItemOut])
def list_shopping_items(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(ShoppingListItem)
        .where(ShoppingListItem.user_id == current_user.id)
        .order_by(ShoppingListItem.is_checked.asc(), ShoppingListItem.created_at.desc())
    ).all()


@router.get("/share")
def share_shopping_list(
    include_checked: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(ShoppingListItem).where(ShoppingListItem.user_id == current_user.id)
    if not include_checked:
        stmt = stmt.where(ShoppingListItem.is_checked.is_(False))
    items = db.scalars(stmt.order_by(ShoppingListItem.category.asc(), ShoppingListItem.name.asc())).all()
    if not items:
        return {
            "empty": True,
            "item_count": 0,
            "text": "",
            "markdown": "",
            "telegram_url": None,
            "viber_url": None,
            "message": "Your shopping list is empty.",
        }

    lines = ["FridgeChef Shopping List:"]
    md_lines = ["**FridgeChef Shopping List**"]
    for item in items:
        mark = "[x]" if item.is_checked else "[ ]"
        qty_str = f"{item.quantity:g}"
        lines.append(f"{mark} {item.name} - {qty_str} {item.unit}")
        md_lines.append(f"- {mark} **{item.name}**: {qty_str} {item.unit}")
    text = "\n".join(lines)
    encoded = quote(text)
    return {
        "empty": False,
        "item_count": len(items),
        "text": text,
        "markdown": "\n".join(md_lines),
        "telegram_url": f"https://t.me/share/url?url={quote('https://fridgechef.app')}&text={encoded}",
        "viber_url": f"viber://forward?text={encoded}",
        "message": "Shopping list ready to share.",
    }


@router.post("", response_model=ShoppingItemOut, status_code=status.HTTP_201_CREATED)
def add_shopping_item(
    payload: ShoppingItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = payload.name.strip()
    norm = normalize_ingredient_name(name)
    norm_key = norm or name.lower()
    cat_ing = db.scalar(select(IngredientCatalog).where(IngredientCatalog.normalized_name == norm_key))
    item = ShoppingListItem(
        user_id=current_user.id,
        recipe_id=payload.recipe_id,
        ingredient_id=cat_ing.id if cat_ing else None,
        name=name,
        normalized_name=norm_key,
        quantity=payload.quantity,
        unit=payload.unit.strip(),
        category=(payload.category.strip() if payload.category and payload.category.strip() != "Other" else (cat_ing.product_category if cat_ing else "Other")),
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.post("/from-recipe/{recipe_id}")
def generate_from_recipe(
    recipe_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = db.scalar(
        select(Recipe).options(joinedload(Recipe.ingredients)).where(Recipe.id == recipe_id)
    )
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    fridge_items = db.scalars(select(Product).where(Product.user_id == current_user.id)).all()
    available: dict[str, list[Product]] = {}
    for p in fridge_items:
        _, freshness = compute_freshness(p.expiration_date)
        if freshness != "expired":
            available.setdefault(p.normalized_name, []).append(p)

    existing_items = db.scalars(
        select(ShoppingListItem).where(
            ShoppingListItem.user_id == current_user.id,
            ShoppingListItem.is_checked.is_(False),
        )
    ).all()
    existing_by_key = {(i.normalized_name, i.unit.lower()): i for i in existing_items}

    added_or_updated: list[ShoppingItemOut] = []
    for ing in recipe.ingredients:
        if ing.is_optional:
            continue
        fridge_hits = available.get(ing.normalized_name, [])
        needed_qty = ing.quantity
        if fridge_hits:
            same_unit = [p for p in fridge_hits if p.unit.lower() == ing.unit.lower()]
            if same_unit:
                have_qty = sum(p.quantity for p in same_unit)
                if have_qty >= ing.quantity:
                    continue
                needed_qty = round(ing.quantity - have_qty, 2)
            else:
                continue

        key = (ing.normalized_name, ing.unit.lower())
        if key in existing_by_key:
            ex = existing_by_key[key]
            ex.quantity = round(ex.quantity + needed_qty, 2)
            added_or_updated.append(ShoppingItemOut.model_validate(ex))
        else:
            new_item = ShoppingListItem(
                user_id=current_user.id,
                recipe_id=recipe.id,
                ingredient_id=ing.ingredient_id,
                name=ing.name,
                normalized_name=ing.normalized_name,
                quantity=needed_qty,
                unit=ing.unit,
                category=recipe.category,
            )
            db.add(new_item)
            db.flush()
            existing_by_key[key] = new_item
            added_or_updated.append(ShoppingItemOut.model_validate(new_item))

    db.commit()
    if not added_or_updated:
        return {
            "already_have_all": True,
            "added_items": [],
            "message": "All necessary ingredients are already available in your fridge!",
        }
    return {
        "already_have_all": False,
        "added_items": added_or_updated,
        "message": f"Added {len(added_or_updated)} missing ingredient(s) to your shopping list.",
    }


@router.patch("/{item_id}", response_model=ShoppingItemOut)
def update_shopping_item(
    item_id: str,
    payload: ShoppingItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(ShoppingListItem, item_id)
    if not item or item.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shopping list item not found")
    if payload.name is not None:
        item.name = payload.name.strip()
        item.normalized_name = normalize_ingredient_name(item.name) or item.name.lower()
        item.ingredient_id = db.scalar(
            select(IngredientCatalog.id).where(IngredientCatalog.normalized_name == item.normalized_name)
        )
    if payload.quantity is not None:
        item.quantity = payload.quantity
    if payload.unit is not None:
        item.unit = payload.unit.strip()
    if payload.category is not None:
        item.category = payload.category.strip()
    if payload.is_checked is not None:
        item.is_checked = payload.is_checked
    db.commit()
    db.refresh(item)
    return item


@router.post("/move-checked-to-fridge", response_model=MoveCheckedToFridgeOut)
def move_checked_to_fridge(
    payload: MoveCheckedToFridgeRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    checked_items = db.scalars(
        select(ShoppingListItem)
        .where(
            ShoppingListItem.user_id == current_user.id,
            ShoppingListItem.is_checked.is_(True),
        )
        .order_by(ShoppingListItem.created_at.asc())
    ).all()

    if not checked_items:
        return MoveCheckedToFridgeOut(
            moved_count=0,
            deleted_ids=[],
            added_products=[],
            message="No checked items to move.",
        )

    catalog_rows = db.scalars(select(IngredientCatalog)).all()
    catalog_by_id = {row.id: row for row in catalog_rows}
    catalog_by_norm = {row.normalized_name: row for row in catalog_rows}

    req = payload or MoveCheckedToFridgeRequest()
    overrides = {entry.id: entry for entry in req.items}
    default_days = req.default_expiration_days
    now = datetime.now(timezone.utc)

    created_products: list[Product] = []
    deleted_ids: list[str] = []

    for item in checked_items:
        override = overrides.get(item.id)
        cat_entry = (
            catalog_by_id.get(item.ingredient_id)
            if item.ingredient_id
            else None
        ) or catalog_by_norm.get(item.normalized_name)

        explicit_cat = override.category.strip() if override and override.category else ""
        if explicit_cat:
            category = explicit_cat
        elif cat_entry and cat_entry.product_category:
            category = cat_entry.product_category
        elif item.category in VALID_FRIDGE_CATEGORIES:
            category = item.category
        else:
            category = "Other"

        if override and override.expiration_date is not None:
            exp_date = override.expiration_date
        else:
            days = CATEGORY_SHELF_LIFE_DAYS.get(category, default_days)
            exp_date = now + timedelta(days=days)

        prod = Product(
            user_id=current_user.id,
            ingredient_id=item.ingredient_id or (cat_entry.id if cat_entry else None),
            name=item.name,
            normalized_name=item.normalized_name,
            category=category,
            quantity=item.quantity,
            unit=item.unit,
            expiration_date=exp_date,
        )
        db.add(prod)
        created_products.append(prod)
        deleted_ids.append(item.id)
        db.delete(item)

    db.commit()
    for prod in created_products:
        db.refresh(prod)

    sync_user_notifications(db, current_user.id)
    added_out: list[ProductOut] = [_to_product_out(prod) for prod in created_products]

    return MoveCheckedToFridgeOut(
        moved_count=len(deleted_ids),
        deleted_ids=deleted_ids,
        added_products=added_out,
        message=f"Moved {len(deleted_ids)} item(s) to Virtual Fridge.",
    )


@router.delete("/checked")
def clear_checked_items(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = db.execute(
        delete(ShoppingListItem).where(
            ShoppingListItem.user_id == current_user.id,
            ShoppingListItem.is_checked.is_(True),
        )
    )
    db.commit()
    return {"deleted_count": res.rowcount or 0}


@router.delete("/{item_id}")
def delete_shopping_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(ShoppingListItem, item_id)
    if not item or item.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shopping list item not found")
    db.delete(item)
    db.commit()
    return {"message": "Shopping list item deleted", "id": item_id}
