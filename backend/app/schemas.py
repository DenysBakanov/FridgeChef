from datetime import datetime
from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    display_name: str | None = Field(default=None, max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileOut(BaseModel):
    id: str
    user_id: str
    display_name: str | None
    dietary_preferences: list[str]
    allergies: list[str]
    avatar_url: str | None

    model_config = {"from_attributes": True}


class ProfileUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=120)
    dietary_preferences: list[str] | None = None
    allergies: list[str] | None = None
    avatar_url: str | None = Field(default=None, max_length=2000)


class UserOut(BaseModel):
    id: str
    email: str
    role: str
    created_at: datetime
    profile: ProfileOut | None = None

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    message: str
    access_token: str
    user: UserOut


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    category: str = Field(min_length=1, max_length=80)
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=40)
    expiration_date: datetime


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1, max_length=40)
    expiration_date: datetime | None = None


class ProductOut(BaseModel):
    id: str
    user_id: str
    ingredient_id: str | None = None
    name: str
    normalized_name: str
    category: str
    quantity: float
    unit: str
    expiration_date: datetime
    days_until_expiration: int
    freshness_status: Literal["expired", "expiring_soon", "warning", "fresh"]
    created_at: datetime
    updated_at: datetime


class RecipeIngredientIn(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=40)
    is_optional: bool = False


class RecipeStepIn(BaseModel):
    step_number: int = Field(ge=1)
    instruction: str = Field(min_length=1, max_length=2000)
    timer_seconds: int | None = Field(default=None, ge=0)


class RecipeCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=2, max_length=3000)
    image_url: str | None = Field(default=None, max_length=2000)
    cuisine: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=80)
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "EASY"
    prep_time_minutes: int = Field(gt=0, le=1440)
    servings: int = Field(default=2, gt=0, le=50)
    calories: int = Field(ge=0, le=10000)
    proteins: float = Field(ge=0, le=1000)
    fats: float = Field(ge=0, le=1000)
    carbs: float = Field(ge=0, le=1000)
    dietary_tags: list[str] = Field(default_factory=list)
    is_public: bool = True
    ingredients: list[RecipeIngredientIn] = Field(min_length=1)
    steps: list[RecipeStepIn] = Field(min_length=1)


class RecipeUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=2, max_length=3000)
    image_url: str | None = Field(default=None, max_length=2000)
    cuisine: str | None = Field(default=None, min_length=1, max_length=80)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    difficulty: Literal["EASY", "MEDIUM", "HARD"] | None = None
    prep_time_minutes: int | None = Field(default=None, gt=0, le=1440)
    servings: int | None = Field(default=None, gt=0, le=50)
    calories: int | None = Field(default=None, ge=0, le=10000)
    proteins: float | None = Field(default=None, ge=0, le=1000)
    fats: float | None = Field(default=None, ge=0, le=1000)
    carbs: float | None = Field(default=None, ge=0, le=1000)
    dietary_tags: list[str] | None = None
    is_public: bool | None = None
    ingredients: list[RecipeIngredientIn] | None = Field(default=None, min_length=1)
    steps: list[RecipeStepIn] | None = Field(default=None, min_length=1)


class ExpiredProductMatchOut(BaseModel):
    id: str
    name: str
    quantity: float
    unit: str
    expiration_date: datetime
    days_expired: int


class RecipeIngredientOut(BaseModel):
    id: str
    name: str
    normalized_name: str
    quantity: float
    unit: str
    is_optional: bool
    in_fridge: bool = False
    available_quantity: float | None = None
    expired_in_fridge: bool = False
    expired_products: list[ExpiredProductMatchOut] = Field(default_factory=list)


class CookRecipeRequest(BaseModel):
    use_expired_product_ids: list[str] = Field(default_factory=list)


class CookDeductedItemOut(BaseModel):
    product_name: str
    deducted_quantity: float
    unit: str
    remaining_quantity: float
    deleted: bool
    was_expired: bool


class CookRecipeOut(BaseModel):
    recipe_id: str
    recipe_title: str
    removed_from_planned: bool
    deducted_items: list[CookDeductedItemOut]
    skipped_expired: list[str]
    missing_or_insufficient: list[str]
    message: str


class RecipeStepOut(BaseModel):
    id: str
    step_number: int
    instruction: str
    timer_seconds: int | None


class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=2000)


class ReviewOut(BaseModel):
    id: str
    user_id: str
    author_name: str
    recipe_id: str
    rating: int
    comment: str | None
    created_at: datetime
    updated_at: datetime


class RecipeSummaryOut(BaseModel):
    id: str
    author_id: str | None
    title: str
    description: str
    image_url: str | None
    cuisine: str
    category: str
    difficulty: str
    prep_time_minutes: int
    servings: int
    calories: int
    proteins: float
    fats: float
    carbs: float
    dietary_tags: list[str]
    is_public: bool
    average_rating: float
    ratings_count: int
    is_favorite: bool = False
    is_planned: bool = False


class RecipeRecommendationOut(RecipeSummaryOut):
    match_percent: int
    tier: str
    matched_ingredients: list[str]
    missing_ingredients: list[str]
    uses_expiring_items: bool
    expiring_matches: list[str]


class RecipeDetailOut(RecipeSummaryOut):
    ingredients: list[RecipeIngredientOut]
    steps: list[RecipeStepOut]
    reviews: list[ReviewOut]


class ShoppingItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=40)
    category: str = Field(default="Other", max_length=80)
    recipe_id: str | None = None


class ShoppingItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=180)
    quantity: float | None = Field(default=None, gt=0)
    unit: str | None = Field(default=None, min_length=1, max_length=40)
    category: str | None = Field(default=None, max_length=80)
    is_checked: bool | None = None


class ShoppingCheckAllRequest(BaseModel):
    is_checked: bool


class GenerateFromPlannedRequest(BaseModel):
    recipe_ids: list[str] | None = None


class ShoppingItemOut(BaseModel):
    id: str
    user_id: str
    recipe_id: str | None
    ingredient_id: str | None = None
    name: str
    normalized_name: str
    quantity: float
    unit: str
    category: str
    is_checked: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class MoveCheckedItemOverride(BaseModel):
    id: str
    expiration_date: datetime | None = None
    category: str | None = Field(default=None, max_length=80)


class MoveCheckedToFridgeRequest(BaseModel):
    default_expiration_days: int = Field(default=7, ge=1, le=3650)
    items: list[MoveCheckedItemOverride] = Field(default_factory=list)


class MoveCheckedToFridgeOut(BaseModel):
    moved_count: int
    deleted_ids: list[str]
    added_products: list[ProductOut]
    message: str


class NotificationOut(BaseModel):
    id: str
    user_id: str
    product_id: str
    product_name: str
    normalized_product_name: str
    type: str
    message: str
    is_read: bool
    created_at: datetime
    matching_recipe_count: int


class CuisineOut(BaseModel):
    id: str
    name: str
    region: str | None

    model_config = {"from_attributes": True}


class RecipeCategoryOut(BaseModel):
    id: str
    name: str

    model_config = {"from_attributes": True}


class IngredientCatalogOut(BaseModel):
    id: str
    name: str
    normalized_name: str
    product_category: str
    default_unit: str

    model_config = {"from_attributes": True}


class CatalogAllOut(BaseModel):
    cuisines: list[CuisineOut]
    categories: list[RecipeCategoryOut]
    ingredients: list[IngredientCatalogOut]
