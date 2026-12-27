from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models import (
    Cuisine,
    FavoriteRecipe,
    IngredientCatalog,
    PlannedRecipe,
    Product,
    Profile,
    Recipe,
    RecipeCategory,
    RecipeIngredient,
    RecipeReview,
    RecipeStep,
    User,
)
from ..schemas import (
    CookDeductedItemOut,
    CookRecipeOut,
    CookRecipeRequest,
    ExpiredProductMatchOut,
    RecipeCreate,
    RecipeDetailOut,
    RecipeIngredientOut,
    RecipeRecommendationOut,
    RecipeStepOut,
    RecipeSummaryOut,
    RecipeUpdate,
    ReviewOut,
)
from ..security import get_current_user, get_optional_user
from ..utils import compute_freshness, convert_to_base_unit, from_base_unit, normalize_ingredient_name
from .notifications import sync_user_notifications

router = APIRouter(prefix="/api/recipes", tags=["recipes"])


def _favorite_ids(db: Session, user: User | None) -> set[str]:
    if not user:
        return set()
    return set(db.scalars(select(FavoriteRecipe.recipe_id).where(FavoriteRecipe.user_id == user.id)).all())


def _planned_ids(db: Session, user: User | None) -> set[str]:
    if not user:
        return set()
    return set(db.scalars(select(PlannedRecipe.recipe_id).where(PlannedRecipe.user_id == user.id)).all())


def _to_summary(recipe: Recipe, fav_ids: set[str], planned_ids: set[str] | None = None) -> RecipeSummaryOut:
    return RecipeSummaryOut(
        id=recipe.id,
        author_id=recipe.author_id,
        title=recipe.title,
        description=recipe.description,
        image_url=recipe.image_url,
        cuisine=recipe.cuisine,
        category=recipe.category,
        difficulty=recipe.difficulty,
        prep_time_minutes=recipe.prep_time_minutes,
        servings=recipe.servings,
        calories=recipe.calories,
        proteins=recipe.proteins,
        fats=recipe.fats,
        carbs=recipe.carbs,
        dietary_tags=list(recipe.dietary_tags or []),
        is_public=recipe.is_public,
        average_rating=recipe.average_rating,
        ratings_count=recipe.ratings_count,
        is_favorite=recipe.id in fav_ids,
        is_planned=recipe.id in (planned_ids or set()),
    )


@router.get("/recommendations", response_model=list[RecipeRecommendationOut])
def recommend_recipes(
    product_id: str | None = Query(default=None),
    ingredient: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalar(select(Profile).where(Profile.user_id == current_user.id))
    allergies = {normalize_ingredient_name(a) for a in (profile.allergies if profile else []) if a.strip()}
    dietary_prefs = {d.strip().lower() for d in (profile.dietary_preferences if profile else []) if d.strip()}

    user_products = db.scalars(select(Product).where(Product.user_id == current_user.id)).all()
    available_map: dict[str, list[Product]] = {}
    expiring_norms: set[str] = set()
    for prod in user_products:
        _, freshness = compute_freshness(prod.expiration_date)
        if freshness == "expired":
            continue
        available_map.setdefault(prod.normalized_name, []).append(prod)
        if freshness == "expiring_soon":
            expiring_norms.add(prod.normalized_name)

    focus_norm: str | None = None
    if product_id:
        focus_prod = db.get(Product, product_id)
        if focus_prod and focus_prod.user_id == current_user.id:
            focus_norm = focus_prod.normalized_name
    elif ingredient:
        focus_norm = normalize_ingredient_name(ingredient)

    recipes = (
        db.scalars(
            select(Recipe)
            .options(joinedload(Recipe.ingredients))
            .where(or_(Recipe.is_public.is_(True), Recipe.author_id == current_user.id))
        )
        .unique()
        .all()
    )
    catalog_cats = {
        row.normalized_name: row.product_category.strip().lower()
        for row in db.scalars(select(IngredientCatalog)).all()
    }
    fav_ids = _favorite_ids(db, current_user)
    planned_ids = _planned_ids(db, current_user)
    results: list[RecipeRecommendationOut] = []

    for recipe in recipes:
        recipe_tags = {t.strip().lower() for t in (recipe.dietary_tags or [])}
        if dietary_prefs and not dietary_prefs.issubset(recipe_tags):
            continue

        ing_norms = {ing.normalized_name for ing in recipe.ingredients}
        if allergies and any(
            alg in ing_norm or ing_norm in alg or catalog_cats.get(ing_norm) == alg
            for alg in allergies
            for ing_norm in ing_norms
        ):
            continue

        if focus_norm and focus_norm not in ing_norms:
            continue

        required_ings = [ing for ing in recipe.ingredients if not ing.is_optional] or list(recipe.ingredients)
        matched: list[str] = []
        missing: list[str] = []
        expiring_matches: list[str] = []

        for ing in required_ings:
            fridge_hits = available_map.get(ing.normalized_name, [])
            is_matched = False
            if fridge_hits:
                req_qty, req_base = convert_to_base_unit(ing.quantity, ing.unit)
                compatible_hits = [
                    p_qty
                    for p in fridge_hits
                    for p_qty, p_base in [convert_to_base_unit(p.quantity, p.unit)]
                    if p_base == req_base
                ]
                if compatible_hits:
                    total_qty = sum(compatible_hits)
                    is_matched = total_qty >= req_qty
                else:
                    is_matched = True
            if is_matched:
                matched.append(ing.name)
                if ing.normalized_name in expiring_norms:
                    expiring_matches.append(ing.name)
            else:
                missing.append(ing.name)

        total_req = len(required_ings)
        match_pct = round((len(matched) / total_req) * 100) if total_req > 0 else 0
        if match_pct == 100:
            tier = "Ready to cook"
        elif len(missing) <= 2:
            tier = "Missing 1-2 ingredients"
        else:
            tier = "Partial match"

        if match_pct == 0 and not focus_norm:
            continue

        summary = _to_summary(recipe, fav_ids, planned_ids)
        results.append(
            RecipeRecommendationOut(
                **summary.model_dump(),
                match_percent=match_pct,
                tier=tier,
                matched_ingredients=matched,
                missing_ingredients=missing,
                uses_expiring_items=len(expiring_matches) > 0,
                expiring_matches=expiring_matches,
            )
        )

    results.sort(
        key=lambda r: (-r.match_percent, -len(r.expiring_matches), -r.average_rating, r.title.lower())
    )
    return results


@router.get("/my", response_model=list[RecipeSummaryOut])
def my_recipes(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recipes = db.scalars(
        select(Recipe).where(Recipe.author_id == current_user.id).order_by(Recipe.created_at.desc())
    ).all()
    fav_ids = _favorite_ids(db, current_user)
    planned_ids = _planned_ids(db, current_user)
    return [_to_summary(r, fav_ids, planned_ids) for r in recipes]


@router.get("", response_model=list[RecipeSummaryOut])
def list_recipes(
    search: str | None = Query(default=None),
    cuisine: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    category: str | None = Query(default=None),
    max_prep_time: int | None = Query(default=None, ge=1),
    max_calories: int | None = Query(default=None, ge=0),
    dietary: str | None = Query(default=None),
    sort: str = Query(default="rating"),
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    visibility = Recipe.is_public.is_(True)
    if current_user:
        visibility = or_(Recipe.is_public.is_(True), Recipe.author_id == current_user.id)

    stmt = select(Recipe).options(joinedload(Recipe.ingredients)).where(visibility)
    if cuisine:
        stmt = stmt.where(Recipe.cuisine.ilike(cuisine.strip()))
    if difficulty:
        stmt = stmt.where(Recipe.difficulty == difficulty.strip().upper())
    if category:
        stmt = stmt.where(Recipe.category.ilike(category.strip()))
    if max_prep_time is not None:
        stmt = stmt.where(Recipe.prep_time_minutes <= max_prep_time)
    if max_calories is not None:
        stmt = stmt.where(Recipe.calories <= max_calories)

    recipes = db.scalars(stmt).unique().all()

    if search:
        term = search.strip().lower()
        recipes = [
            r
            for r in recipes
            if term in r.title.lower()
            or term in r.description.lower()
            or any(term in ing.name.lower() for ing in r.ingredients)
        ]

    if dietary:
        tag = dietary.strip().lower()
        recipes = [r for r in recipes if tag in [t.lower() for t in (r.dietary_tags or [])]]

    if sort == "prepTime":
        recipes.sort(key=lambda r: r.prep_time_minutes)
    elif sort == "calories":
        recipes.sort(key=lambda r: r.calories)
    elif sort == "newest":
        recipes.sort(key=lambda r: r.created_at, reverse=True)
    else:
        recipes.sort(key=lambda r: (r.average_rating, r.ratings_count), reverse=True)

    fav_ids = _favorite_ids(db, current_user)
    planned_ids = _planned_ids(db, current_user)
    return [_to_summary(r, fav_ids, planned_ids) for r in recipes]


@router.get("/{recipe_id}", response_model=RecipeDetailOut)
def get_recipe_detail(
    recipe_id: str,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    recipe = db.scalar(
        select(Recipe)
        .options(
            joinedload(Recipe.ingredients),
            joinedload(Recipe.steps),
            joinedload(Recipe.reviews).joinedload(RecipeReview.user).joinedload(User.profile),
        )
        .where(Recipe.id == recipe_id)
    )
    if not recipe or (not recipe.is_public and (not current_user or recipe.author_id != current_user.id)):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    fridge_qty: dict[str, float] = {}
    expired_by_norm: dict[str, list[ExpiredProductMatchOut]] = {}
    if current_user:
        prods = db.scalars(
            select(Product)
            .where(Product.user_id == current_user.id)
            .order_by(Product.expiration_date.asc(), Product.name.asc())
        ).all()
        for p in prods:
            days, status_str = compute_freshness(p.expiration_date)
            if status_str != "expired":
                fridge_qty[p.normalized_name] = fridge_qty.get(p.normalized_name, 0.0) + p.quantity
            else:
                expired_by_norm.setdefault(p.normalized_name, []).append(
                    ExpiredProductMatchOut(
                        id=p.id,
                        name=p.name,
                        quantity=p.quantity,
                        unit=p.unit,
                        expiration_date=p.expiration_date,
                        days_expired=abs(days),
                    )
                )

    fav_ids = _favorite_ids(db, current_user)
    planned_ids = _planned_ids(db, current_user)
    summary = _to_summary(recipe, fav_ids, planned_ids)
    ings_out = [
        RecipeIngredientOut(
            id=ing.id,
            name=ing.name,
            normalized_name=ing.normalized_name,
            quantity=ing.quantity,
            unit=ing.unit,
            is_optional=ing.is_optional,
            in_fridge=ing.normalized_name in fridge_qty,
            available_quantity=fridge_qty.get(ing.normalized_name),
            expired_in_fridge=bool(expired_by_norm.get(ing.normalized_name)),
            expired_products=expired_by_norm.get(ing.normalized_name, []),
        )
        for ing in recipe.ingredients
    ]
    steps_out = [
        RecipeStepOut(
            id=s.id,
            step_number=s.step_number,
            instruction=s.instruction,
            timer_seconds=s.timer_seconds,
        )
        for s in sorted(recipe.steps, key=lambda st: st.step_number)
    ]
    reviews_out = [
        ReviewOut(
            id=rev.id,
            user_id=rev.user_id,
            author_name=(
                rev.user.profile.display_name
                if rev.user and rev.user.profile and rev.user.profile.display_name
                else (rev.user.email.split("@")[0] if rev.user else "Chef")
            ),
            recipe_id=rev.recipe_id,
            rating=rev.rating,
            comment=rev.comment,
            created_at=rev.created_at,
            updated_at=rev.updated_at,
        )
        for rev in sorted(recipe.reviews, key=lambda rv: rv.created_at, reverse=True)
    ]
    return RecipeDetailOut(
        **summary.model_dump(),
        ingredients=ings_out,
        steps=steps_out,
        reviews=reviews_out,
    )


def _resolve_lookup_ids(db: Session, cuisine_name: str, category_name: str):
    c_obj = db.scalar(select(Cuisine).where(Cuisine.name.ilike(cuisine_name.strip())))
    cat_obj = db.scalar(select(RecipeCategory).where(RecipeCategory.name.ilike(category_name.strip())))
    return (c_obj.id if c_obj else None), (cat_obj.id if cat_obj else None)


def _resolve_ingredient_id(db: Session, norm_name: str) -> str | None:
    cat_ing = db.scalar(select(IngredientCatalog).where(IngredientCatalog.normalized_name == norm_name))
    return cat_ing.id if cat_ing else None


@router.post("", response_model=RecipeDetailOut, status_code=status.HTTP_201_CREATED)
def create_recipe(
    payload: RecipeCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cuisine_name = payload.cuisine.strip()
    category_name = payload.category.strip()
    cuisine_id, category_id = _resolve_lookup_ids(db, cuisine_name, category_name)

    recipe = Recipe(
        author_id=current_user.id,
        cuisine_id=cuisine_id,
        category_id=category_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        image_url=payload.image_url,
        cuisine=cuisine_name,
        category=category_name,
        difficulty=payload.difficulty,
        prep_time_minutes=payload.prep_time_minutes,
        servings=payload.servings,
        calories=payload.calories,
        proteins=payload.proteins,
        fats=payload.fats,
        carbs=payload.carbs,
        dietary_tags=[t.strip().lower() for t in payload.dietary_tags if t.strip()],
        is_public=payload.is_public,
    )
    for ing in payload.ingredients:
        norm = normalize_ingredient_name(ing.name)
        recipe.ingredients.append(
            RecipeIngredient(
                ingredient_id=_resolve_ingredient_id(db, norm),
                name=ing.name.strip(),
                normalized_name=norm,
                quantity=ing.quantity,
                unit=ing.unit.strip(),
                is_optional=ing.is_optional,
            )
        )
    for idx, step in enumerate(sorted(payload.steps, key=lambda s: s.step_number), start=1):
        recipe.steps.append(
            RecipeStep(
                step_number=idx,
                instruction=step.instruction.strip(),
                timer_seconds=step.timer_seconds,
            )
        )
    db.add(recipe)
    db.commit()
    return get_recipe_detail(recipe.id, current_user, db)


@router.post("/{recipe_id}/cook", response_model=CookRecipeOut)
def cook_recipe(
    recipe_id: str,
    payload: CookRecipeRequest | None = Body(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = db.scalar(
        select(Recipe)
        .options(joinedload(Recipe.ingredients))
        .where(Recipe.id == recipe_id)
    )
    if not recipe or (not recipe.is_public and recipe.author_id != current_user.id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    allowed_expired_ids = set(payload.use_expired_product_ids if payload else [])
    user_products = db.scalars(
        select(Product)
        .where(Product.user_id == current_user.id)
        .order_by(Product.expiration_date.asc(), Product.name.asc())
    ).all()

    fresh_by_norm: dict[str, list[Product]] = {}
    expired_by_norm: dict[str, list[Product]] = {}
    for prod in user_products:
        _, freshness = compute_freshness(prod.expiration_date)
        if freshness == "expired":
            expired_by_norm.setdefault(prod.normalized_name, []).append(prod)
        else:
            fresh_by_norm.setdefault(prod.normalized_name, []).append(prod)

    deducted_items: list[CookDeductedItemOut] = []
    skipped_expired: list[str] = []
    skipped_expired_seen: set[str] = set()
    missing_or_insufficient: list[str] = []
    consumed_ids: set[str] = set()

    for ing in recipe.ingredients:
        req_qty, req_base = convert_to_base_unit(ing.quantity, ing.unit)
        expired_hits = expired_by_norm.get(ing.normalized_name, [])
        confirmed_expired = [p for p in expired_hits if p.id in allowed_expired_ids and p.id not in consumed_ids]
        unconfirmed_expired = [p for p in expired_hits if p.id not in allowed_expired_ids]
        for p in unconfirmed_expired:
            if p.id not in skipped_expired_seen:
                skipped_expired.append(p.name)
                skipped_expired_seen.add(p.id)

        fresh_hits = [p for p in fresh_by_norm.get(ing.normalized_name, []) if p.id not in consumed_ids]
        # Consume explicitly confirmed expired products first, then FIFO non-expired products
        candidates = confirmed_expired + fresh_hits

        remaining_base = req_qty
        for prod in candidates:
            if remaining_base <= 1e-6:
                break
            p_base_qty, p_base_unit = convert_to_base_unit(prod.quantity, prod.unit)
            if p_base_unit != req_base:
                continue

            was_expired = prod.id in allowed_expired_ids and compute_freshness(prod.expiration_date)[1] == "expired"
            if p_base_qty <= remaining_base + 1e-6:
                deducted_qty = round(prod.quantity, 3)
                remaining_base = max(0.0, remaining_base - p_base_qty)
                consumed_ids.add(prod.id)
                db.delete(prod)
                deducted_items.append(
                    CookDeductedItemOut(
                        product_name=prod.name,
                        deducted_quantity=deducted_qty,
                        unit=prod.unit,
                        remaining_quantity=0.0,
                        deleted=True,
                        was_expired=was_expired,
                    )
                )
            else:
                new_base_qty = p_base_qty - remaining_base
                deducted_qty = round(from_base_unit(remaining_base, req_base, prod.unit), 3)
                new_unit_qty = round(from_base_unit(new_base_qty, p_base_unit, prod.unit), 3)
                remaining_base = 0.0
                if new_unit_qty <= 0:
                    consumed_ids.add(prod.id)
                    db.delete(prod)
                    deducted_items.append(
                        CookDeductedItemOut(
                            product_name=prod.name,
                            deducted_quantity=round(prod.quantity, 3),
                            unit=prod.unit,
                            remaining_quantity=0.0,
                            deleted=True,
                            was_expired=was_expired,
                        )
                    )
                else:
                    prod.quantity = new_unit_qty
                    deducted_items.append(
                        CookDeductedItemOut(
                            product_name=prod.name,
                            deducted_quantity=deducted_qty,
                            unit=prod.unit,
                            remaining_quantity=new_unit_qty,
                            deleted=False,
                            was_expired=was_expired,
                        )
                    )

        if not ing.is_optional and remaining_base > 1e-6:
            missing_or_insufficient.append(ing.name)

    planned = db.get(PlannedRecipe, (current_user.id, recipe_id))
    removed_from_planned = False
    if planned:
        db.delete(planned)
        removed_from_planned = True

    db.commit()
    sync_user_notifications(db, current_user.id)

    parts = [f"Cooked '{recipe.title}'."]
    if deducted_items:
        parts.append(f"Deducted {len(deducted_items)} fridge item(s).")
    if removed_from_planned:
        parts.append("Removed from planned recipes.")
    if skipped_expired:
        parts.append(f"Skipped expired: {', '.join(skipped_expired)}.")
    if missing_or_insufficient:
        parts.append(f"Not enough in fridge: {', '.join(missing_or_insufficient)}.")

    return CookRecipeOut(
        recipe_id=recipe.id,
        recipe_title=recipe.title,
        removed_from_planned=removed_from_planned,
        deducted_items=deducted_items,
        skipped_expired=skipped_expired,
        missing_or_insufficient=missing_or_insufficient,
        message=" ".join(parts),
    )


@router.patch("/{recipe_id}", response_model=RecipeDetailOut)
def update_recipe(
    recipe_id: str,
    payload: RecipeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = db.scalar(
        select(Recipe)
        .options(joinedload(Recipe.ingredients), joinedload(Recipe.steps))
        .where(Recipe.id == recipe_id)
    )
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")
    if recipe.author_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to edit this recipe")

    for field in [
        "title",
        "description",
        "image_url",
        "cuisine",
        "category",
        "difficulty",
        "prep_time_minutes",
        "servings",
        "calories",
        "proteins",
        "fats",
        "carbs",
        "is_public",
    ]:
        val = getattr(payload, field)
        if val is not None:
            setattr(recipe, field, val.strip() if isinstance(val, str) else val)

    if payload.dietary_tags is not None:
        recipe.dietary_tags = [t.strip().lower() for t in payload.dietary_tags if t.strip()]

    cuisine_id, category_id = _resolve_lookup_ids(db, recipe.cuisine, recipe.category)
    recipe.cuisine_id = cuisine_id
    recipe.category_id = category_id

    if payload.ingredients is not None:
        recipe.ingredients.clear()
        db.flush()
        for ing in payload.ingredients:
            norm = normalize_ingredient_name(ing.name)
            recipe.ingredients.append(
                RecipeIngredient(
                    ingredient_id=_resolve_ingredient_id(db, norm),
                    name=ing.name.strip(),
                    normalized_name=norm,
                    quantity=ing.quantity,
                    unit=ing.unit.strip(),
                    is_optional=ing.is_optional,
                )
            )

    if payload.steps is not None:
        recipe.steps.clear()
        db.flush()
        for idx, step in enumerate(sorted(payload.steps, key=lambda s: s.step_number), start=1):
            recipe.steps.append(
                RecipeStep(
                    step_number=idx,
                    instruction=step.instruction.strip(),
                    timer_seconds=step.timer_seconds,
                )
            )

    db.commit()
    return get_recipe_detail(recipe.id, current_user, db)


@router.delete("/{recipe_id}")
def delete_recipe(
    recipe_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")
    if recipe.author_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this recipe")
    db.delete(recipe)
    db.commit()
    return {"message": "Recipe deleted", "id": recipe_id}
