from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from datetime import datetime
import json
from database import get_db
from models.workout import Exercise, WorkoutSession, WorkoutTemplate, WeeklySchedule, WorkoutPlan, PersonalRecord
from models.community import Badge, UserBadge
from schemas.schemas import WorkoutSessionCreate, WorkoutSessionUpdate, TemplateCreate, WeeklyScheduleUpdate
from routers.auth import current_user
from models.user import User

router = APIRouter()


async def check_and_award_badges(user: User, db: AsyncSession):
    count_res = await db.execute(
        select(func.count(WorkoutSession.id))
        .where(WorkoutSession.user_id == user.id)
        .where(WorkoutSession.completed == True)
    )
    total = count_res.scalar() or 0
    badges_res = await db.execute(select(Badge).where(Badge.trigger_type == "workout_count"))
    for badge in badges_res.scalars().all():
        if total >= badge.trigger_value:
            existing = (await db.execute(
                select(UserBadge).where(and_(UserBadge.user_id == user.id, UserBadge.badge_id == badge.id))
            )).scalar_one_or_none()
            if not existing:
                db.add(UserBadge(user_id=user.id, badge_id=badge.id))

    today = datetime.utcnow().date()
    if user.last_workout_date:
        diff = (today - user.last_workout_date.date()).days
        if diff == 1:
            user.streak_count += 1
        elif diff > 1:
            user.streak_count = 1
    else:
        user.streak_count = 1
    user.last_workout_date = datetime.utcnow()


@router.get("/exercises")
async def list_exercises(
    q: str = Query(""), muscle_group: str = Query(""), equipment: str = Query(""),
    skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)
):
    stmt = select(Exercise)
    if q:
        stmt = stmt.where(Exercise.name.ilike(f"%{q}%"))
    if muscle_group:
        stmt = stmt.where(Exercise.muscle_group == muscle_group)
    if equipment:
        stmt = stmt.where(Exercise.equipment == equipment)
    stmt = stmt.offset(skip).limit(limit)
    return (await db.execute(stmt)).scalars().all()


@router.get("/exercises/{eid}")
async def get_exercise(eid: int, db: AsyncSession = Depends(get_db)):
    ex = (await db.execute(select(Exercise).where(Exercise.id == eid))).scalar_one_or_none()
    if not ex:
        raise HTTPException(404)
    return ex


@router.post("/sessions")
async def create_session(body: WorkoutSessionCreate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    session = WorkoutSession(user_id=u.id, name=body.name, notes=body.notes)
    db.add(session)
    await db.flush()
    await db.refresh(session)
    return session


@router.get("/sessions")
async def list_sessions(skip: int = 0, limit: int = 20, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    res = await db.execute(
        select(WorkoutSession).where(WorkoutSession.user_id == u.id)
        .order_by(WorkoutSession.created_at.desc()).offset(skip).limit(limit)
    )
    return res.scalars().all()


@router.get("/sessions/{sid}")
async def get_session(sid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    s = (await db.execute(select(WorkoutSession).where(
        and_(WorkoutSession.id == sid, WorkoutSession.user_id == u.id)
    ))).scalar_one_or_none()
    if not s:
        raise HTTPException(404)
    return s


@router.patch("/sessions/{sid}")
async def update_session(sid: int, body: WorkoutSessionUpdate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    s = (await db.execute(select(WorkoutSession).where(
        and_(WorkoutSession.id == sid, WorkoutSession.user_id == u.id)
    ))).scalar_one_or_none()
    if not s:
        raise HTTPException(404)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(s, k, v)
    if body.completed:
        await check_and_award_badges(u, db)
        if body.sets_json:
            sets = json.loads(body.sets_json)
            for ws in sets:
                eid = ws.get("exercise_id")
                if not eid:
                    continue
                pr = (await db.execute(
                    select(PersonalRecord).where(and_(PersonalRecord.user_id == u.id, PersonalRecord.exercise_id == eid))
                )).scalar_one_or_none()
                w = ws.get("weight_kg", 0)
                if not pr:
                    db.add(PersonalRecord(user_id=u.id, exercise_id=eid,
                                          exercise_name=ws.get("exercise_name", ""), best_weight_kg=w,
                                          best_reps=ws.get("reps", 0)))
                elif w > pr.best_weight_kg:
                    pr.best_weight_kg = w
                    pr.achieved_at = datetime.utcnow()
    await db.flush()
    await db.refresh(s)
    return s


@router.delete("/sessions/{sid}", status_code=204)
async def delete_session(sid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    s = (await db.execute(select(WorkoutSession).where(
        and_(WorkoutSession.id == sid, WorkoutSession.user_id == u.id)
    ))).scalar_one_or_none()
    if not s:
        raise HTTPException(404)
    await db.delete(s)


@router.get("/templates")
async def list_templates(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    return (await db.execute(select(WorkoutTemplate).where(WorkoutTemplate.user_id == u.id))).scalars().all()


@router.post("/templates")
async def create_template(body: TemplateCreate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    t = WorkoutTemplate(user_id=u.id, name=body.name, description=body.description, exercises_json=body.exercises_json)
    db.add(t)
    await db.flush()
    await db.refresh(t)
    return t


@router.get("/schedule")
async def get_schedule(week_start: str, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    dt = datetime.fromisoformat(week_start.replace('Z', '+00:00').replace('.000+00:00', '+00:00')).replace(tzinfo=None)
    sched = (await db.execute(select(WeeklySchedule).where(
        and_(WeeklySchedule.user_id == u.id, WeeklySchedule.week_start == dt)
    ))).scalar_one_or_none()
    if not sched:
        return {"week_data": "{}", "week_start": week_start}
    return sched


@router.put("/schedule")
async def upsert_schedule(body: WeeklyScheduleUpdate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    week_dt = body.week_start.replace(tzinfo=None) if hasattr(body.week_start, 'replace') else body.week_start
    sched = (await db.execute(select(WeeklySchedule).where(
        and_(WeeklySchedule.user_id == u.id, WeeklySchedule.week_start == week_dt)
    ))).scalar_one_or_none()
    if sched:
        sched.week_data = body.week_data
        sched.updated_at = datetime.utcnow()
    else:
        sched = WeeklySchedule(user_id=u.id, week_data=body.week_data, week_start=week_dt)
        db.add(sched)
    await db.flush()
    await db.refresh(sched)
    return sched


@router.get("/records")
async def get_prs(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    return (await db.execute(
        select(PersonalRecord).where(PersonalRecord.user_id == u.id)
        .order_by(PersonalRecord.best_weight_kg.desc())
    )).scalars().all()


@router.get("/plan")
async def get_plan(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    plan = (await db.execute(select(WorkoutPlan).where(
        and_(WorkoutPlan.user_id == u.id, WorkoutPlan.is_active == True)
    ))).scalar_one_or_none()
    if not plan:
        raise HTTPException(404, "No active plan")
    return plan
