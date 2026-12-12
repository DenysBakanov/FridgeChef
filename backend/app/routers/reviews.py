from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models import Recipe, RecipeReview, User
from ..schemas import ReviewCreate, ReviewOut
from ..security import get_current_user
from ..utils import recalculate_recipe_rating

router = APIRouter(prefix="/api/recipes/{recipe_id}/reviews", tags=["reviews"])


def _to_review_out(rev: RecipeReview) -> ReviewOut:
    author_name = "Chef"
    if rev.user:
        if rev.user.profile and rev.user.profile.display_name:
            author_name = rev.user.profile.display_name
        else:
            author_name = rev.user.email.split("@")[0]
    return ReviewOut(
        id=rev.id,
        user_id=rev.user_id,
        author_name=author_name,
        recipe_id=rev.recipe_id,
        rating=rev.rating,
        comment=rev.comment,
        created_at=rev.created_at,
        updated_at=rev.updated_at,
    )


@router.get("", response_model=list[ReviewOut])
def list_reviews(recipe_id: str, db: Session = Depends(get_db)):
    reviews = db.scalars(
        select(RecipeReview)
        .options(joinedload(RecipeReview.user).joinedload(User.profile))
        .where(RecipeReview.recipe_id == recipe_id)
        .order_by(RecipeReview.created_at.desc())
    ).all()
    return [_to_review_out(r) for r in reviews]


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def upsert_review(
    recipe_id: str,
    payload: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipe = db.get(Recipe, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    review = db.scalar(
        select(RecipeReview).where(
            RecipeReview.recipe_id == recipe_id,
            RecipeReview.user_id == current_user.id,
        )
    )
    if review:
        review.rating = payload.rating
        review.comment = payload.comment.strip() if payload.comment else None
    else:
        review = RecipeReview(
            user_id=current_user.id,
            recipe_id=recipe_id,
            rating=payload.rating,
            comment=payload.comment.strip() if payload.comment else None,
        )
        db.add(review)
    db.flush()
    recalculate_recipe_rating(db, recipe_id)
    db.commit()
    db.refresh(review)
    loaded = db.scalar(
        select(RecipeReview)
        .options(joinedload(RecipeReview.user).joinedload(User.profile))
        .where(RecipeReview.id == review.id)
    )
    return _to_review_out(loaded or review)


@router.delete("/{review_id}")
def delete_review(
    recipe_id: str,
    review_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    review = db.get(RecipeReview, review_id)
    if not review or review.recipe_id != recipe_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    if review.user_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this review")
    db.delete(review)
    db.flush()
    recalculate_recipe_rating(db, recipe_id)
    db.commit()
    return {"message": "Review deleted", "id": review_id}
