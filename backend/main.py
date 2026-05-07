from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from database import engine, Base
from routers import auth, workouts, nutrition, progress, ai, community, subscriptions
from middleware.auth_middleware import AuthMiddleware
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    scheduler.add_job(auto_adjust_plans, CronTrigger(day_of_week="sun", hour=0, minute=0))
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="FitPro API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(AuthMiddleware)

app.include_router(auth.router,          prefix="/api/auth",          tags=["auth"])
app.include_router(workouts.router,      prefix="/api/workouts",      tags=["workouts"])
app.include_router(nutrition.router,     prefix="/api/nutrition",     tags=["nutrition"])
app.include_router(progress.router,      prefix="/api/progress",      tags=["progress"])
app.include_router(ai.router,            prefix="/api/ai",            tags=["ai"])
app.include_router(community.router,     prefix="/api/community",     tags=["community"])
app.include_router(subscriptions.router, prefix="/api/subscriptions", tags=["subscriptions"])


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


async def auto_adjust_plans():
    from database import AsyncSessionLocal
    from models.workout import WorkoutSession, WorkoutPlan
    from models.user import User
    from sqlalchemy import select, func
    from datetime import datetime, timedelta
    import json

    async with AsyncSessionLocal() as db:
        week_ago = datetime.utcnow() - timedelta(days=7)
        users = (await db.execute(select(User))).scalars().all()
        for user in users:
            count = (await db.execute(
                select(func.count(WorkoutSession.id))
                .where(WorkoutSession.user_id == user.id)
                .where(WorkoutSession.created_at >= week_ago)
                .where(WorkoutSession.completed == True)
            )).scalar() or 0
            plan = (await db.execute(
                select(WorkoutPlan)
                .where(WorkoutPlan.user_id == user.id)
                .where(WorkoutPlan.is_active == True)
            )).scalar_one_or_none()
            if plan:
                data = json.loads(plan.plan_json or "{}")
                target = data.get("days_per_week", 3)
                if count >= target:
                    for day in data.get("days", []):
                        for ex in day.get("exercises", []):
                            if "weight" in ex:
                                ex["weight"] = round(ex["weight"] * 1.025, 2)
                    plan.adjustment_note = "Great job! Weights increased by 2.5% for next week."
                elif count < target - 2:
                    plan.adjustment_note = "You missed some sessions. Consider rescheduling."
                plan.plan_json = json.dumps(data)
        await db.commit()
