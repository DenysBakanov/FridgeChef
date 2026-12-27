import re
from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .models import Recipe, RecipeReview

_PRESERVE_PLURAL = {
    "hummus", "couscous", "oats", "lentils", "noodles", "peas",
    "berries", "asparagus", "citrus", "molasses", "greens", "beans",
}


def normalize_ingredient_name(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9а-яіїєґ\s-]", " ", name.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return ""
    tokens = cleaned.split(" ")
    last = tokens[-1]
    if last not in _PRESERVE_PLURAL and len(last) > 3:
        if last.endswith("ies") and len(last) > 4:
            last = last[:-3] + "y"
        elif last.endswith(("oes", "ches", "shes", "xes", "ses")) and len(last) > 4:
            last = last[:-2]
        elif last.endswith("s") and not last.endswith("ss"):
            last = last[:-1]
    tokens[-1] = last
    return " ".join(tokens)


def convert_to_base_unit(quantity: float, unit: str) -> tuple[float, str]:
    unit_key = unit.strip().lower()
    if unit_key == "kg":
        return quantity * 1000.0, "g"
    if unit_key == "g":
        return quantity, "g"
    if unit_key == "l":
        return quantity * 1000.0, "ml"
    if unit_key == "ml":
        return quantity, "ml"
    return quantity, unit_key


def from_base_unit(quantity: float, base_unit: str, target_unit: str) -> float:
    base_key = base_unit.strip().lower()
    target_key = target_unit.strip().lower()
    if base_key == "g" and target_key == "kg":
        return quantity / 1000.0
    if base_key == "ml" and target_key == "l":
        return quantity / 1000.0
    return quantity


def compute_freshness(expiration_date: datetime, now: datetime | None = None) -> tuple[int, str]:
    ref = now or datetime.now(timezone.utc)
    if expiration_date.tzinfo is None:
        exp_utc = expiration_date.replace(tzinfo=timezone.utc)
    else:
        exp_utc = expiration_date.astimezone(timezone.utc)
    if ref.tzinfo is None:
        ref_utc = ref.replace(tzinfo=timezone.utc)
    else:
        ref_utc = ref.astimezone(timezone.utc)

    days = (exp_utc.date() - ref_utc.date()).days
    if days < 0:
        status = "expired"
    elif days <= 2:
        status = "expiring_soon"
    elif days <= 5:
        status = "warning"
    else:
        status = "fresh"
    return days, status


def recalculate_recipe_rating(db: Session, recipe_id: str) -> None:
    avg_val, cnt_val = db.execute(
        select(func.avg(RecipeReview.rating), func.count(RecipeReview.id)).where(
            RecipeReview.recipe_id == recipe_id
        )
    ).one()
    recipe = db.get(Recipe, recipe_id)
    if recipe is not None:
        recipe.average_rating = round(float(avg_val), 2) if avg_val is not None else 0.0
        recipe.ratings_count = int(cnt_val or 0)
