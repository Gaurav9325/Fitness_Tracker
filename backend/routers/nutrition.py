from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from datetime import date
from database import get_db
from models.nutrition import MealLog, WaterLog
from schemas.schemas import MealLogCreate, WaterLogUpdate
from routers.auth import current_user
from models.user import User

router = APIRouter()


@router.post("/meals")
async def log_meal(body: MealLogCreate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    meal = MealLog(user_id=u.id, **body.model_dump())
    db.add(meal)
    await db.flush()
    await db.refresh(meal)
    return meal


@router.get("/meals")
async def get_meals(log_date: date = Query(default=None), db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    d = log_date or date.today()
    res = await db.execute(select(MealLog).where(and_(MealLog.user_id == u.id, MealLog.log_date == d)))
    return res.scalars().all()


@router.delete("/meals/{mid}", status_code=204)
async def delete_meal(mid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    meal = (await db.execute(select(MealLog).where(and_(MealLog.id == mid, MealLog.user_id == u.id)))).scalar_one_or_none()
    if not meal:
        raise HTTPException(404)
    await db.delete(meal)


@router.get("/summary")
async def daily_summary(log_date: date = Query(default=None), db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    d = log_date or date.today()
    res = await db.execute(
        select(
            func.sum(MealLog.calories), func.sum(MealLog.protein_g),
            func.sum(MealLog.carbs_g), func.sum(MealLog.fat_g),
            func.sum(MealLog.fiber_g), func.sum(MealLog.sodium_mg)
        ).where(and_(MealLog.user_id == u.id, MealLog.log_date == d))
    )
    row = res.one()
    return {
        "calories": row[0] or 0, "protein_g": row[1] or 0, "carbs_g": row[2] or 0,
        "fat_g": row[3] or 0, "fiber_g": row[4] or 0, "sodium_mg": row[5] or 0,
        "calorie_goal": u.daily_calorie_goal
    }


@router.get("/water")
async def get_water(log_date: date = Query(default=None), db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    d = log_date or date.today()
    w = (await db.execute(select(WaterLog).where(and_(WaterLog.user_id == u.id, WaterLog.log_date == d)))).scalar_one_or_none()
    if not w:
        return {"cups_filled": 0, "goal_ml": u.daily_water_goal_ml}
    return {"cups_filled": w.cups_filled, "amount_ml": w.amount_ml, "goal_ml": u.daily_water_goal_ml}


@router.put("/water")
async def update_water(body: WaterLogUpdate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    w = (await db.execute(select(WaterLog).where(and_(WaterLog.user_id == u.id, WaterLog.log_date == body.log_date)))).scalar_one_or_none()
    cups = body.cups_filled
    ml = cups * (u.daily_water_goal_ml // 8)
    if w:
        w.cups_filled = cups
        w.amount_ml = ml
    else:
        w = WaterLog(user_id=u.id, cups_filled=cups, amount_ml=ml, log_date=body.log_date)
        db.add(w)
    await db.flush()
    await db.refresh(w)
    return w
