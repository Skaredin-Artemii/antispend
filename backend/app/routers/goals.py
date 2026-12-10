import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models import Goal, User
from app.schemas import GoalContribute, GoalCreate, GoalOut
from app.services.analytics import log_event

router = APIRouter(prefix="/me/goals", tags=["goals"])


@router.get("", response_model=list[GoalOut])
async def list_goals(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    rows = (
        await db.execute(
            select(Goal).where(Goal.user_id == user.id).order_by(Goal.created_at.desc())
        )
    ).scalars().all()
    return [GoalOut.model_validate(g, from_attributes=True) for g in rows]


@router.post("", response_model=GoalOut, status_code=201)
async def create_goal(
    payload: GoalCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    goal = Goal(user_id=user.id, **payload.model_dump())
    db.add(goal)
    await db.commit()
    await db.refresh(goal)
    await log_event(
        db, user.id, "goal_created",
        {"target": float(goal.target_amount)},
    )
    return GoalOut.model_validate(goal, from_attributes=True)


@router.delete("/{goal_id}", status_code=204)
async def delete_goal(
    goal_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    goal = await db.scalar(select(Goal).where(
        Goal.id == goal_id, Goal.user_id == user.id,
    ).with_for_update())
    if goal is None:
        raise HTTPException(404, "goal not found")
    await db.delete(goal)
    await db.commit()


@router.post("/{goal_id}/contribute", response_model=GoalOut)
async def contribute_to_goal(
    goal_id: uuid.UUID,
    payload: GoalContribute,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    goal = await db.scalar(select(Goal).where(
        Goal.id == goal_id, Goal.user_id == user.id,
    ).with_for_update())
    if goal is None:
        raise HTTPException(404, "goal not found")
    goal.current_amount = float(goal.current_amount) + payload.amount
    await db.commit()
    await db.refresh(goal)
    return GoalOut.model_validate(goal, from_attributes=True)