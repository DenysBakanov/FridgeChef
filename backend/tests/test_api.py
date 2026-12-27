from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import IngredientCatalog


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    return TestingSessionLocal


@pytest.fixture()
def client(session_factory):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_static_frontend_and_docs_served(client: TestClient):
    assert client.get("/api/health").status_code == 200
    assert client.get("/docs").status_code == 200
    idx = client.get("/")
    assert idx.status_code == 200
    assert "FridgeChef" in idx.text
    assert "/favicon.svg" in idx.text
    fav = client.get("/favicon.svg")
    assert fav.status_code == 200
    assert "image/svg+xml" in fav.headers["content-type"]
    css = client.get("/css/styles.css")
    assert css.status_code == 200
    assert '[data-theme="dark"]' in css.text
    app_js = client.get("/js/app.js")
    assert app_js.status_code == 200
    assert "toggleTheme" in app_js.text
    assert client.get("/api/catalog/cuisines").status_code == 200
    assert client.get("/api/catalog/categories").status_code == 200
    assert client.get("/api/catalog/ingredients").status_code == 200
    cat_all = client.get("/api/catalog/all")
    assert cat_all.status_code == 200
    assert set(cat_all.json().keys()) == {"cuisines", "categories", "ingredients"}


def test_full_user_workflow_stories_1_to_18(client: TestClient):
    # 1. Register & Login (#1, #2)
    reg = client.post(
        "/api/auth/register",
        json={"email": "chef@example.com", "password": "Password123!", "display_name": "Chef Test"},
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = _auth_headers(token)

    dup = client.post(
        "/api/auth/register",
        json={"email": "chef@example.com", "password": "Password123!"},
    )
    assert dup.status_code == 409

    login = client.post(
        "/api/auth/login",
        json={"email": "chef@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 200

    # 2. Profile & dietary/allergies (#3)
    prof = client.patch(
        "/api/profile",
        headers=headers,
        json={"display_name": "Updated Chef", "dietary_preferences": ["vegetarian"], "allergies": ["peanut"]},
    )
    assert prof.status_code == 200
    assert prof.json()["allergies"] == ["peanut"]

    # 3. Virtual Fridge CRUD & expiration sorting (#4, #5, #6, UC-01)
    soon = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    later = (datetime.now(timezone.utc) + timedelta(days=6)).isoformat()

    p1 = client.post(
        "/api/products",
        headers=headers,
        json={"name": "Eggs", "category": "Dairy", "quantity": 4, "unit": "pcs", "expiration_date": soon},
    )
    assert p1.status_code == 201
    assert p1.json()["freshness_status"] == "expiring_soon"

    p2 = client.post(
        "/api/products",
        headers=headers,
        json={"name": "Milk", "category": "Dairy", "quantity": 1, "unit": "l", "expiration_date": later},
    )
    assert p2.status_code == 201
    assert p2.json()["freshness_status"] == "fresh"

    fridge = client.get("/api/products", headers=headers).json()
    assert len(fridge) == 2
    assert fridge[0]["name"] == "Eggs"

    # Update & delete product (#5)
    p2_id = p2.json()["id"]
    upd = client.patch(f"/api/products/{p2_id}", headers=headers, json={"quantity": 2})
    assert upd.status_code == 200
    assert upd.json()["quantity"] == 2

    # 4. Expiration Notifications (#13, UC-03)
    notifs = client.get("/api/notifications", headers=headers)
    assert notifs.status_code == 200
    assert len(notifs.json()) == 1
    assert notifs.json()[0]["type"] == "EXPIRING_SOON"
    assert client.patch(f"/api/notifications/{notifs.json()[0]['id']}/read", headers=headers).status_code == 200

    # 5. Custom Recipes & UC-04 validation (#15, #18)
    bad_rec = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Incomplete",
            "description": "Missing ingredients and steps",
            "cuisine": "Test",
            "category": "Lunch",
            "difficulty": "EASY",
            "prep_time_minutes": 10,
            "calories": 100,
            "proteins": 5,
            "fats": 2,
            "carbs": 15,
            "ingredients": [],
            "steps": [],
        },
    )
    assert bad_rec.status_code == 422

    safe_rec = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Simple Scrambled Eggs",
            "description": "Quick breakfast omelette",
            "cuisine": "French",
            "category": "Breakfast",
            "difficulty": "EASY",
            "prep_time_minutes": 8,
            "servings": 1,
            "calories": 280,
            "proteins": 18,
            "fats": 20,
            "carbs": 3,
            "dietary_tags": ["vegetarian"],
            "ingredients": [
                {"name": "Egg", "quantity": 2, "unit": "pcs", "is_optional": False},
                {"name": "Butter", "quantity": 10, "unit": "g", "is_optional": False},
            ],
            "steps": [
                {"step_number": 1, "instruction": "Whisk eggs", "timer_seconds": 30},
                {"step_number": 2, "instruction": "Cook in butter", "timer_seconds": 120},
            ],
        },
    )
    assert safe_rec.status_code == 201
    safe_id = safe_rec.json()["id"]

    # Peanut recipe should be excluded due to profile allergy
    peanut_rec = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Peanut Egg Noodles",
            "description": "Contains allergen",
            "cuisine": "Asian",
            "category": "Dinner",
            "difficulty": "EASY",
            "prep_time_minutes": 15,
            "servings": 1,
            "calories": 450,
            "proteins": 20,
            "fats": 18,
            "carbs": 50,
            "dietary_tags": ["vegetarian"],
            "ingredients": [
                {"name": "Egg", "quantity": 2, "unit": "pcs", "is_optional": False},
                {"name": "Peanut", "quantity": 30, "unit": "g", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Toss everything", "timer_seconds": 60}],
        },
    )
    assert peanut_rec.status_code == 201

    # 6. Recipe Recommendations, Search & Filters (#7, #8, #9, #16, UC-02)
    recs = client.get("/api/recipes/recommendations", headers=headers).json()
    assert len(recs) == 1
    assert recs[0]["id"] == safe_id
    assert recs[0]["match_percent"] == 50
    assert recs[0]["uses_expiring_items"] is True
    assert recs[0]["missing_ingredients"] == ["Butter"]

    search_res = client.get("/api/recipes?search=Scrambled&max_prep_time=10", headers=headers).json()
    assert len(search_res) == 1

    # 7. Smart Shopping List & Share (#10, #11, #12, UC-02, UC-05)
    gen = client.post(f"/api/shopping-list/from-recipe/{safe_id}", headers=headers)
    assert gen.status_code == 200
    assert gen.json()["already_have_all"] is False
    assert len(gen.json()["added_items"]) == 1
    butter_item_id = gen.json()["added_items"][0]["id"]

    share = client.get("/api/shopping-list/share", headers=headers).json()
    assert share["empty"] is False
    assert "Butter" in share["text"]
    assert "http" not in share["text"].lower()
    assert "telegram_url" not in share
    assert "viber_url" not in share

    assert client.patch(
        f"/api/shopping-list/{butter_item_id}",
        headers=headers,
        json={"is_checked": True},
    ).status_code == 200
    assert client.delete("/api/shopping-list/checked", headers=headers).json()["deleted_count"] == 1

    # 8. Favorites (#14) & Reviews/Ratings (#17, UC-06)
    assert client.post(f"/api/favorites/{safe_id}", headers=headers).status_code == 201
    assert len(client.get("/api/favorites", headers=headers).json()) == 1

    rev = client.post(
        f"/api/recipes/{safe_id}/reviews",
        headers=headers,
        json={"rating": 5, "comment": "Super fluffy!"},
    )
    assert rev.status_code == 201
    detail = client.get(f"/api/recipes/{safe_id}", headers=headers).json()
    assert detail["average_rating"] == 5.0
    assert detail["ratings_count"] == 1


def test_unified_ingredient_catalog_linking_and_category_allergies(client: TestClient, session_factory):
    with session_factory() as db:
        db.add_all([
            IngredientCatalog(name="Egg", normalized_name="egg", product_category="Dairy", default_unit="pcs"),
            IngredientCatalog(name="Butter", normalized_name="butter", product_category="Dairy", default_unit="g"),
            IngredientCatalog(name="Salmon", normalized_name="salmon", product_category="Fish", default_unit="g"),
            IngredientCatalog(name="Tomato", normalized_name="tomato", product_category="Vegetables", default_unit="g"),
        ])
        db.commit()

    reg = client.post(
        "/api/auth/register",
        json={"email": "catalog@example.com", "password": "Password123!", "display_name": "Catalog User"},
    )
    assert reg.status_code == 201
    headers = _auth_headers(reg.json()["access_token"])

    cat_map = {item["normalized_name"]: item for item in client.get("/api/catalog/ingredients").json()}
    later = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()

    # Fridge product resolves ingredient_id from normalized catalog name ("Eggs" -> "egg")
    prod = client.post(
        "/api/products",
        headers=headers,
        json={"name": "Eggs", "category": "Dairy", "quantity": 6, "unit": "pcs", "expiration_date": later},
    )
    assert prod.status_code == 201
    assert prod.json()["ingredient_id"] == cat_map["egg"]["id"]

    # Direct shopping item resolves ingredient_id & infers category from catalog
    shop_item = client.post(
        "/api/shopping-list",
        headers=headers,
        json={"name": "Salmon", "quantity": 200, "unit": "g"},
    )
    assert shop_item.status_code == 201
    assert shop_item.json()["ingredient_id"] == cat_map["salmon"]["id"]
    assert shop_item.json()["category"] == "Fish"

    # Recipes: one with Butter (Dairy), one with Tomato only (Vegetables)
    butter_rec = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Buttered Eggs",
            "description": "Eggs cooked in butter",
            "cuisine": "French",
            "category": "Breakfast",
            "difficulty": "EASY",
            "prep_time_minutes": 5,
            "calories": 220,
            "proteins": 12,
            "fats": 18,
            "carbs": 1,
            "ingredients": [
                {"name": "Egg", "quantity": 2, "unit": "pcs", "is_optional": False},
                {"name": "Butter", "quantity": 15, "unit": "g", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Cook eggs in butter", "timer_seconds": 60}],
        },
    )
    assert butter_rec.status_code == 201

    # Generating shopping item from recipe inherits ingredient_id
    gen = client.post(f"/api/shopping-list/from-recipe/{butter_rec.json()['id']}", headers=headers)
    assert gen.status_code == 200
    assert gen.json()["added_items"][0]["ingredient_id"] == cat_map["butter"]["id"]

    # Tomato recipe shares Egg from fridge (Tomato+Egg -> Dairy butter NOT present, so safe under "dairy" allergy!)
    tomato_rec = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Fresh Tomato & Egg Salad",
            "description": "Tomatoes with boiled eggs",
            "cuisine": "Mediterranean",
            "category": "Salad",
            "difficulty": "EASY",
            "prep_time_minutes": 5,
            "calories": 150,
            "proteins": 8,
            "fats": 6,
            "carbs": 12,
            "ingredients": [
                {"name": "Tomato", "quantity": 200, "unit": "g", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Slice tomatoes", "timer_seconds": 60}],
        },
    )
    assert tomato_rec.status_code == 201

    # Add Tomato to fridge so Fresh Tomato & Egg Salad has >0% match
    prod2 = client.post(
        "/api/products",
        headers=headers,
        json={"name": "Tomato", "category": "Vegetables", "quantity": 300, "unit": "g", "expiration_date": later},
    )
    assert prod2.status_code == 201
    assert prod2.json()["ingredient_id"] == cat_map["tomato"]["id"]

    # Setting allergy = "dairy" excludes recipe containing Butter (product_category="Dairy")
    client.patch("/api/profile", headers=headers, json={"allergies": ["dairy"]})
    recs = client.get("/api/recipes/recommendations", headers=headers).json()
    titles = [r["title"] for r in recs]
    assert "Buttered Eggs" not in titles
    assert "Fresh Tomato & Egg Salad" in titles

    # Move checked shopping items to Virtual Fridge atomically
    custom_item = client.post(
        "/api/shopping-list",
        headers=headers,
        json={"name": "Olive Oil", "quantity": 500, "unit": "ml"},
    )
    assert custom_item.status_code == 201
    olive_id = custom_item.json()["id"]

    checked_resp = client.patch(
        f"/api/shopping-list/{olive_id}",
        headers=headers,
        json={"is_checked": True},
    )
    assert checked_resp.status_code == 200

    # Check butter_item generated earlier is still unchecked in list; generate again cleanly
    gen2 = client.post(f"/api/shopping-list/from-recipe/{butter_rec.json()['id']}", headers=headers)
    assert gen2.status_code == 200
    butter_shop_id = gen2.json()["added_items"][0]["id"]
    client.patch(f"/api/shopping-list/{butter_shop_id}", headers=headers, json={"is_checked": True})

    # Keep another item unchecked
    unchecked_item = client.post(
        "/api/shopping-list",
        headers=headers,
        json={"name": "Pasta", "quantity": 400, "unit": "g"},
    )
    assert unchecked_item.status_code == 201

    move_res = client.post(
        "/api/shopping-list/move-checked-to-fridge",
        headers=headers,
        json={"default_expiration_days": 10},
    )
    assert move_res.status_code == 200
    move_data = move_res.json()
    assert move_data["moved_count"] == 2
    assert set(move_data["deleted_ids"]) == {olive_id, butter_shop_id}
    moved_butter = next(p for p in move_data["added_products"] if p["normalized_name"] == "butter")
    assert moved_butter["category"] == "Dairy"
    assert moved_butter["ingredient_id"] == cat_map["butter"]["id"]

    remaining_shopping = client.get("/api/shopping-list", headers=headers).json()
    assert {i["name"] for i in remaining_shopping} == {"Pasta", "Salmon"}

    fridge_names = {p["normalized_name"] for p in client.get("/api/products", headers=headers).json()}
    assert {"olive oil", "butter"}.issubset(fridge_names)


def test_us6_us7_edge_cases_unit_conversion_expiry_and_sorting(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"email": "edge@example.com", "password": "Password123!", "display_name": "Edge Tester"},
    )
    assert reg.status_code == 201
    headers = _auth_headers(reg.json()["access_token"])

    # Empty fridge returns no recommendations
    assert client.get("/api/recipes/recommendations", headers=headers).json() == []

    # Recipe requiring 50 ml Milk and 0.5 kg Chicken Breast
    rec = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Creamy Chicken Pot",
            "description": "Tests kg<->g and l<->ml unit conversion",
            "cuisine": "Ukrainian",
            "category": "Dinner",
            "difficulty": "EASY",
            "prep_time_minutes": 25,
            "calories": 420,
            "proteins": 38,
            "fats": 18,
            "carbs": 12,
            "ingredients": [
                {"name": "Milk", "quantity": 50, "unit": "ml", "is_optional": False},
                {"name": "Chicken Breast", "quantity": 0.5, "unit": "kg", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Simmer together", "timer_seconds": 600}],
        },
    )
    assert rec.status_code == 201
    rec_id = rec.json()["id"]

    # Expired product only (Yogurt expired yesterday) -> excluded from recommendations
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    client.post(
        "/api/products",
        headers=headers,
        json={"name": "Milk", "category": "Dairy", "quantity": 1, "unit": "l", "expiration_date": yesterday},
    )
    assert client.get("/api/recipes/recommendations", headers=headers).json() == []

    # Fresh Milk (1 l satisfies 50 ml) + insufficient Chicken Breast (50 g < 0.5 kg)
    same_day = (datetime.now(timezone.utc) + timedelta(days=3)).replace(hour=12, minute=0, second=0, microsecond=0).isoformat()
    client.post(
        "/api/products",
        headers=headers,
        json={"name": "Milk", "category": "Dairy", "quantity": 1, "unit": "l", "expiration_date": same_day},
    )
    client.post(
        "/api/products",
        headers=headers,
        json={"name": "Chicken Breast", "category": "Meat", "quantity": 50, "unit": "g", "expiration_date": same_day},
    )

    recs = client.get("/api/recipes/recommendations", headers=headers).json()
    assert len(recs) == 1
    assert recs[0]["match_percent"] == 50
    assert recs[0]["matched_ingredients"] == ["Milk"]
    assert recs[0]["missing_ingredients"] == ["Chicken Breast"]
    assert recs[0]["tier"] == "Missing 1-2 ingredients"

    # Shopping list diff converts units properly: 0.5 kg - 50 g = 0.45 kg
    gen = client.post(f"/api/shopping-list/from-recipe/{rec_id}", headers=headers)
    assert gen.status_code == 200
    assert gen.json()["already_have_all"] is False
    added = gen.json()["added_items"]
    assert len(added) == 1
    assert added[0]["name"] == "Chicken Breast"
    assert added[0]["unit"] == "kg"
    assert added[0]["quantity"] == pytest.approx(0.45, abs=0.001)

    # Deterministic secondary sort by name when expiration dates match
    same_day_items = [p["name"] for p in client.get("/api/products", headers=headers).json() if p["freshness_status"] != "expired"]
    assert same_day_items == ["Chicken Breast", "Milk"]


def test_planned_recipes_cook_deduction_expired_confirm_bulk_delete_and_select_all(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"email": "planner@example.com", "password": "Password123!", "display_name": "Planner Chef"},
    )
    assert reg.status_code == 201
    headers = _auth_headers(reg.json()["access_token"])

    fresh_day = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    exp_day = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()

    # Stock fridge: 6 Eggs (fresh), 0.5 l Milk (fresh), 200 g Yogurt (expired)
    client.post(
        "/api/products",
        headers=headers,
        json={"name": "Eggs", "category": "Dairy", "quantity": 6, "unit": "pcs", "expiration_date": fresh_day},
    )
    milk_prod = client.post(
        "/api/products",
        headers=headers,
        json={"name": "Milk", "category": "Dairy", "quantity": 0.5, "unit": "l", "expiration_date": fresh_day},
    ).json()
    yogurt_prod = client.post(
        "/api/products",
        headers=headers,
        json={"name": "Yogurt", "category": "Dairy", "quantity": 200, "unit": "g", "expiration_date": exp_day},
    ).json()
    client.post(
        "/api/products",
        headers=headers,
        json={"name": "Old Bread", "category": "Grains", "quantity": 2, "unit": "slices", "expiration_date": exp_day},
    )

    # Recipe A: 3 Eggs, 200 ml Milk, 100 g Butter
    rec_a = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Plan Omelette A",
            "description": "Breakfast A",
            "cuisine": "French",
            "category": "Breakfast",
            "difficulty": "EASY",
            "prep_time_minutes": 10,
            "calories": 300,
            "proteins": 18,
            "fats": 20,
            "carbs": 5,
            "ingredients": [
                {"name": "Egg", "quantity": 3, "unit": "pcs", "is_optional": False},
                {"name": "Milk", "quantity": 200, "unit": "ml", "is_optional": False},
                {"name": "Butter", "quantity": 100, "unit": "g", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Cook omelette"}],
        },
    ).json()

    # Recipe B: 4 Eggs, 500 ml Milk, 200 g Tomato
    rec_b = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Plan Frittata B",
            "description": "Dinner B",
            "cuisine": "Italian",
            "category": "Dinner",
            "difficulty": "EASY",
            "prep_time_minutes": 20,
            "calories": 400,
            "proteins": 24,
            "fats": 22,
            "carbs": 12,
            "ingredients": [
                {"name": "Egg", "quantity": 4, "unit": "pcs", "is_optional": False},
                {"name": "Milk", "quantity": 500, "unit": "ml", "is_optional": False},
                {"name": "Tomato", "quantity": 200, "unit": "g", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Bake frittata"}],
        },
    ).json()

    # Recipe C: uses expired Yogurt (100 g) + fresh Milk (100 ml)
    rec_c = client.post(
        "/api/recipes",
        headers=headers,
        json={
            "title": "Yogurt Shake C",
            "description": "Uses yogurt and milk",
            "cuisine": "Ukrainian",
            "category": "Drink",
            "difficulty": "EASY",
            "prep_time_minutes": 5,
            "calories": 200,
            "proteins": 10,
            "fats": 6,
            "carbs": 20,
            "ingredients": [
                {"name": "Yogurt", "quantity": 100, "unit": "g", "is_optional": False},
                {"name": "Milk", "quantity": 100, "unit": "ml", "is_optional": False},
            ],
            "steps": [{"step_number": 1, "instruction": "Blend"}],
        },
    ).json()

    # 1. Plan A and B, verify is_planned=True
    assert client.post(f"/api/planned-recipes/{rec_a['id']}", headers=headers).status_code == 201
    assert client.post(f"/api/planned-recipes/{rec_b['id']}", headers=headers).status_code == 201
    planned = client.get("/api/planned-recipes", headers=headers).json()
    assert {r["id"] for r in planned} == {rec_a["id"], rec_b["id"]}
    assert client.get(f"/api/recipes/{rec_a['id']}", headers=headers).json()["is_planned"] is True

    # 2. Aggregated shopping list across A + B:
    #    Eggs: 3+4=7 pcs, have 6 -> need 1 pcs
    #    Milk: 200+500=700 ml, have 500 ml (0.5 l) -> need 200 ml
    #    Butter: need 100 g; Tomato: need 200 g
    gen = client.post("/api/shopping-list/from-planned", headers=headers)
    assert gen.status_code == 200
    assert gen.json()["planned_count"] == 2
    by_norm = {i["normalized_name"]: i for i in gen.json()["added_items"]}
    assert by_norm["egg"]["quantity"] == pytest.approx(1.0)
    assert by_norm["milk"]["quantity"] == pytest.approx(200.0)
    assert by_norm["butter"]["quantity"] == pytest.approx(100.0)
    assert by_norm["tomato"]["quantity"] == pytest.approx(200.0)

    # 3. Select All / Unselect All in shopping list
    sel_all = client.patch("/api/shopping-list/check-all", headers=headers, json={"is_checked": True})
    assert sel_all.status_code == 200
    assert all(i["is_checked"] for i in client.get("/api/shopping-list", headers=headers).json())
    unsel_all = client.patch("/api/shopping-list/check-all", headers=headers, json={"is_checked": False})
    assert unsel_all.status_code == 200
    assert not any(i["is_checked"] for i in client.get("/api/shopping-list", headers=headers).json())

    # 4. Share list contains plain text only, NO URLs
    share = client.get("/api/shopping-list/share", headers=headers).json()
    assert "http" not in share["text"].lower()
    assert "telegram_url" not in share and "viber_url" not in share

    # 5. Cancel plan (DELETE /api/planned-recipes/{id}) leaves fridge untouched
    assert client.delete(f"/api/planned-recipes/{rec_a['id']}", headers=headers).status_code == 200
    assert client.get(f"/api/products/{milk_prod['id']}", headers=headers).json()["quantity"] == pytest.approx(0.5)
    assert {r["id"] for r in client.get("/api/planned-recipes", headers=headers).json()} == {rec_b["id"]}

    # 6. Plan C -> verify expired_in_fridge exposed in recipe detail
    client.post(f"/api/planned-recipes/{rec_c['id']}", headers=headers)
    detail_c = client.get(f"/api/recipes/{rec_c['id']}", headers=headers).json()
    yog_ing = next(i for i in detail_c["ingredients"] if i["normalized_name"] == "yogurt")
    assert yog_ing["expired_in_fridge"] is True
    assert yog_ing["expired_products"][0]["id"] == yogurt_prod["id"]

    # 7. Cook C WITHOUT confirming expired Yogurt -> Milk deducted (0.5 l -> 0.4 l), Yogurt stays 200 g, removed from planned
    cook1 = client.post(f"/api/recipes/{rec_c['id']}/cook", headers=headers, json={"use_expired_product_ids": []})
    assert cook1.status_code == 200
    c1 = cook1.json()
    assert c1["removed_from_planned"] is True
    assert "Yogurt" in c1["skipped_expired"]
    assert client.get(f"/api/products/{milk_prod['id']}", headers=headers).json()["quantity"] == pytest.approx(0.4)
    assert client.get(f"/api/products/{yogurt_prod['id']}", headers=headers).json()["quantity"] == pytest.approx(200.0)

    # 8. Re-plan C and cook WITH confirming expired Yogurt -> Yogurt deducted (200 g -> 100 g), Milk (0.4 l -> 0.3 l)
    client.post(f"/api/planned-recipes/{rec_c['id']}", headers=headers)
    cook2 = client.post(
        f"/api/recipes/{rec_c['id']}/cook",
        headers=headers,
        json={"use_expired_product_ids": [yogurt_prod["id"]]},
    )
    assert cook2.status_code == 200
    assert cook2.json()["removed_from_planned"] is True
    assert client.get(f"/api/products/{milk_prod['id']}", headers=headers).json()["quantity"] == pytest.approx(0.3)
    assert client.get(f"/api/products/{yogurt_prod['id']}", headers=headers).json()["quantity"] == pytest.approx(100.0)

    # 9. Bulk delete all expired products in one click (removes Yogurt + Old Bread, keeps Eggs + Milk)
    del_exp = client.delete("/api/products/expired", headers=headers)
    assert del_exp.status_code == 200
    assert del_exp.json()["deleted_count"] == 2
    remaining_names = {p["name"] for p in client.get("/api/products", headers=headers).json()}
    assert remaining_names == {"Eggs", "Milk"}


