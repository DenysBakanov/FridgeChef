import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum as SqlEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


StringListType = ARRAY(Text()).with_variant(JSON(), "sqlite")
UuidType = PG_UUID(as_uuid=False).with_variant(String(36), "sqlite")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        SqlEnum("USER", "ADMIN", name="user_role", create_type=False),
        default="USER",
        nullable=False,
    )
    google_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    profile: Mapped["Profile | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    products: Mapped[list["Product"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    recipes: Mapped[list["Recipe"]] = relationship(back_populates="author")
    favorites: Mapped[list["FavoriteRecipe"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    planned_recipes: Mapped[list["PlannedRecipe"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    reviews: Mapped[list["RecipeReview"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    shopping_list_items: Mapped[list["ShoppingListItem"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Profile(Base):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    dietary_preferences: Mapped[list[str]] = mapped_column(StringListType, default=list, nullable=False)
    allergies: Mapped[list[str]] = mapped_column(StringListType, default=list, nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="profile")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_products_quantity_pos"),
        Index("idx_products_user_exp", "user_id", "expiration_date"),
        Index("idx_products_norm", "user_id", "normalized_name"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    ingredient_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("ingredients_catalog.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    expiration_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="products")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class Cuisine(Base):
    __tablename__ = "cuisines"

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    region: Mapped[str | None] = mapped_column(String(80), nullable=True)


class RecipeCategory(Base):
    __tablename__ = "recipe_categories"

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)


class IngredientCatalog(Base):
    __tablename__ = "ingredients_catalog"
    __table_args__ = (Index("idx_ingredients_catalog_cat", "product_category", "name"),)

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(180), unique=True, nullable=False)
    product_category: Mapped[str] = mapped_column(String(80), default="Other", nullable=False)
    default_unit: Mapped[str] = mapped_column(String(40), default="g", nullable=False)


class Recipe(Base):
    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint("prep_time_minutes > 0", name="ck_recipes_prep_pos"),
        CheckConstraint("servings > 0", name="ck_recipes_servings_pos"),
        Index("idx_recipes_public", "is_public", "cuisine", "difficulty"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    author_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    cuisine_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("cuisines.id", ondelete="SET NULL"), nullable=True)
    category_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("recipe_categories.id", ondelete="SET NULL"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cuisine: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    difficulty: Mapped[str] = mapped_column(
        SqlEnum("EASY", "MEDIUM", "HARD", name="recipe_difficulty", create_type=False),
        default="EASY",
        nullable=False,
    )
    prep_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    servings: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    calories: Mapped[int] = mapped_column(Integer, nullable=False)
    proteins: Mapped[float] = mapped_column(Float, nullable=False)
    fats: Mapped[float] = mapped_column(Float, nullable=False)
    carbs: Mapped[float] = mapped_column(Float, nullable=False)
    dietary_tags: Mapped[list[str]] = mapped_column(StringListType, default=list, nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    average_rating: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ratings_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    author: Mapped["User | None"] = relationship(back_populates="recipes")
    ingredients: Mapped[list["RecipeIngredient"]] = relationship(back_populates="recipe", cascade="all, delete-orphan")
    steps: Mapped[list["RecipeStep"]] = relationship(
        back_populates="recipe",
        order_by="RecipeStep.step_number",
        cascade="all, delete-orphan",
    )
    favorites: Mapped[list["FavoriteRecipe"]] = relationship(back_populates="recipe", cascade="all, delete-orphan")
    planned_by: Mapped[list["PlannedRecipe"]] = relationship(back_populates="recipe", cascade="all, delete-orphan")
    reviews: Mapped[list["RecipeReview"]] = relationship(back_populates="recipe", cascade="all, delete-orphan")
    shopping_list_items: Mapped[list["ShoppingListItem"]] = relationship(back_populates="recipe")


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_recipe_ing_qty_pos"),
        Index("idx_recipe_ingredients_norm", "recipe_id", "normalized_name"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    recipe_id: Mapped[str] = mapped_column(UuidType, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    ingredient_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("ingredients_catalog.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(180), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    is_optional: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    recipe: Mapped["Recipe"] = relationship(back_populates="ingredients")


class RecipeStep(Base):
    __tablename__ = "recipe_steps"
    __table_args__ = (
        UniqueConstraint("recipe_id", "step_number", name="uq_recipe_step_num"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    recipe_id: Mapped[str] = mapped_column(UuidType, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    step_number: Mapped[int] = mapped_column(Integer, nullable=False)
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    timer_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    recipe: Mapped["Recipe"] = relationship(back_populates="steps")


class FavoriteRecipe(Base):
    __tablename__ = "favorite_recipes"

    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    recipe_id: Mapped[str] = mapped_column(UuidType, ForeignKey("recipes.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="favorites")
    recipe: Mapped["Recipe"] = relationship(back_populates="favorites")


class PlannedRecipe(Base):
    __tablename__ = "planned_recipes"
    __table_args__ = (
        Index("idx_planned_recipes_user", "user_id", "created_at"),
    )

    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    recipe_id: Mapped[str] = mapped_column(UuidType, ForeignKey("recipes.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="planned_recipes")
    recipe: Mapped["Recipe"] = relationship(back_populates="planned_by")


class RecipeReview(Base):
    __tablename__ = "recipe_reviews"
    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating_range"),
        UniqueConstraint("user_id", "recipe_id", name="uq_review_user_recipe"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    recipe_id: Mapped[str] = mapped_column(UuidType, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="reviews")
    recipe: Mapped["Recipe"] = relationship(back_populates="reviews")


class ShoppingListItem(Base):
    __tablename__ = "shopping_list_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_shopping_qty_pos"),
        Index("idx_shopping_user", "user_id", "is_checked"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    recipe_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("recipes.id", ondelete="SET NULL"), nullable=True)
    ingredient_id: Mapped[str | None] = mapped_column(UuidType, ForeignKey("ingredients_catalog.id", ondelete="SET NULL"), nullable=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(180), nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(40), nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="Other", nullable=False)
    is_checked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="shopping_list_items")
    recipe: Mapped["Recipe | None"] = relationship(back_populates="shopping_list_items")


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "product_id", "type", name="uq_notif_user_prod_type"),
    )

    id: Mapped[str] = mapped_column(UuidType, primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(UuidType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[str] = mapped_column(UuidType, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(
        SqlEnum("EXPIRING_SOON", "EXPIRED", name="notification_type", create_type=False),
        nullable=False,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="notifications")
    product: Mapped["Product"] = relationship(back_populates="notifications")
