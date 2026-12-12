from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from app.database import SessionLocal
from app.models import (
    Cuisine,
    FavoriteRecipe,
    IngredientCatalog,
    Product,
    Profile,
    Recipe,
    RecipeCategory,
    RecipeIngredient,
    RecipeReview,
    RecipeStep,
    ShoppingListItem,
    User,
)
from app.routers.notifications import sync_user_notifications
from app.security import hash_password
from app.utils import normalize_ingredient_name, recalculate_recipe_rating

CUISINES = [
    ("Ukrainian", "Eastern Europe"),
    ("Italian", "Southern Europe"),
    ("French", "Western Europe"),
    ("Mediterranean", "Mediterranean"),
    ("Asian", "Asia"),
    ("Japanese", "East Asia"),
    ("Thai", "Southeast Asia"),
    ("Indian", "South Asia"),
    ("Mexican", "North America"),
    ("American", "North America"),
    ("Georgian", "Caucasus"),
    ("Greek", "Southern Europe"),
    ("Spanish", "Southern Europe"),
    ("Middle Eastern", "Middle East"),
]

RECIPE_CATEGORIES = [
    "Breakfast",
    "Lunch",
    "Dinner",
    "Soup",
    "Salad",
    "Dessert",
    "Appetizer",
    "Snack",
    "Main Course",
    "Side Dish",
    "Baking",
    "Drink",
]

CATALOG_INGREDIENTS = [
    ("Egg", "Dairy", "pcs"),
    ("Milk", "Dairy", "ml"),
    ("Butter", "Dairy", "g"),
    ("Cream", "Dairy", "ml"),
    ("Cottage Cheese", "Dairy", "g"),
    ("Feta Cheese", "Dairy", "g"),
    ("Mozzarella", "Dairy", "g"),
    ("Parmesan Cheese", "Dairy", "g"),
    ("Cheddar Cheese", "Dairy", "g"),
    ("Suluguni Cheese", "Dairy", "g"),
    ("Yogurt", "Dairy", "g"),
    ("Sour Cream", "Dairy", "g"),
    ("Tomato", "Vegetables", "g"),
    ("Potato", "Vegetables", "g"),
    ("Carrot", "Vegetables", "pcs"),
    ("Onion", "Vegetables", "pcs"),
    ("Garlic", "Vegetables", "cloves"),
    ("Cabbage", "Vegetables", "g"),
    ("Beetroot", "Vegetables", "pcs"),
    ("Cucumber", "Vegetables", "g"),
    ("Spinach", "Vegetables", "g"),
    ("Broccoli", "Vegetables", "g"),
    ("Bell Pepper", "Vegetables", "pcs"),
    ("Zucchini", "Vegetables", "pcs"),
    ("Mushroom", "Vegetables", "g"),
    ("Corn", "Vegetables", "g"),
    ("Green Peas", "Vegetables", "g"),
    ("Eggplant", "Vegetables", "pcs"),
    ("Celery", "Vegetables", "pcs"),
    ("Parsley", "Vegetables", "g"),
    ("Cilantro", "Vegetables", "g"),
    ("Dill", "Vegetables", "g"),
    ("Basil", "Vegetables", "g"),
    ("Green Onion", "Vegetables", "g"),
    ("Avocado", "Fruits", "pcs"),
    ("Banana", "Fruits", "pcs"),
    ("Apple", "Fruits", "pcs"),
    ("Lemon", "Fruits", "pcs"),
    ("Lime", "Fruits", "pcs"),
    ("Berries", "Fruits", "g"),
    ("Strawberry", "Fruits", "g"),
    ("Orange", "Fruits", "pcs"),
    ("Mango", "Fruits", "pcs"),
    ("Chicken Breast", "Meat", "g"),
    ("Ground Beef", "Meat", "g"),
    ("Bacon", "Meat", "g"),
    ("Pork Tenderloin", "Meat", "g"),
    ("Turkey Fillet", "Meat", "g"),
    ("Salmon", "Fish", "g"),
    ("Tuna", "Fish", "g"),
    ("Shrimp", "Fish", "g"),
    ("Cod Fillet", "Fish", "g"),
    ("Pasta", "Grains", "g"),
    ("Rice", "Grains", "g"),
    ("Oats", "Grains", "g"),
    ("Bread", "Grains", "slices"),
    ("Tortilla", "Grains", "pcs"),
    ("Flour", "Grains", "g"),
    ("Lentils", "Grains", "g"),
    ("Chickpeas", "Grains", "g"),
    ("Buckwheat", "Grains", "g"),
    ("Rice Noodles", "Grains", "g"),
    ("Nori Sheets", "Grains", "pcs"),
    ("Olive Oil", "Pantry", "tbsp"),
    ("Vegetable Oil", "Pantry", "tbsp"),
    ("Soy Sauce", "Pantry", "tbsp"),
    ("Tomato Paste", "Pantry", "tbsp"),
    ("Coconut Milk", "Pantry", "ml"),
    ("Honey", "Pantry", "tbsp"),
    ("Sugar", "Pantry", "g"),
    ("Cocoa Powder", "Pantry", "g"),
    ("Olives", "Pantry", "g"),
    ("Tahini", "Pantry", "tbsp"),
    ("Walnuts", "Pantry", "g"),
    ("Peanuts", "Pantry", "g"),
    ("Paprika", "Pantry", "tsp"),
    ("Cinnamon", "Pantry", "tsp"),
    ("Ginger", "Pantry", "g"),
    ("Mint", "Vegetables", "g"),
]

RECIPES = [
    {
        "title": "Classic Herb Omelette",
        "description": "Fluffy pan-cooked omelette with milk, butter, and fresh herbs.",
        "cuisine": "French",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 10,
        "servings": 1,
        "calories": 320,
        "proteins": 21,
        "fats": 24,
        "carbs": 3,
        "dietary_tags": ["vegetarian", "gluten-free", "high-protein"],
        "ingredients": [
            {"name": "Egg", "quantity": 3, "unit": "pcs"},
            {"name": "Milk", "quantity": 50, "unit": "ml"},
            {"name": "Butter", "quantity": 15, "unit": "g"},
            {"name": "Parsley", "quantity": 5, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Whisk eggs with milk and a pinch of salt until frothy.", "timer_seconds": 45},
            {"instruction": "Melt butter in a non-stick skillet over medium-low heat.", "timer_seconds": 30},
            {"instruction": "Pour in eggs, fold gently as they set, and serve warm.", "timer_seconds": 150},
        ],
    },
    {
        "title": "Ukrainian Borscht",
        "description": "Rich ruby beetroot soup with cabbage, potatoes, carrots, and garlic.",
        "cuisine": "Ukrainian",
        "category": "Soup",
        "difficulty": "MEDIUM",
        "prep_time_minutes": 55,
        "servings": 4,
        "calories": 240,
        "proteins": 9,
        "fats": 8,
        "carbs": 34,
        "dietary_tags": ["vegetarian", "vegan", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Beetroot", "quantity": 2, "unit": "pcs"},
            {"name": "Potato", "quantity": 3, "unit": "pcs"},
            {"name": "Carrot", "quantity": 1, "unit": "pcs"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Cabbage", "quantity": 250, "unit": "g"},
            {"name": "Tomato Paste", "quantity": 2, "unit": "tbsp"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Dice potatoes and shred cabbage; simmer in 1.8 L water.", "timer_seconds": 600},
            {"instruction": "Saute grated beetroot, carrot, onion, and tomato paste until tender.", "timer_seconds": 480},
            {"instruction": "Combine vegetables in the pot, season, and simmer gently.", "timer_seconds": 600},
            {"instruction": "Stir in crushed garlic, rest 10 minutes, and serve.", "timer_seconds": 300},
        ],
    },
    {
        "title": "Garlic Butter Chicken Pasta",
        "description": "Tender chicken breast tossed with pasta, garlic, spinach, and parmesan.",
        "cuisine": "Italian",
        "category": "Dinner",
        "difficulty": "EASY",
        "prep_time_minutes": 25,
        "servings": 2,
        "calories": 590,
        "proteins": 42,
        "fats": 21,
        "carbs": 56,
        "dietary_tags": ["high-protein"],
        "ingredients": [
            {"name": "Chicken Breast", "quantity": 300, "unit": "g"},
            {"name": "Pasta", "quantity": 200, "unit": "g"},
            {"name": "Garlic", "quantity": 3, "unit": "cloves"},
            {"name": "Butter", "quantity": 25, "unit": "g"},
            {"name": "Spinach", "quantity": 80, "unit": "g"},
            {"name": "Parmesan Cheese", "quantity": 40, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Boil salted water and cook pasta until al dente.", "timer_seconds": 540},
            {"instruction": "Sear seasoned diced chicken breast in a skillet until golden.", "timer_seconds": 360},
            {"instruction": "Add butter, minced garlic, spinach, cooked pasta, and toss.", "timer_seconds": 180},
        ],
    },
    {
        "title": "Creamy Tomato Basil Soup",
        "description": "Velvety roasted tomato soup finished with cream and fresh basil.",
        "cuisine": "Mediterranean",
        "category": "Soup",
        "difficulty": "EASY",
        "prep_time_minutes": 30,
        "servings": 2,
        "calories": 280,
        "proteins": 7,
        "fats": 16,
        "carbs": 28,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Tomato", "quantity": 500, "unit": "g"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Olive Oil", "quantity": 2, "unit": "tbsp"},
            {"name": "Cream", "quantity": 100, "unit": "ml"},
        ],
        "steps": [
            {"instruction": "Saute chopped onion and garlic in olive oil until translucent.", "timer_seconds": 240},
            {"instruction": "Add diced tomatoes and simmer until soft.", "timer_seconds": 600},
            {"instruction": "Blend smooth, stir in cream, and warm through.", "timer_seconds": 120},
        ],
    },
    {
        "title": "Avocado Egg Toast",
        "description": "Crisp whole-grain toast topped with mashed avocado and poached or fried egg.",
        "cuisine": "American",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 10,
        "servings": 1,
        "calories": 360,
        "proteins": 15,
        "fats": 22,
        "carbs": 26,
        "dietary_tags": ["vegetarian", "dairy-free"],
        "ingredients": [
            {"name": "Bread", "quantity": 2, "unit": "slices"},
            {"name": "Avocado", "quantity": 1, "unit": "pcs"},
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Lemon", "quantity": 0.5, "unit": "pcs", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Toast bread slices until crisp and golden.", "timer_seconds": 120},
            {"instruction": "Mash ripe avocado with lemon juice and salt.", "timer_seconds": 60},
            {"instruction": "Fry or poach eggs, layer over avocado toast, and season.", "timer_seconds": 180},
        ],
    },
    {
        "title": "Vegetable Fried Rice",
        "description": "Quick wok-tossed rice with eggs, carrots, peas, and soy sauce.",
        "cuisine": "Asian",
        "category": "Dinner",
        "difficulty": "EASY",
        "prep_time_minutes": 20,
        "servings": 2,
        "calories": 430,
        "proteins": 14,
        "fats": 12,
        "carbs": 65,
        "dietary_tags": ["vegetarian", "dairy-free"],
        "ingredients": [
            {"name": "Rice", "quantity": 250, "unit": "g"},
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Carrot", "quantity": 1, "unit": "pcs"},
            {"name": "Green Peas", "quantity": 80, "unit": "g"},
            {"name": "Soy Sauce", "quantity": 2, "unit": "tbsp"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
        ],
        "steps": [
            {"instruction": "Stir-fry diced carrot and garlic in a hot wok for 3 minutes.", "timer_seconds": 180},
            {"instruction": "Scramble beaten eggs directly in the wok.", "timer_seconds": 90},
            {"instruction": "Add cooked rice, peas, and soy sauce; toss on high heat.", "timer_seconds": 180},
        ],
    },
    {
        "title": "Greek Village Salad",
        "description": "Crisp cucumbers, ripe tomatoes, red onion, olives, and feta cheese.",
        "cuisine": "Greek",
        "category": "Salad",
        "difficulty": "EASY",
        "prep_time_minutes": 12,
        "servings": 2,
        "calories": 290,
        "proteins": 10,
        "fats": 22,
        "carbs": 14,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Tomato", "quantity": 250, "unit": "g"},
            {"name": "Cucumber", "quantity": 150, "unit": "g"},
            {"name": "Feta Cheese", "quantity": 100, "unit": "g"},
            {"name": "Onion", "quantity": 0.5, "unit": "pcs"},
            {"name": "Olive Oil", "quantity": 2, "unit": "tbsp"},
            {"name": "Olives", "quantity": 50, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Chop tomatoes, cucumbers, and thinly slice red onion.", "timer_seconds": 240},
            {"instruction": "Toss vegetables with olive oil and oregano.", "timer_seconds": 60},
            {"instruction": "Top with crumbled feta cheese and olives before serving.", "timer_seconds": 30},
        ],
    },
    {
        "title": "Banana Oat Pancakes",
        "description": "Naturally sweet blender pancakes made with oats, banana, milk, and eggs.",
        "cuisine": "American",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 15,
        "servings": 2,
        "calories": 340,
        "proteins": 13,
        "fats": 9,
        "carbs": 54,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Banana", "quantity": 2, "unit": "pcs"},
            {"name": "Oats", "quantity": 100, "unit": "g"},
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Milk", "quantity": 100, "unit": "ml"},
        ],
        "steps": [
            {"instruction": "Blend bananas, oats, eggs, and milk until smooth.", "timer_seconds": 60},
            {"instruction": "Cook small ladles on a lightly oiled pan until bubbles form.", "timer_seconds": 180},
            {"instruction": "Flip and cook the second side until golden brown.", "timer_seconds": 120},
        ],
    },
    {
        "title": "Chicken Stir-Fry with Broccoli",
        "description": "Savory seared chicken and crisp broccoli florets in a garlic-soy glaze.",
        "cuisine": "Asian",
        "category": "Main Course",
        "difficulty": "EASY",
        "prep_time_minutes": 22,
        "servings": 2,
        "calories": 410,
        "proteins": 38,
        "fats": 14,
        "carbs": 32,
        "dietary_tags": ["dairy-free", "high-protein"],
        "ingredients": [
            {"name": "Chicken Breast", "quantity": 300, "unit": "g"},
            {"name": "Broccoli", "quantity": 250, "unit": "g"},
            {"name": "Soy Sauce", "quantity": 3, "unit": "tbsp"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Rice", "quantity": 150, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Cook rice according to package instructions.", "timer_seconds": 720},
            {"instruction": "Sear sliced chicken in a hot wok until browned.", "timer_seconds": 300},
            {"instruction": "Add broccoli florets, garlic, and soy sauce; stir-fry until crisp-tender.", "timer_seconds": 240},
        ],
    },
    {
        "title": "Syrnyky Cottage Cheese Pancakes",
        "description": "Traditional Ukrainian pan-fried sweet farmer cheese patties.",
        "cuisine": "Ukrainian",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 20,
        "servings": 2,
        "calories": 380,
        "proteins": 24,
        "fats": 15,
        "carbs": 36,
        "dietary_tags": ["vegetarian", "high-protein"],
        "ingredients": [
            {"name": "Cottage Cheese", "quantity": 300, "unit": "g"},
            {"name": "Egg", "quantity": 1, "unit": "pcs"},
            {"name": "Flour", "quantity": 60, "unit": "g"},
            {"name": "Sugar", "quantity": 2, "unit": "tbsp"},
            {"name": "Butter", "quantity": 20, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Mix cottage cheese, egg, sugar, and flour into a soft dough.", "timer_seconds": 120},
            {"instruction": "Shape into small thick patties and dust lightly with flour.", "timer_seconds": 120},
            {"instruction": "Pan-fry in butter over medium heat for 3-4 minutes per side.", "timer_seconds": 420},
        ],
    },
    {
        "title": "Mushroom Risotto",
        "description": "Creamy Italian arborio rice slow-cooked with sauteed mushrooms and onion.",
        "cuisine": "Italian",
        "category": "Main Course",
        "difficulty": "HARD",
        "prep_time_minutes": 40,
        "servings": 2,
        "calories": 480,
        "proteins": 14,
        "fats": 16,
        "carbs": 68,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Rice", "quantity": 200, "unit": "g"},
            {"name": "Mushroom", "quantity": 250, "unit": "g"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Butter", "quantity": 30, "unit": "g"},
            {"name": "Parmesan Cheese", "quantity": 40, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Saute sliced mushrooms and onion in half the butter.", "timer_seconds": 300},
            {"instruction": "Toast rice 2 minutes, then add warm broth ladle by ladle while stirring.", "timer_seconds": 1080},
            {"instruction": "Fold in remaining butter and parmesan cheese until glossy.", "timer_seconds": 90},
        ],
    },
    {
        "title": "Chickpea Spinach Curry",
        "description": "Fragrant plant-based coconut curry simmered with chickpeas and baby spinach.",
        "cuisine": "Indian",
        "category": "Dinner",
        "difficulty": "EASY",
        "prep_time_minutes": 25,
        "servings": 2,
        "calories": 440,
        "proteins": 16,
        "fats": 19,
        "carbs": 52,
        "dietary_tags": ["vegetarian", "vegan", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Chickpeas", "quantity": 240, "unit": "g"},
            {"name": "Spinach", "quantity": 100, "unit": "g"},
            {"name": "Tomato", "quantity": 200, "unit": "g"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Coconut Milk", "quantity": 200, "unit": "ml"},
        ],
        "steps": [
            {"instruction": "Saute onion and garlic with curry spices for 3 minutes.", "timer_seconds": 180},
            {"instruction": "Add diced tomatoes, chickpeas, and coconut milk; simmer 12 minutes.", "timer_seconds": 720},
            {"instruction": "Stir in fresh spinach until wilted and serve.", "timer_seconds": 90},
        ],
    },
    {
        "title": "Salmon & Roasted Vegetables",
        "description": "Oven-baked salmon fillet with tender bell peppers, broccoli, and lemon.",
        "cuisine": "Mediterranean",
        "category": "Main Course",
        "difficulty": "MEDIUM",
        "prep_time_minutes": 30,
        "servings": 2,
        "calories": 510,
        "proteins": 39,
        "fats": 28,
        "carbs": 22,
        "dietary_tags": ["gluten-free", "dairy-free", "high-protein"],
        "ingredients": [
            {"name": "Salmon", "quantity": 320, "unit": "g"},
            {"name": "Broccoli", "quantity": 200, "unit": "g"},
            {"name": "Bell Pepper", "quantity": 1, "unit": "pcs"},
            {"name": "Olive Oil", "quantity": 2, "unit": "tbsp"},
            {"name": "Lemon", "quantity": 1, "unit": "pcs"},
        ],
        "steps": [
            {"instruction": "Toss chopped vegetables with olive oil on a baking tray.", "timer_seconds": 180},
            {"instruction": "Place seasoned salmon fillets with lemon slices on top.", "timer_seconds": 60},
            {"instruction": "Bake at 200 C until salmon flakes easily.", "timer_seconds": 900},
        ],
    },
    {
        "title": "Beef Tacos",
        "description": "Spiced ground beef in warm tortillas with tomato salsa and shredded cheese.",
        "cuisine": "Mexican",
        "category": "Dinner",
        "difficulty": "EASY",
        "prep_time_minutes": 20,
        "servings": 2,
        "calories": 520,
        "proteins": 31,
        "fats": 24,
        "carbs": 44,
        "dietary_tags": ["high-protein"],
        "ingredients": [
            {"name": "Ground Beef", "quantity": 280, "unit": "g"},
            {"name": "Tortilla", "quantity": 4, "unit": "pcs"},
            {"name": "Tomato", "quantity": 150, "unit": "g"},
            {"name": "Onion", "quantity": 0.5, "unit": "pcs"},
            {"name": "Cheddar Cheese", "quantity": 60, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Brown ground beef with diced onion and taco spices.", "timer_seconds": 360},
            {"instruction": "Warm tortillas in a dry skillet for 30 seconds each.", "timer_seconds": 120},
            {"instruction": "Assemble tacos with diced tomato and cheddar cheese.", "timer_seconds": 90},
        ],
    },
    {
        "title": "Caprese Sandwich",
        "description": "Crusty bread layered with mozzarella, ripe tomatoes, basil, and olive oil.",
        "cuisine": "Italian",
        "category": "Lunch",
        "difficulty": "EASY",
        "prep_time_minutes": 8,
        "servings": 1,
        "calories": 390,
        "proteins": 18,
        "fats": 19,
        "carbs": 36,
        "dietary_tags": ["vegetarian"],
        "ingredients": [
            {"name": "Bread", "quantity": 2, "unit": "slices"},
            {"name": "Mozzarella", "quantity": 100, "unit": "g"},
            {"name": "Tomato", "quantity": 120, "unit": "g"},
            {"name": "Olive Oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Slice mozzarella and tomatoes into even rounds.", "timer_seconds": 90},
            {"instruction": "Layer onto crusty bread, drizzle olive oil, and toast if desired.", "timer_seconds": 120},
        ],
    },
    {
        "title": "Tuna Salad Bowl",
        "description": "High-protein salad with canned tuna, boiled eggs, cucumber, and corn.",
        "cuisine": "American",
        "category": "Salad",
        "difficulty": "EASY",
        "prep_time_minutes": 15,
        "servings": 1,
        "calories": 350,
        "proteins": 34,
        "fats": 16,
        "carbs": 18,
        "dietary_tags": ["gluten-free", "dairy-free", "high-protein"],
        "ingredients": [
            {"name": "Tuna", "quantity": 150, "unit": "g"},
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Cucumber", "quantity": 100, "unit": "g"},
            {"name": "Corn", "quantity": 80, "unit": "g"},
            {"name": "Olive Oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Hard-boil eggs for 9 minutes, cool, and quarter.", "timer_seconds": 540},
            {"instruction": "Toss drained tuna, diced cucumber, corn, eggs, and olive oil.", "timer_seconds": 120},
        ],
    },
    {
        "title": "Shakshuka Skillet",
        "description": "Eggs poached in a spiced tomato, bell pepper, and garlic sauce.",
        "cuisine": "Middle Eastern",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 22,
        "servings": 2,
        "calories": 330,
        "proteins": 18,
        "fats": 20,
        "carbs": 19,
        "dietary_tags": ["vegetarian", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Egg", "quantity": 4, "unit": "pcs"},
            {"name": "Tomato", "quantity": 400, "unit": "g"},
            {"name": "Bell Pepper", "quantity": 1, "unit": "pcs"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Olive Oil", "quantity": 2, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Saute onion, bell pepper, and garlic in olive oil.", "timer_seconds": 300},
            {"instruction": "Add crushed tomatoes and simmer into a thick sauce.", "timer_seconds": 420},
            {"instruction": "Make wells, crack in eggs, cover, and cook until whites set.", "timer_seconds": 300},
        ],
    },
    {
        "title": "Garlic Roasted Potatoes",
        "description": "Crispy golden oven-roasted potato wedges with garlic and olive oil.",
        "cuisine": "American",
        "category": "Side Dish",
        "difficulty": "EASY",
        "prep_time_minutes": 35,
        "servings": 2,
        "calories": 310,
        "proteins": 6,
        "fats": 11,
        "carbs": 48,
        "dietary_tags": ["vegetarian", "vegan", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Potato", "quantity": 500, "unit": "g"},
            {"name": "Garlic", "quantity": 3, "unit": "cloves"},
            {"name": "Olive Oil", "quantity": 2, "unit": "tbsp"},
            {"name": "Parsley", "quantity": 10, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Cut potatoes into wedges and toss with olive oil, salt, and garlic.", "timer_seconds": 180},
            {"instruction": "Roast at 210 C until crisp and golden, flipping halfway.", "timer_seconds": 1500},
        ],
    },
    {
        "title": "Cheese Quesadilla",
        "description": "Crispy folded flour tortilla stuffed with melted cheddar and bell peppers.",
        "cuisine": "Mexican",
        "category": "Snack",
        "difficulty": "EASY",
        "prep_time_minutes": 12,
        "servings": 1,
        "calories": 460,
        "proteins": 20,
        "fats": 24,
        "carbs": 40,
        "dietary_tags": ["vegetarian"],
        "ingredients": [
            {"name": "Tortilla", "quantity": 2, "unit": "pcs"},
            {"name": "Cheddar Cheese", "quantity": 90, "unit": "g"},
            {"name": "Bell Pepper", "quantity": 0.5, "unit": "pcs"},
            {"name": "Onion", "quantity": 0.25, "unit": "pcs", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Fill tortilla with shredded cheddar and diced bell pepper.", "timer_seconds": 60},
            {"instruction": "Toast in a skillet 2-3 minutes per side until cheese melts.", "timer_seconds": 300},
        ],
    },
    {
        "title": "Berry Yogurt Parfait",
        "description": "Layered yogurt, rolled oats, honey, and fresh mixed berries.",
        "cuisine": "American",
        "category": "Snack",
        "difficulty": "EASY",
        "prep_time_minutes": 5,
        "servings": 1,
        "calories": 270,
        "proteins": 14,
        "fats": 6,
        "carbs": 41,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Yogurt", "quantity": 200, "unit": "g"},
            {"name": "Oats", "quantity": 40, "unit": "g"},
            {"name": "Berries", "quantity": 100, "unit": "g"},
            {"name": "Honey", "quantity": 1, "unit": "tbsp", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Layer yogurt, berries, and oats in a bowl or glass.", "timer_seconds": 90},
            {"instruction": "Drizzle with honey and serve chilled.", "timer_seconds": 30},
        ],
    },
    {
        "title": "Pasta Carbonara",
        "description": "Classic Roman pasta coated in a silky egg, parmesan, and bacon emulsion.",
        "cuisine": "Italian",
        "category": "Dinner",
        "difficulty": "MEDIUM",
        "prep_time_minutes": 20,
        "servings": 2,
        "calories": 640,
        "proteins": 27,
        "fats": 28,
        "carbs": 68,
        "dietary_tags": ["high-protein"],
        "ingredients": [
            {"name": "Pasta", "quantity": 220, "unit": "g"},
            {"name": "Egg", "quantity": 3, "unit": "pcs"},
            {"name": "Bacon", "quantity": 120, "unit": "g"},
            {"name": "Parmesan Cheese", "quantity": 60, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Cook pasta in salted water until al dente; reserve pasta water.", "timer_seconds": 540},
            {"instruction": "Crisp diced bacon in a skillet, then remove from direct heat.", "timer_seconds": 300},
            {"instruction": "Whisk eggs with parmesan and toss rapidly with hot pasta.", "timer_seconds": 120},
        ],
    },
    {
        "title": "Lentil Vegetable Soup",
        "description": "Hearty red lentil soup simmered with carrots, onions, tomatoes, and garlic.",
        "cuisine": "Mediterranean",
        "category": "Soup",
        "difficulty": "EASY",
        "prep_time_minutes": 30,
        "servings": 3,
        "calories": 290,
        "proteins": 16,
        "fats": 6,
        "carbs": 44,
        "dietary_tags": ["vegetarian", "vegan", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Lentils", "quantity": 180, "unit": "g"},
            {"name": "Carrot", "quantity": 1, "unit": "pcs"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Tomato", "quantity": 150, "unit": "g"},
            {"name": "Olive Oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Saute chopped onion and carrot in olive oil.", "timer_seconds": 240},
            {"instruction": "Add rinsed lentils, tomato, and 1 L water; simmer until tender.", "timer_seconds": 1200},
        ],
    },
    {
        "title": "Apple Cinnamon Oatmeal",
        "description": "Warm creamy milk oatmeal cooked with diced apple and cinnamon.",
        "cuisine": "American",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 12,
        "servings": 1,
        "calories": 310,
        "proteins": 11,
        "fats": 7,
        "carbs": 52,
        "dietary_tags": ["vegetarian"],
        "ingredients": [
            {"name": "Oats", "quantity": 60, "unit": "g"},
            {"name": "Milk", "quantity": 250, "unit": "ml"},
            {"name": "Apple", "quantity": 1, "unit": "pcs"},
            {"name": "Honey", "quantity": 1, "unit": "tsp", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Simmer oats and milk in a small saucepan over medium-low heat.", "timer_seconds": 360},
            {"instruction": "Fold in diced apple and cinnamon; cook 2 more minutes.", "timer_seconds": 120},
        ],
    },
    {
        "title": "Baked Zucchini Boats",
        "description": "Halved zucchini stuffed with savory tomatoes, garlic, and melted mozzarella.",
        "cuisine": "Mediterranean",
        "category": "Lunch",
        "difficulty": "MEDIUM",
        "prep_time_minutes": 30,
        "servings": 2,
        "calories": 260,
        "proteins": 15,
        "fats": 14,
        "carbs": 18,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Zucchini", "quantity": 2, "unit": "pcs"},
            {"name": "Tomato", "quantity": 150, "unit": "g"},
            {"name": "Mozzarella", "quantity": 100, "unit": "g"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Olive Oil", "quantity": 1, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Halve zucchinis lengthwise and scoop out centers.", "timer_seconds": 180},
            {"instruction": "Fill with chopped tomato, garlic, olive oil, and top with mozzarella.", "timer_seconds": 120},
            {"instruction": "Bake at 190 C until zucchini is tender and cheese bubbles.", "timer_seconds": 1080},
        ],
    },
    {
        "title": "Classic Chocolate Mug Cake",
        "description": "Quick 5-minute warm chocolate cake made with pantry staples.",
        "cuisine": "American",
        "category": "Dessert",
        "difficulty": "EASY",
        "prep_time_minutes": 5,
        "servings": 1,
        "calories": 390,
        "proteins": 8,
        "fats": 16,
        "carbs": 54,
        "dietary_tags": ["vegetarian"],
        "ingredients": [
            {"name": "Flour", "quantity": 40, "unit": "g"},
            {"name": "Sugar", "quantity": 30, "unit": "g"},
            {"name": "Cocoa Powder", "quantity": 15, "unit": "g"},
            {"name": "Milk", "quantity": 60, "unit": "ml"},
            {"name": "Butter", "quantity": 15, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Whisk dry ingredients in a microwave-safe mug, then stir in milk and butter.", "timer_seconds": 90},
            {"instruction": "Microwave on high for 60-75 seconds until set.", "timer_seconds": 70},
        ],
    },
    # 10 additional rich recipes across remaining cuisines and categories
    {
        "title": "Adjarian Khachapuri",
        "description": "Iconic Georgian boat-shaped cheese bread topped with melted butter and a runny egg yolk.",
        "cuisine": "Georgian",
        "category": "Baking",
        "difficulty": "MEDIUM",
        "prep_time_minutes": 45,
        "servings": 2,
        "calories": 680,
        "proteins": 28,
        "fats": 32,
        "carbs": 68,
        "dietary_tags": ["vegetarian"],
        "ingredients": [
            {"name": "Flour", "quantity": 280, "unit": "g"},
            {"name": "Milk", "quantity": 140, "unit": "ml"},
            {"name": "Suluguni Cheese", "quantity": 220, "unit": "g"},
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Butter", "quantity": 25, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Knead soft dough from flour and warm milk; let rise 20 minutes.", "timer_seconds": 1200},
            {"instruction": "Shape into a boat, fill with grated cheese, and bake at 220 C for 14 minutes.", "timer_seconds": 840},
            {"instruction": "Crack an egg in the center, bake 3 minutes more, and finish with butter.", "timer_seconds": 180},
        ],
    },
    {
        "title": "Spanish Garlic Shrimp (Gambas al Ajillo)",
        "description": "Sizzling shrimp infused with olive oil, sliced garlic, paprika, and fresh parsley.",
        "cuisine": "Spanish",
        "category": "Appetizer",
        "difficulty": "EASY",
        "prep_time_minutes": 12,
        "servings": 2,
        "calories": 310,
        "proteins": 29,
        "fats": 20,
        "carbs": 4,
        "dietary_tags": ["gluten-free", "dairy-free", "high-protein"],
        "ingredients": [
            {"name": "Shrimp", "quantity": 300, "unit": "g"},
            {"name": "Garlic", "quantity": 4, "unit": "cloves"},
            {"name": "Olive Oil", "quantity": 3, "unit": "tbsp"},
            {"name": "Paprika", "quantity": 1, "unit": "tsp"},
            {"name": "Parsley", "quantity": 10, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Gently warm sliced garlic and paprika in olive oil until fragrant.", "timer_seconds": 90},
            {"instruction": "Add peeled shrimp and sear 2 minutes per side until pink.", "timer_seconds": 240},
        ],
    },
    {
        "title": "Japanese Teriyaki Salmon Bowl",
        "description": "Glazed pan-seared salmon over steamed rice with crisp cucumber and nori.",
        "cuisine": "Japanese",
        "category": "Main Course",
        "difficulty": "EASY",
        "prep_time_minutes": 25,
        "servings": 2,
        "calories": 540,
        "proteins": 36,
        "fats": 20,
        "carbs": 52,
        "dietary_tags": ["dairy-free", "high-protein"],
        "ingredients": [
            {"name": "Salmon", "quantity": 300, "unit": "g"},
            {"name": "Rice", "quantity": 200, "unit": "g"},
            {"name": "Soy Sauce", "quantity": 3, "unit": "tbsp"},
            {"name": "Honey", "quantity": 1, "unit": "tbsp"},
            {"name": "Cucumber", "quantity": 100, "unit": "g"},
            {"name": "Nori Sheets", "quantity": 2, "unit": "pcs", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Steam rice until fluffy.", "timer_seconds": 720},
            {"instruction": "Sear salmon fillets skin-side down, then brush with soy-honey glaze.", "timer_seconds": 360},
            {"instruction": "Serve over rice with sliced cucumber and crumbled nori.", "timer_seconds": 60},
        ],
    },
    {
        "title": "Thai Coconut Chicken Soup (Tom Kha)",
        "description": "Aromatic Thai coconut soup with chicken, mushrooms, ginger, and lime.",
        "cuisine": "Thai",
        "category": "Soup",
        "difficulty": "MEDIUM",
        "prep_time_minutes": 25,
        "servings": 2,
        "calories": 380,
        "proteins": 27,
        "fats": 24,
        "carbs": 14,
        "dietary_tags": ["gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Chicken Breast", "quantity": 250, "unit": "g"},
            {"name": "Coconut Milk", "quantity": 350, "unit": "ml"},
            {"name": "Mushroom", "quantity": 150, "unit": "g"},
            {"name": "Ginger", "quantity": 20, "unit": "g"},
            {"name": "Lime", "quantity": 1, "unit": "pcs"},
            {"name": "Cilantro", "quantity": 10, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Simmer coconut milk with sliced ginger for 5 minutes.", "timer_seconds": 300},
            {"instruction": "Add sliced chicken and mushrooms; cook until tender.", "timer_seconds": 480},
            {"instruction": "Finish with fresh lime juice and cilantro.", "timer_seconds": 60},
        ],
    },
    {
        "title": "Classic Chickpea Hummus",
        "description": "Creamy Middle Eastern dip blended from chickpeas, tahini, lemon, garlic, and olive oil.",
        "cuisine": "Middle Eastern",
        "category": "Appetizer",
        "difficulty": "EASY",
        "prep_time_minutes": 10,
        "servings": 4,
        "calories": 210,
        "proteins": 8,
        "fats": 12,
        "carbs": 20,
        "dietary_tags": ["vegetarian", "vegan", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Chickpeas", "quantity": 250, "unit": "g"},
            {"name": "Tahini", "quantity": 2, "unit": "tbsp"},
            {"name": "Lemon", "quantity": 1, "unit": "pcs"},
            {"name": "Garlic", "quantity": 1, "unit": "cloves"},
            {"name": "Olive Oil", "quantity": 2, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Blend chickpeas, tahini, lemon juice, and garlic until smooth.", "timer_seconds": 120},
            {"instruction": "Swirl into a shallow bowl and drizzle with olive oil.", "timer_seconds": 30},
        ],
    },
    {
        "title": "Ukrainian Buckwheat with Mushrooms",
        "description": "Nutty toasted buckwheat groats tossed with caramelized onions and mushrooms.",
        "cuisine": "Ukrainian",
        "category": "Side Dish",
        "difficulty": "EASY",
        "prep_time_minutes": 25,
        "servings": 2,
        "calories": 340,
        "proteins": 12,
        "fats": 10,
        "carbs": 52,
        "dietary_tags": ["vegetarian", "vegan", "gluten-free", "dairy-free"],
        "ingredients": [
            {"name": "Buckwheat", "quantity": 180, "unit": "g"},
            {"name": "Mushroom", "quantity": 200, "unit": "g"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Vegetable Oil", "quantity": 2, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Simmer rinsed buckwheat in salted water until tender.", "timer_seconds": 900},
            {"instruction": "Saute diced onion and mushrooms in oil until golden, then fold into buckwheat.", "timer_seconds": 360},
        ],
    },
    {
        "title": "Strawberry Mint Smoothie",
        "description": "Refreshing chilled smoothie blended with strawberries, banana, yogurt, and mint.",
        "cuisine": "American",
        "category": "Drink",
        "difficulty": "EASY",
        "prep_time_minutes": 5,
        "servings": 1,
        "calories": 230,
        "proteins": 9,
        "fats": 3,
        "carbs": 44,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Strawberry", "quantity": 150, "unit": "g"},
            {"name": "Banana", "quantity": 1, "unit": "pcs"},
            {"name": "Yogurt", "quantity": 150, "unit": "g"},
            {"name": "Mint", "quantity": 5, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Blend strawberries, banana, yogurt, and mint until velvety.", "timer_seconds": 60},
        ],
    },
    {
        "title": "Varenyky with Potato & Onion",
        "description": "Classic Ukrainian boiled dumplings stuffed with creamy mashed potato and golden onion.",
        "cuisine": "Ukrainian",
        "category": "Dinner",
        "difficulty": "HARD",
        "prep_time_minutes": 50,
        "servings": 3,
        "calories": 420,
        "proteins": 11,
        "fats": 12,
        "carbs": 68,
        "dietary_tags": ["vegetarian"],
        "ingredients": [
            {"name": "Flour", "quantity": 300, "unit": "g"},
            {"name": "Potato", "quantity": 400, "unit": "g"},
            {"name": "Onion", "quantity": 1, "unit": "pcs"},
            {"name": "Butter", "quantity": 30, "unit": "g"},
            {"name": "Sour Cream", "quantity": 80, "unit": "g", "is_optional": True},
        ],
        "steps": [
            {"instruction": "Boil and mash potatoes; mix with sauteed onion.", "timer_seconds": 900},
            {"instruction": "Roll dough, cut circles, fill with potato, and seal edges.", "timer_seconds": 600},
            {"instruction": "Boil in salted water until they float, then toss with butter.", "timer_seconds": 300},
        ],
    },
    {
        "title": "Baked Cod with Lemon & Spinach",
        "description": "Flaky white cod fillet roasted over garlic spinach with fresh lemon.",
        "cuisine": "Mediterranean",
        "category": "Main Course",
        "difficulty": "EASY",
        "prep_time_minutes": 20,
        "servings": 2,
        "calories": 290,
        "proteins": 35,
        "fats": 12,
        "carbs": 8,
        "dietary_tags": ["gluten-free", "dairy-free", "high-protein"],
        "ingredients": [
            {"name": "Cod Fillet", "quantity": 320, "unit": "g"},
            {"name": "Spinach", "quantity": 120, "unit": "g"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Lemon", "quantity": 1, "unit": "pcs"},
            {"name": "Olive Oil", "quantity": 1.5, "unit": "tbsp"},
        ],
        "steps": [
            {"instruction": "Place spinach and minced garlic in a baking dish with olive oil.", "timer_seconds": 90},
            {"instruction": "Top with cod fillets and lemon slices; bake at 200 C for 14 minutes.", "timer_seconds": 840},
        ],
    },
    {
        "title": "Spinach & Egg Breakfast Quesadilla",
        "description": "Quick protein-rich tortilla folded with scrambled eggs, spinach, and cheddar.",
        "cuisine": "Mexican",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 10,
        "servings": 1,
        "calories": 410,
        "proteins": 24,
        "fats": 22,
        "carbs": 29,
        "dietary_tags": ["vegetarian", "high-protein"],
        "ingredients": [
            {"name": "Tortilla", "quantity": 1, "unit": "pcs"},
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Spinach", "quantity": 50, "unit": "g"},
            {"name": "Cheddar Cheese", "quantity": 45, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Scramble eggs with fresh spinach in a warm skillet.", "timer_seconds": 150},
            {"instruction": "Fill tortilla with eggs and cheddar, fold, and crisp on both sides.", "timer_seconds": 180},
        ],
    },
]

DEMO_CUSTOM_RECIPES = [
    {
        "title": "Demo Quick Tomato Egg Skillet",
        "description": "Personal custom breakfast recipe using fridge tomatoes, eggs, and garlic.",
        "cuisine": "Ukrainian",
        "category": "Breakfast",
        "difficulty": "EASY",
        "prep_time_minutes": 12,
        "servings": 1,
        "calories": 295,
        "proteins": 17,
        "fats": 19,
        "carbs": 12,
        "dietary_tags": ["vegetarian", "gluten-free"],
        "ingredients": [
            {"name": "Egg", "quantity": 2, "unit": "pcs"},
            {"name": "Tomato", "quantity": 150, "unit": "g"},
            {"name": "Garlic", "quantity": 1, "unit": "cloves"},
            {"name": "Butter", "quantity": 10, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Saute diced tomato and garlic in butter for 4 minutes.", "timer_seconds": 240},
            {"instruction": "Crack in eggs, cover, and cook 3 minutes.", "timer_seconds": 180},
        ],
    },
    {
        "title": "Demo Creamy Spinach Chicken",
        "description": "Custom quick weeknight dinner with chicken breast, garlic, and spinach.",
        "cuisine": "Italian",
        "category": "Dinner",
        "difficulty": "EASY",
        "prep_time_minutes": 20,
        "servings": 2,
        "calories": 440,
        "proteins": 40,
        "fats": 24,
        "carbs": 10,
        "dietary_tags": ["gluten-free", "high-protein"],
        "ingredients": [
            {"name": "Chicken Breast", "quantity": 300, "unit": "g"},
            {"name": "Spinach", "quantity": 100, "unit": "g"},
            {"name": "Garlic", "quantity": 2, "unit": "cloves"},
            {"name": "Butter", "quantity": 20, "unit": "g"},
        ],
        "steps": [
            {"instruction": "Sear seasoned chicken strips in butter until golden.", "timer_seconds": 360},
            {"instruction": "Toss in garlic and spinach until wilted.", "timer_seconds": 120},
        ],
    },
]


def seed() -> None:
    db = SessionLocal()
    try:
        # 1. Seed lookup tables
        cuisine_map: dict[str, Cuisine] = {}
        for name, region in CUISINES:
            obj = db.scalar(select(Cuisine).where(Cuisine.name == name))
            if not obj:
                obj = Cuisine(name=name, region=region)
                db.add(obj)
                db.flush()
            cuisine_map[name] = obj

        category_map: dict[str, RecipeCategory] = {}
        for name in RECIPE_CATEGORIES:
            obj = db.scalar(select(RecipeCategory).where(RecipeCategory.name == name))
            if not obj:
                obj = RecipeCategory(name=name)
                db.add(obj)
                db.flush()
            category_map[name] = obj

        ing_catalog_map: dict[str, IngredientCatalog] = {}
        for name, prod_cat, unit in CATALOG_INGREDIENTS:
            norm = normalize_ingredient_name(name)
            obj = db.scalar(select(IngredientCatalog).where(IngredientCatalog.normalized_name == norm))
            if not obj:
                obj = IngredientCatalog(
                    name=name,
                    normalized_name=norm,
                    product_category=prod_cat,
                    default_unit=unit,
                )
                db.add(obj)
                db.flush()
            ing_catalog_map[norm] = obj

        # 2. Seed users & profiles
        users_spec = [
            ("demo@fridgechef.com", "Demo1234!", "Alex Chef", [], []),
            ("maria@fridgechef.com", "ChefPass123!", "Maria Kovalenko", ["vegetarian"], ["peanut"]),
            ("dmytro@fridgechef.com", "ChefPass123!", "Dmytro Bondar", ["high-protein"], []),
            ("olena@fridgechef.com", "ChefPass123!", "Olena Melnyk", ["gluten-free"], ["milk"]),
        ]
        user_map: dict[str, User] = {}
        for email, pwd, disp, diet, algs in users_spec:
            u = db.scalar(select(User).where(User.email == email))
            if not u:
                u = User(email=email, password_hash=hash_password(pwd), role="USER")
                u.profile = Profile(
                    display_name=disp,
                    dietary_preferences=diet,
                    allergies=algs,
                )
                db.add(u)
                db.flush()
            user_map[email] = u

        demo_user = user_map["demo@fridgechef.com"]

        # 3. Seed fridge products across users
        now = datetime.now(timezone.utc)
        user_products_seed = {
            "demo@fridgechef.com": [
                ("Milk", "Dairy", 1, "l", 1),
                ("Eggs", "Dairy", 6, "pcs", 2),
                ("Spinach", "Vegetables", 120, "g", 2),
                ("Tomatoes", "Vegetables", 500, "g", 3),
                ("Chicken Breast", "Meat", 450, "g", 4),
                ("Butter", "Dairy", 200, "g", 10),
                ("Garlic", "Vegetables", 6, "cloves", 14),
                ("Pasta", "Grains", 400, "g", 90),
                ("Onion", "Vegetables", 3, "pcs", 12),
                ("Cheddar Cheese", "Dairy", 180, "g", 5),
                ("Rice", "Grains", 500, "g", 180),
                ("Olive Oil", "Pantry", 15, "tbsp", 120),
                ("Bread", "Grains", 4, "slices", 1),
                ("Yogurt", "Dairy", 200, "g", -1),
            ],
            "maria@fridgechef.com": [
                ("Beetroot", "Vegetables", 3, "pcs", 6),
                ("Potato", "Vegetables", 800, "g", 14),
                ("Carrot", "Vegetables", 4, "pcs", 9),
                ("Cottage Cheese", "Dairy", 400, "g", 2),
                ("Oats", "Grains", 500, "g", 120),
            ],
            "dmytro@fridgechef.com": [
                ("Salmon", "Fish", 350, "g", 1),
                ("Broccoli", "Vegetables", 300, "g", 3),
                ("Shrimp", "Fish", 300, "g", 2),
                ("Ground Beef", "Meat", 500, "g", 4),
            ],
            "olena@fridgechef.com": [
                ("Avocado", "Fruits", 2, "pcs", 2),
                ("Buckwheat", "Grains", 500, "g", 180),
                ("Mushroom", "Vegetables", 250, "g", 3),
            ],
        }

        for email, items in user_products_seed.items():
            u = user_map[email]
            existing_names = {
                p.normalized_name
                for p in db.scalars(select(Product).where(Product.user_id == u.id)).all()
            }
            for name, cat, qty, unit, offset in items:
                norm = normalize_ingredient_name(name)
                if norm in existing_names:
                    continue
                cat_ing = ing_catalog_map.get(norm)
                db.add(
                    Product(
                        user_id=u.id,
                        ingredient_id=cat_ing.id if cat_ing else None,
                        name=name,
                        normalized_name=norm,
                        category=cat,
                        quantity=qty,
                        unit=unit,
                        expiration_date=now + timedelta(days=offset),
                    )
                )

        # Backfill ingredient_id for any pre-existing fridge products
        for prod in db.scalars(select(Product).where(Product.ingredient_id.is_(None))).all():
            cat_ing = ing_catalog_map.get(prod.normalized_name)
            if cat_ing:
                prod.ingredient_id = cat_ing.id

        # 4. Seed public & custom recipes (plus backfill FKs on existing recipes)
        def upsert_recipe(r_data: dict, author_id: str | None) -> Recipe:
            existing = db.scalar(
                select(Recipe).where(Recipe.title == r_data["title"])
            )
            c_obj = cuisine_map.get(r_data["cuisine"])
            cat_obj = category_map.get(r_data["category"])
            if existing:
                if not existing.cuisine_id and c_obj:
                    existing.cuisine_id = c_obj.id
                if not existing.category_id and cat_obj:
                    existing.category_id = cat_obj.id
                return existing

            recipe = Recipe(
                author_id=author_id,
                cuisine_id=c_obj.id if c_obj else None,
                category_id=cat_obj.id if cat_obj else None,
                title=r_data["title"],
                description=r_data["description"],
                cuisine=r_data["cuisine"],
                category=r_data["category"],
                difficulty=r_data["difficulty"],
                prep_time_minutes=r_data["prep_time_minutes"],
                servings=r_data["servings"],
                calories=r_data["calories"],
                proteins=r_data["proteins"],
                fats=r_data["fats"],
                carbs=r_data["carbs"],
                dietary_tags=r_data["dietary_tags"],
                is_public=True,
            )
            for ing in r_data["ingredients"]:
                norm = normalize_ingredient_name(ing["name"])
                cat_ing = ing_catalog_map.get(norm)
                recipe.ingredients.append(
                    RecipeIngredient(
                        ingredient_id=cat_ing.id if cat_ing else None,
                        name=ing["name"],
                        normalized_name=norm,
                        quantity=ing["quantity"],
                        unit=ing["unit"],
                        is_optional=ing.get("is_optional", False),
                    )
                )
            for idx, st in enumerate(r_data["steps"], start=1):
                recipe.steps.append(
                    RecipeStep(
                        step_number=idx,
                        instruction=st["instruction"],
                        timer_seconds=st.get("timer_seconds"),
                    )
                )
            db.add(recipe)
            db.flush()
            return recipe

        recipe_by_title: dict[str, Recipe] = {}
        for r_data in RECIPES:
            rec = upsert_recipe(r_data, None)
            recipe_by_title[rec.title] = rec
        for r_data in DEMO_CUSTOM_RECIPES:
            rec = upsert_recipe(r_data, demo_user.id)
            recipe_by_title[rec.title] = rec

        # Backfill ingredient_id for any pre-existing recipe_ingredients
        all_ings = db.scalars(select(RecipeIngredient).where(RecipeIngredient.ingredient_id.is_(None))).all()
        for ing in all_ings:
            cat_ing = ing_catalog_map.get(ing.normalized_name)
            if cat_ing:
                ing.ingredient_id = cat_ing.id

        # 5. Seed reviews & ratings
        reviews_seed = [
            ("Classic Herb Omelette", "demo@fridgechef.com", 5, "Quick, fluffy, and uses ingredients I always have!"),
            ("Classic Herb Omelette", "maria@fridgechef.com", 5, "Simple morning staple."),
            ("Ukrainian Borscht", "demo@fridgechef.com", 5, "Authentic flavor and smells amazing."),
            ("Ukrainian Borscht", "maria@fridgechef.com", 5, "Tastes even better on day two."),
            ("Ukrainian Borscht", "dmytro@fridgechef.com", 4, "Hearty and comforting."),
            ("Garlic Butter Chicken Pasta", "demo@fridgechef.com", 5, "Creamy garlic sauce with spinach works so well."),
            ("Garlic Butter Chicken Pasta", "dmytro@fridgechef.com", 4, "High protein and fast."),
            ("Creamy Tomato Basil Soup", "maria@fridgechef.com", 5, "Velvety and comforting."),
            ("Avocado Egg Toast", "olena@fridgechef.com", 5, "My go-to 10 minute breakfast."),
            ("Greek Village Salad", "maria@fridgechef.com", 4, "Fresh and crisp."),
            ("Syrnyky Cottage Cheese Pancakes", "demo@fridgechef.com", 5, "Golden crust and soft inside!"),
            ("Syrnyky Cottage Cheese Pancakes", "olena@fridgechef.com", 4, "Delicious with sour cream or honey."),
            ("Salmon & Roasted Vegetables", "dmytro@fridgechef.com", 5, "Super clean weeknight meal."),
            ("Shakshuka Skillet", "maria@fridgechef.com", 5, "Rich tomato sauce."),
            ("Pasta Carbonara", "dmytro@fridgechef.com", 5, "No cream needed, silky emulsion!"),
            ("Adjarian Khachapuri", "demo@fridgechef.com", 5, "Melted cheese + egg yolk is unbeatable."),
            ("Adjarian Khachapuri", "maria@fridgechef.com", 4, "Worth the dough rise time."),
            ("Spanish Garlic Shrimp (Gambas al Ajillo)", "dmytro@fridgechef.com", 5, "Ready in 10 minutes."),
            ("Japanese Teriyaki Salmon Bowl", "olena@fridgechef.com", 5, "Great glaze balance."),
            ("Classic Chickpea Hummus", "maria@fridgechef.com", 5, "Better than store-bought."),
        ]
        touched_recipes: set[str] = set()
        for title, email, stars, comment in reviews_seed:
            rec = recipe_by_title.get(title)
            usr = user_map.get(email)
            if not rec or not usr:
                continue
            existing_rev = db.scalar(
                select(RecipeReview).where(RecipeReview.recipe_id == rec.id, RecipeReview.user_id == usr.id)
            )
            if not existing_rev:
                db.add(RecipeReview(user_id=usr.id, recipe_id=rec.id, rating=stars, comment=comment))
                touched_recipes.add(rec.id)
        db.flush()
        for rid in touched_recipes:
            recalculate_recipe_rating(db, rid)

        # 6. Seed favorites
        favs_seed = [
            ("demo@fridgechef.com", "Classic Herb Omelette"),
            ("demo@fridgechef.com", "Ukrainian Borscht"),
            ("demo@fridgechef.com", "Garlic Butter Chicken Pasta"),
            ("demo@fridgechef.com", "Syrnyky Cottage Cheese Pancakes"),
            ("demo@fridgechef.com", "Adjarian Khachapuri"),
            ("demo@fridgechef.com", "Shakshuka Skillet"),
            ("maria@fridgechef.com", "Chickpea Spinach Curry"),
            ("dmytro@fridgechef.com", "Salmon & Roasted Vegetables"),
        ]
        for email, title in favs_seed:
            rec = recipe_by_title.get(title)
            usr = user_map.get(email)
            if rec and usr and not db.get(FavoriteRecipe, (usr.id, rec.id)):
                db.add(FavoriteRecipe(user_id=usr.id, recipe_id=rec.id))

        # 7. Seed shopping list items
        if not db.scalars(select(ShoppingListItem).where(ShoppingListItem.user_id == demo_user.id)).first():
            borscht = recipe_by_title.get("Ukrainian Borscht")
            carbonara = recipe_by_title.get("Pasta Carbonara")
            shopping_seed = [
                ("Beetroot", 2, "pcs", "Vegetables", False, borscht.id if borscht else None),
                ("Cabbage", 300, "g", "Vegetables", False, borscht.id if borscht else None),
                ("Bacon", 150, "g", "Meat", False, carbonara.id if carbonara else None),
                ("Parmesan Cheese", 100, "g", "Dairy", False, carbonara.id if carbonara else None),
                ("Avocado", 2, "pcs", "Fruits", True, None),
                ("Honey", 1, "tbsp", "Pantry", True, None),
            ]
            for name, qty, unit, cat, checked, rid in shopping_seed:
                norm = normalize_ingredient_name(name)
                cat_ing = ing_catalog_map.get(norm)
                db.add(
                    ShoppingListItem(
                        user_id=demo_user.id,
                        recipe_id=rid,
                        ingredient_id=cat_ing.id if cat_ing else None,
                        name=name,
                        normalized_name=norm,
                        quantity=qty,
                        unit=unit,
                        category=cat,
                        is_checked=checked,
                    )
                )

        # Backfill ingredient_id for any pre-existing shopping list items
        for item in db.scalars(select(ShoppingListItem).where(ShoppingListItem.ingredient_id.is_(None))).all():
            cat_ing = ing_catalog_map.get(item.normalized_name)
            if cat_ing:
                item.ingredient_id = cat_ing.id

        db.commit()
        sync_user_notifications(db, demo_user.id)
        print(
            f"Seeded {len(CUISINES)} cuisines, {len(RECIPE_CATEGORIES)} categories, "
            f"{len(CATALOG_INGREDIENTS)} catalog ingredients, {len(users_spec)} users, "
            f"and {len(RECIPES) + len(DEMO_CUSTOM_RECIPES)} recipes."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()
