# Favorites Router
# 用户收藏岗位 API

from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.user_favorite_job import UserFavoriteJob
from app.routers.auth import get_current_user

router = APIRouter(prefix="/favorites", tags=["收藏管理"])


# ============ Schemas ============

class FavoriteCreate(BaseModel):
    template_id: str


class FavoriteResponse(BaseModel):
    id: int
    template_id: str
    created_at: datetime

    model_config = {"from_attributes": True}


class FavoriteListResponse(BaseModel):
    items: List[FavoriteResponse]
    total: int


# ============ Endpoints ============


@router.post("", response_model=FavoriteResponse, status_code=status.HTTP_201_CREATED)
def add_favorite(
    payload: FavoriteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """收藏岗位"""
    existing = db.query(UserFavoriteJob).filter(
        UserFavoriteJob.user_id == current_user.id,
        UserFavoriteJob.template_id == payload.template_id,
    ).first()

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="已收藏该岗位",
        )

    favorite = UserFavoriteJob(
        user_id=current_user.id,
        template_id=payload.template_id,
    )
    db.add(favorite)
    db.commit()
    db.refresh(favorite)
    return favorite


@router.delete("/{template_id}", status_code=status.HTTP_200_OK)
def remove_favorite(
    template_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """取消收藏"""
    favorite = db.query(UserFavoriteJob).filter(
        UserFavoriteJob.user_id == current_user.id,
        UserFavoriteJob.template_id == template_id,
    ).first()

    if not favorite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="未找到收藏记录",
        )

    db.delete(favorite)
    db.commit()
    return {"message": "已取消收藏", "template_id": template_id}


@router.get("", response_model=FavoriteListResponse)
def list_favorites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """获取收藏列表"""
    favorites = db.query(UserFavoriteJob).filter(
        UserFavoriteJob.user_id == current_user.id,
    ).order_by(UserFavoriteJob.created_at.desc()).all()

    return FavoriteListResponse(
        items=[
            FavoriteResponse(
                id=f.id,
                template_id=f.template_id,
                created_at=f.created_at,
            )
            for f in favorites
        ],
        total=len(favorites),
    )
