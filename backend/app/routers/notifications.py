from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload
from ..database import get_db
from ..models import Notification, Product, Recipe, User
from ..schemas import NotificationOut
from ..security import get_current_user
from ..utils import compute_freshness

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def sync_user_notifications(db: Session, user_id: str) -> None:
    products = db.scalars(select(Product).where(Product.user_id == user_id)).all()
    existing = db.scalars(select(Notification).where(Notification.user_id == user_id)).all()
    existing_keys = {(n.product_id, n.type) for n in existing}

    changed = False
    for prod in products:
        days, freshness = compute_freshness(prod.expiration_date)
        if freshness == "expired":
            notif_type = "EXPIRED"
            msg = f"{prod.name} expired {abs(days)} day(s) ago."
        elif freshness == "expiring_soon":
            notif_type = "EXPIRING_SOON"
            when = "today" if days == 0 else f"in {days} day(s)"
            msg = f"{prod.name} expires {when}! Cook something now."
        else:
            continue

        if (prod.id, notif_type) not in existing_keys:
            db.add(
                Notification(
                    user_id=user_id,
                    product_id=prod.id,
                    type=notif_type,
                    message=msg,
                    is_read=False,
                )
            )
            existing_keys.add((prod.id, notif_type))
            changed = True

    if changed:
        db.commit()


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sync_user_notifications(db, current_user.id)
    notifs = db.scalars(
        select(Notification)
        .options(joinedload(Notification.product))
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.is_read.asc(), Notification.created_at.desc())
    ).all()

    recipes = (
        db.scalars(
            select(Recipe)
            .options(joinedload(Recipe.ingredients))
            .where(or_(Recipe.is_public.is_(True), Recipe.author_id == current_user.id))
        )
        .unique()
        .all()
    )

    out: list[NotificationOut] = []
    for n in notifs:
        norm = n.product.normalized_name if n.product else ""
        pname = n.product.name if n.product else "Product"
        match_cnt = sum(1 for r in recipes if any(ing.normalized_name == norm for ing in r.ingredients))
        out.append(
            NotificationOut(
                id=n.id,
                user_id=n.user_id,
                product_id=n.product_id,
                product_name=pname,
                normalized_product_name=norm,
                type=n.type,
                message=n.message,
                is_read=n.is_read,
                created_at=n.created_at,
                matching_recipe_count=match_cnt,
            )
        )
    return out


@router.patch("/read-all")
def mark_all_read(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notifs = db.scalars(
        select(Notification).where(Notification.user_id == current_user.id, Notification.is_read.is_(False))
    ).all()
    for n in notifs:
        n.is_read = True
    db.commit()
    return {"updated_count": len(notifs)}


@router.patch("/{notification_id}/read")
def mark_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notification_id)
    if not notif or notif.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"message": "Marked as read", "id": notification_id}
