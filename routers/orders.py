from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from typing import Optional

from database import get_db
import models
import schemas
from auth import get_current_user, get_current_admin

router = APIRouter(prefix="/orders", tags=["orders"])


def _calculate_total(items: list) -> float:
    return round(sum(i.unit_price * i.quantity for i in items), 2)


@router.post("", response_model=schemas.OrderOut, status_code=201)
def create_order(
    payload: schemas.OrderCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Order must have at least one item")

    order_items = []
    for item in payload.items:
        product = db.query(models.Product).filter(
            models.Product.id == item.product_id,
            models.Product.is_active == True,
        ).first()

        if not product:
            raise HTTPException(
                status_code=404,
                detail=f"Product {item.product_id} not found"
            )

        if product.stock < item.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Not enough stock for '{product.name}' (available: {product.stock})"
            )

        order_items.append(
            models.OrderItem(
                product_id=product.id,
                quantity=item.quantity,
                unit_price=product.price,
            )
        )
        product.stock -= item.quantity

    order = models.Order(
        user_id=current_user.id,
        shipping_address=payload.shipping_address,
        notes=payload.notes,
        total=0.0,
    )
    db.add(order)
    db.flush()

    for oi in order_items:
        oi.order_id = order.id
        db.add(oi)

    db.flush()
    order.total = _calculate_total(order_items)
    db.commit()
    db.refresh(order)

    return db.query(models.Order).options(
        joinedload(models.Order.items).joinedload(models.OrderItem.product)
    ).filter(models.Order.id == order.id).first()


@router.get("", response_model=schemas.OrderListResponse)
def list_orders(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=50),
    status: Optional[models.OrderStatus] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    q = db.query(models.Order)

    if not current_user.is_admin:
        q = q.filter(models.Order.user_id == current_user.id)

    if status:
        q = q.filter(models.Order.status == status)

    q = q.order_by(models.Order.created_at.desc())
    total = q.count()
    orders = (
        q.options(joinedload(models.Order.items).joinedload(models.OrderItem.product))
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    return schemas.OrderListResponse(
        items=orders,
        total=total,
        page=page,
        per_page=per_page,
    )


@router.get("/{order_id}", response_model=schemas.OrderOut)
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    order = (
        db.query(models.Order)
        .options(joinedload(models.Order.items).joinedload(models.OrderItem.product))
        .filter(models.Order.id == order_id)
        .first()
    )

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Not your order")

    return order


@router.patch("/{order_id}/status", response_model=schemas.OrderOut)
def update_order_status(
    order_id: int,
    status: models.OrderStatus,
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # TODO: add proper state machine here, right now anything goes
    order.status = status
    db.commit()
    db.refresh(order)
    return order


@router.post("/{order_id}/cancel", response_model=schemas.OrderOut)
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    order = (
        db.query(models.Order)
        .options(joinedload(models.Order.items).joinedload(models.OrderItem.product))
        .filter(models.Order.id == order_id)
        .first()
    )

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.user_id != current_user.id and not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Not your order")

    if order.status not in (models.OrderStatus.pending, models.OrderStatus.confirmed):
        raise HTTPException(
            status_code=400,
            detail=f"Can't cancel an order with status '{order.status}'"
        )

    for item in order.items:
        if item.product:
            item.product.stock += item.quantity

    order.status = models.OrderStatus.cancelled
    db.commit()
    db.refresh(order)
    return order
