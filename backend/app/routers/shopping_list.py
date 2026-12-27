from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models import IngredientCatalog, PlannedRecipe, Product, Recipe, ShoppingListItem, User
from ..schemas import (
    GenerateFromPlannedRequest,
    MoveCheckedToFridgeOut,
    MoveCheckedToFridgeRequest,
    ProductOut,
    ShoppingCheckAllRequest,
    ShoppingItemCreate,
    ShoppingItemOut,
    ShoppingItemUpdate,
)
from ..security import get_current_user
from ..utils import compute_freshness, convert_to_base_unit, from_base_unit, normalize_ingredient_name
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
    return {
        "empty": False,
        "item_count": len(items),
        "text": text,
        "markdown": "\n".join(md_lines),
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
            req_qty, req_base = convert_to_base_unit(ing.quantity, ing.unit)
            compatible_hits = [
                p_qty
                for p in fridge_hits
                for p_qty, p_base in [convert_to_base_unit(p.quantity, p.unit)]
                if p_base == req_base
            ]
            if compatible_hits:
                have_qty = sum(compatible_hits)
                if have_qty >= req_qty:
                    continue
                needed_qty = round(from_base_unit(req_qty - have_qty, req_base, ing.unit), 2)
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


@router.post("/from-planned")
def generate_from_planned(
    payload: GenerateFromPlannedRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    requested_ids = [rid for rid in (payload.recipe_ids or []) if rid] if payload else []
    if requested_ids:
        recipes = (
            db.scalars(
                select(Recipe)
                .options(joinedload(Recipe.ingredients))
                .where(
                    Recipe.id.in_(requested_ids),
                    (Recipe.is_public.is_(True)) | (Recipe.author_id == current_user.id),
                )
            )
            .unique()
            .all()
        )
    else:
        recipes = (
            db.scalars(
                select(Recipe)
                .join(PlannedRecipe, PlannedRecipe.recipe_id == Recipe.id)
                .options(joinedload(Recipe.ingredients))
                .where(PlannedRecipe.user_id == current_user.id)
                .order_by(PlannedRecipe.created_at.desc())
            )
            .unique()
            .all()
        )

    if not recipes:
        return {
            "already_have_all": True,
            "planned_count": 0,
            "added_items": [],
            "message": "No planned recipes to generate a shopping list from.",
        }

    # Aggregate required ingredients across all planned recipes using base metric units
    totals: dict[tuple[str, str], dict] = {}
    for recipe in recipes:
        for ing in recipe.ingredients:
            if ing.is_optional:
                continue
            req_qty, req_base = convert_to_base_unit(ing.quantity, ing.unit)
            bucket_key = (ing.normalized_name, req_base)
            unit_lower = ing.unit.strip().lower()
            if bucket_key not in totals:
                totals[bucket_key] = {
                    "name": ing.name,
                    "ingredient_id": ing.ingredient_id,
                    "total_base_qty": req_qty,
                    "units_seen": {unit_lower},
                    "display_unit": ing.unit.strip(),
                    "recipe_ids": {recipe.id},
                    "fallback_category": recipe.category,
                }
            else:
                entry = totals[bucket_key]
                entry["total_base_qty"] += req_qty
                entry["units_seen"].add(unit_lower)
                entry["recipe_ids"].add(recipe.id)
                if not entry["ingredient_id"] and ing.ingredient_id:
                    entry["ingredient_id"] = ing.ingredient_id
                if len(entry["units_seen"]) > 1:
                    entry["display_unit"] = req_base

    # Aggregate available non-expired fridge stock by (normalized_name, base_unit)
    fridge_items = db.scalars(select(Product).where(Product.user_id == current_user.id)).all()
    fridge_totals: dict[tuple[str, str], float] = {}
    fridge_norms: set[str] = set()
    for p in fridge_items:
        _, freshness = compute_freshness(p.expiration_date)
        if freshness != "expired":
            p_qty, p_base = convert_to_base_unit(p.quantity, p.unit)
            fridge_totals[(p.normalized_name, p_base)] = fridge_totals.get((p.normalized_name, p_base), 0.0) + p_qty
            fridge_norms.add(p.normalized_name)

    catalog_rows = db.scalars(select(IngredientCatalog)).all()
    catalog_by_id = {r.id: r for r in catalog_rows}
    catalog_by_norm = {r.normalized_name: r for r in catalog_rows}

    existing_items = db.scalars(
        select(ShoppingListItem).where(
            ShoppingListItem.user_id == current_user.id,
            ShoppingListItem.is_checked.is_(False),
        )
    ).all()
    existing_by_bucket: dict[tuple[str, str], ShoppingListItem] = {}
    for ex_item in existing_items:
        _, ex_base = convert_to_base_unit(ex_item.quantity, ex_item.unit)
        existing_by_bucket[(ex_item.normalized_name, ex_base)] = ex_item

    added_or_updated: list[ShoppingItemOut] = []
    for (norm_name, req_base), info in totals.items():
        if (norm_name, req_base) in fridge_totals:
            have_base = fridge_totals[(norm_name, req_base)]
            if have_base >= info["total_base_qty"] - 1e-6:
                continue
            deficit_base = info["total_base_qty"] - have_base
        elif norm_name in fridge_norms:
            # Present in fridge with incompatible unit (e.g. pcs vs g)
            continue
        else:
            deficit_base = info["total_base_qty"]

        display_unit = info["display_unit"]
        needed_qty = round(from_base_unit(deficit_base, req_base, display_unit), 2)
        if needed_qty <= 0:
            continue

        cat_entry = (
            catalog_by_id.get(info["ingredient_id"]) if info["ingredient_id"] else None
        ) or catalog_by_norm.get(norm_name)
        item_category = cat_entry.product_category if cat_entry else info["fallback_category"]
        linked_recipe_id = next(iter(info["recipe_ids"])) if len(info["recipe_ids"]) == 1 else None

        bucket_key = (norm_name, req_base)
        if bucket_key in existing_by_bucket:
            ex = existing_by_bucket[bucket_key]
            ex_base_qty, _ = convert_to_base_unit(ex.quantity, ex.unit)
            combined_base = ex_base_qty + deficit_base
            ex.quantity = round(from_base_unit(combined_base, req_base, ex.unit), 2)
            added_or_updated.append(ShoppingItemOut.model_validate(ex))
        else:
            new_item = ShoppingListItem(
                user_id=current_user.id,
                recipe_id=linked_recipe_id,
                ingredient_id=info["ingredient_id"] or (cat_entry.id if cat_entry else None),
                name=info["name"],
                normalized_name=norm_name,
                quantity=needed_qty,
                unit=display_unit,
                category=item_category,
            )
            db.add(new_item)
            db.flush()
            existing_by_bucket[bucket_key] = new_item
            added_or_updated.append(ShoppingItemOut.model_validate(new_item))

    db.commit()
    if not added_or_updated:
        return {
            "already_have_all": True,
            "planned_count": len(recipes),
            "added_items": [],
            "message": f"All ingredients for your {len(recipes)} planned recipe(s) are already in your fridge!",
        }
    return {
        "already_have_all": False,
        "planned_count": len(recipes),
        "added_items": added_or_updated,
        "message": f"Added/updated {len(added_or_updated)} summed ingredient(s) for {len(recipes)} planned recipe(s).",
    }


@router.patch("/check-all")
def check_all_shopping_items(
    payload: ShoppingCheckAllRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = db.execute(
        update(ShoppingListItem)
        .where(ShoppingListItem.user_id == current_user.id)
        .values(is_checked=payload.is_checked)
    )
    db.commit()
    return {
        "updated_count": res.rowcount or 0,
        "is_checked": payload.is_checked,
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
