from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models import Address, User, UserRole
from app.schemas.common import MessageResponse
from app.schemas.user import AddressCreate, AddressRead, AddressUpdate, UserRead

router = APIRouter(prefix="/users", tags=["Users & Addresses"])


@router.get("/addresses", response_model=list[AddressRead])
def list_addresses(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Address]:
    return list(db.scalars(select(Address).where(Address.user_id == current_user.id)))


@router.post("/addresses", response_model=AddressRead, status_code=status.HTTP_201_CREATED)
def create_address(
    payload: AddressCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Address:
    if payload.is_default:
        db.execute(
            update(Address).where(Address.user_id == current_user.id).values(is_default=False)
        )
    address = Address(user_id=current_user.id, **payload.model_dump())
    db.add(address)
    db.commit()
    db.refresh(address)
    return address


@router.patch("/addresses/{address_id}", response_model=AddressRead)
def update_address(
    address_id: UUID,
    payload: AddressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Address:
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == current_user.id)
    )
    if not address:
        raise HTTPException(status_code=404, detail="Address not found")
    values = payload.model_dump(exclude_unset=True)
    if values.get("is_default"):
        db.execute(
            update(Address).where(Address.user_id == current_user.id).values(is_default=False)
        )
    for key, value in values.items():
        setattr(address, key, value)
    db.commit()
    db.refresh(address)
    return address


@router.delete("/addresses/{address_id}", response_model=MessageResponse)
def delete_address(
    address_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    address = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == current_user.id)
    )
    if not address:
        raise HTTPException(status_code=404, detail="Address not found")
    db.delete(address)
    db.commit()
    return MessageResponse(message="Address deleted")


@router.get("", response_model=list[UserRead])
def admin_list_users(
    role: UserRole | None = None,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> list[User]:
    stmt = select(User).order_by(User.created_at.desc())
    if role:
        stmt = stmt.where(User.role == role)
    return list(db.scalars(stmt))
