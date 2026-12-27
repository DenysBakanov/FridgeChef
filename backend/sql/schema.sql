-- FridgeChef Project B - PostgreSQL 19 Normalized Schema
-- Run via setup_db.ps1 or: psql -U postgres -d fridge_chef_b -f sql/schema.sql

CREATE EXTENSION IF NOT EXISTS pgcrypto;

DO $$ BEGIN
  CREATE TYPE user_role AS ENUM ('USER', 'ADMIN');
EXCEPTION
  WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
  CREATE TYPE recipe_difficulty AS ENUM ('EASY', 'MEDIUM', 'HARD');
EXCEPTION
  WHEN duplicate_object THEN NULL;
END $$;

DO $$ BEGIN
  CREATE TYPE notification_type AS ENUM ('EXPIRING_SOON', 'EXPIRED');
EXCEPTION
  WHEN duplicate_object THEN NULL;
END $$;

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role user_role NOT NULL DEFAULT 'USER',
  google_id VARCHAR(255) UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  display_name VARCHAR(120),
  dietary_preferences TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  allergies TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  avatar_url TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Dedicated lookup / dictionary tables for UI dropdowns and normalized relations
CREATE TABLE IF NOT EXISTS cuisines (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(80) NOT NULL UNIQUE,
  region VARCHAR(80)
);

CREATE TABLE IF NOT EXISTS recipe_categories (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS ingredients_catalog (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(180) NOT NULL UNIQUE,
  normalized_name VARCHAR(180) NOT NULL UNIQUE,
  product_category VARCHAR(80) NOT NULL DEFAULT 'Other',
  default_unit VARCHAR(40) NOT NULL DEFAULT 'g'
);

CREATE INDEX IF NOT EXISTS idx_ingredients_catalog_cat ON ingredients_catalog (product_category, name);

CREATE TABLE IF NOT EXISTS products (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  ingredient_id UUID REFERENCES ingredients_catalog(id) ON DELETE SET NULL,
  name VARCHAR(180) NOT NULL,
  normalized_name VARCHAR(180) NOT NULL,
  category VARCHAR(80) NOT NULL,
  quantity DOUBLE PRECISION NOT NULL CHECK (quantity > 0),
  unit VARCHAR(40) NOT NULL,
  expiration_date TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE products ADD COLUMN IF NOT EXISTS ingredient_id UUID REFERENCES ingredients_catalog(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_products_user_exp ON products (user_id, expiration_date ASC);
CREATE INDEX IF NOT EXISTS idx_products_norm ON products (user_id, normalized_name);

CREATE TABLE IF NOT EXISTS recipes (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  author_id UUID REFERENCES users(id) ON DELETE SET NULL,
  cuisine_id UUID REFERENCES cuisines(id) ON DELETE SET NULL,
  category_id UUID REFERENCES recipe_categories(id) ON DELETE SET NULL,
  title VARCHAR(200) NOT NULL,
  description TEXT NOT NULL,
  image_url TEXT,
  cuisine VARCHAR(80) NOT NULL,
  category VARCHAR(80) NOT NULL,
  difficulty recipe_difficulty NOT NULL DEFAULT 'EASY',
  prep_time_minutes INTEGER NOT NULL CHECK (prep_time_minutes > 0),
  servings INTEGER NOT NULL DEFAULT 2 CHECK (servings > 0),
  calories INTEGER NOT NULL CHECK (calories >= 0),
  proteins DOUBLE PRECISION NOT NULL CHECK (proteins >= 0),
  fats DOUBLE PRECISION NOT NULL CHECK (fats >= 0),
  carbs DOUBLE PRECISION NOT NULL CHECK (carbs >= 0),
  dietary_tags TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
  is_public BOOLEAN NOT NULL DEFAULT TRUE,
  average_rating DOUBLE PRECISION NOT NULL DEFAULT 0,
  ratings_count INTEGER NOT NULL DEFAULT 0,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE recipes ADD COLUMN IF NOT EXISTS cuisine_id UUID REFERENCES cuisines(id) ON DELETE SET NULL;
ALTER TABLE recipes ADD COLUMN IF NOT EXISTS category_id UUID REFERENCES recipe_categories(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_recipes_public ON recipes (is_public, cuisine, difficulty);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  recipe_id UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  ingredient_id UUID REFERENCES ingredients_catalog(id) ON DELETE SET NULL,
  name VARCHAR(180) NOT NULL,
  normalized_name VARCHAR(180) NOT NULL,
  quantity DOUBLE PRECISION NOT NULL CHECK (quantity > 0),
  unit VARCHAR(40) NOT NULL,
  is_optional BOOLEAN NOT NULL DEFAULT FALSE
);

ALTER TABLE recipe_ingredients ADD COLUMN IF NOT EXISTS ingredient_id UUID REFERENCES ingredients_catalog(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_recipe_ingredients_norm ON recipe_ingredients (recipe_id, normalized_name);

CREATE TABLE IF NOT EXISTS recipe_steps (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  recipe_id UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  step_number INTEGER NOT NULL CHECK (step_number > 0),
  instruction TEXT NOT NULL,
  timer_seconds INTEGER CHECK (timer_seconds IS NULL OR timer_seconds >= 0),
  UNIQUE (recipe_id, step_number)
);

CREATE TABLE IF NOT EXISTS favorite_recipes (
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (user_id, recipe_id)
);

CREATE TABLE IF NOT EXISTS planned_recipes (
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  PRIMARY KEY (user_id, recipe_id)
);

CREATE INDEX IF NOT EXISTS idx_planned_recipes_user ON planned_recipes (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS recipe_reviews (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id UUID NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (user_id, recipe_id)
);

CREATE TABLE IF NOT EXISTS shopping_list_items (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id UUID REFERENCES recipes(id) ON DELETE SET NULL,
  ingredient_id UUID REFERENCES ingredients_catalog(id) ON DELETE SET NULL,
  name VARCHAR(180) NOT NULL,
  normalized_name VARCHAR(180) NOT NULL,
  quantity DOUBLE PRECISION NOT NULL CHECK (quantity > 0),
  unit VARCHAR(40) NOT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'Other',
  is_checked BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE shopping_list_items ADD COLUMN IF NOT EXISTS ingredient_id UUID REFERENCES ingredients_catalog(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_shopping_user ON shopping_list_items (user_id, is_checked);

CREATE TABLE IF NOT EXISTS notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  product_id UUID NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  type notification_type NOT NULL,
  message TEXT NOT NULL,
  is_read BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (user_id, product_id, type)
);

-- Automatically keep recipes.average_rating and ratings_count synchronized
CREATE OR REPLACE FUNCTION fn_recalculate_recipe_rating()
RETURNS TRIGGER AS $$
DECLARE
  target_recipe_id UUID;
BEGIN
  target_recipe_id := COALESCE(NEW.recipe_id, OLD.recipe_id);
  UPDATE recipes
  SET
    average_rating = COALESCE((SELECT ROUND(AVG(rating)::numeric, 2)::double precision FROM recipe_reviews WHERE recipe_id = target_recipe_id), 0),
    ratings_count = (SELECT COUNT(*)::integer FROM recipe_reviews WHERE recipe_id = target_recipe_id),
    updated_at = NOW()
  WHERE id = target_recipe_id;
  RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_recipe_reviews_rating ON recipe_reviews;
CREATE TRIGGER trg_recipe_reviews_rating
AFTER INSERT OR UPDATE OR DELETE ON recipe_reviews
FOR EACH ROW EXECUTE FUNCTION fn_recalculate_recipe_rating();

-- SQL view exposing computed freshness status for products
DROP VIEW IF EXISTS v_products_with_freshness;
CREATE VIEW v_products_with_freshness AS
SELECT
  p.*,
  FLOOR(EXTRACT(EPOCH FROM (DATE_TRUNC('day', p.expiration_date) - DATE_TRUNC('day', NOW()))) / 86400)::integer AS days_until_expiration,
  CASE
    WHEN DATE_TRUNC('day', p.expiration_date) < DATE_TRUNC('day', NOW()) THEN 'expired'
    WHEN DATE_TRUNC('day', p.expiration_date) <= DATE_TRUNC('day', NOW()) + INTERVAL '2 days' THEN 'expiring_soon'
    WHEN DATE_TRUNC('day', p.expiration_date) <= DATE_TRUNC('day', NOW()) + INTERVAL '5 days' THEN 'warning'
    ELSE 'fresh'
  END AS freshness_status
FROM products p;
