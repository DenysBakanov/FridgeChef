from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import Profile, User
from ..schemas import ProfileOut, ProfileUpdate
from ..security import get_current_user

router = APIRouter(prefix="/api/profile", tags=["profile"])


def _get_or_create_profile(db: Session, user: User) -> Profile:
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    if not profile:
        profile = Profile(user_id=user.id, display_name=user.email.split("@")[0], dietary_preferences=[], allergies=[])
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("", response_model=ProfileOut)
def get_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _get_or_create_profile(db, current_user)


@router.patch("", response_model=ProfileOut)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_create_profile(db, current_user)
    if payload.display_name is not None:
        profile.display_name = payload.display_name.strip() or None
    if payload.dietary_preferences is not None:
        profile.dietary_preferences = [item.strip().lower() for item in payload.dietary_preferences if item.strip()]
    if payload.allergies is not None:
        profile.allergies = [item.strip().lower() for item in payload.allergies if item.strip()]
    if payload.avatar_url is not None:
        profile.avatar_url = payload.avatar_url.strip() or None
    db.commit()
    db.refresh(profile)
    return profile
