"""
FitPro – local development launcher
────────────────────────────────────
Usage:
    pip install -r backend/requirements.txt aiosqlite
    python app.py
Then open: http://localhost:8000
"""

import sys
import os

# ── 1. Path setup ─────────────────────────────────────────────────────────────
ROOT_DIR    = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
sys.path.insert(0, BACKEND_DIR)

# ── 2. Set env vars BEFORE any imports so pydantic-settings picks them up ─────
DB_PATH = os.path.join(ROOT_DIR, "fitpro_local.db")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB_PATH}"
os.environ.setdefault("SECRET_KEY",   "local-dev-secret-do-not-use-in-production")
os.environ.setdefault("ALGORITHM",    "HS256")
os.environ.setdefault("FRONTEND_URL", "http://localhost:8000")

# ── 3. Import real backend database module and PATCH it in place ──────────────
#
# The trick: import the real database.py so its Base class is the one all
# model files will use (they import Base from database at the top of each file).
# Then swap out the engine to use SQLite instead of Postgres.
#
import database as _db   # loads database.py from backend/

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

# Replace the engine with a SQLite one
_db.engine = create_async_engine(
    os.environ["DATABASE_URL"],
    echo=False,
    connect_args={"check_same_thread": False},
)
_db.AsyncSessionLocal = async_sessionmaker(
    _db.engine, class_=AsyncSession, expire_on_commit=False
)

# Patch get_db to use the new session factory
async def get_db():
    async with _db.AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

_db.get_db = get_db

# Now import all models — they all do `from database import Base`
# which will use _db.Base (the real one), so metadata is populated correctly
import models.user       # noqa
import models.workout    # noqa
import models.nutrition  # noqa
import models.progress   # noqa
import models.community  # noqa

# Shorthand references
Base              = _db.Base
engine            = _db.engine
AsyncSessionLocal = _db.AsyncSessionLocal

# ── 4. Build FastAPI app ──────────────────────────────────────────────────────
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from routers import auth, workouts, nutrition, progress, ai, community, subscriptions
from middleware.auth_middleware import AuthMiddleware

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    tables = list(Base.metadata.tables.keys())
    logger.info(f"✅  {len(tables)} tables ready: {tables}")
    print("   Seeding default data...")
    await seed_database()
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

# ── 5. Static files ───────────────────────────────────────────────────────────
UPLOADS_DIR  = os.path.join(ROOT_DIR, "uploads")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
os.makedirs(UPLOADS_DIR, exist_ok=True)

app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR),                        name="uploads")
app.mount("/css",     StaticFiles(directory=os.path.join(FRONTEND_DIR, "css")),  name="css")
app.mount("/js",      StaticFiles(directory=os.path.join(FRONTEND_DIR, "js")),   name="js")


@app.get("/{page}.html", include_in_schema=False)
async def serve_html(page: str):
    fp = os.path.join(FRONTEND_DIR, f"{page}.html")
    return FileResponse(fp) if os.path.isfile(fp) else JSONResponse(status_code=404, content={"detail": "Not found"})


@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


# ── 6. Weekly auto-adjust ─────────────────────────────────────────────────────
async def auto_adjust_plans():
    from models.workout import WorkoutSession, WorkoutPlan
    from models.user import User
    from sqlalchemy import select, func
    from datetime import datetime, timedelta
    import json

    async with AsyncSessionLocal() as db:
        week_ago = datetime.utcnow() - timedelta(days=7)
        for user in (await db.execute(select(User))).scalars().all():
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
                    plan.adjustment_note = "Great job! Weights increased by 2.5%."
                elif count < target - 2:
                    plan.adjustment_note = "You missed some sessions. Consider rescheduling."
                plan.plan_json = json.dumps(data)
        await db.commit()


# ── 7. Entry point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    print("\n🏋️  FitPro – local dev server")
    print("   App      : http://localhost:8000")
    print("   API docs : http://localhost:8000/docs")
    print(f"   DB       : {DB_PATH}\n")
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True, reload_dirs=[BACKEND_DIR])

# ── Seed function (appended) — runs once on first startup ─────────────────────
async def seed_database():
    """Populate exercises, badges, challenges, and videos if tables are empty."""
    from models.workout import Exercise
    from models.community import Badge, Challenge, Video
    from sqlalchemy import select, func
    from datetime import datetime, timedelta

    async with AsyncSessionLocal() as db:
        # ── Exercises ────────────────────────────────────────────────────────
        ex_count = (await db.execute(select(func.count(Exercise.id)))).scalar()
        if ex_count == 0:
            exercises = [
                # Chest
                Exercise(name="Push-ups", muscle_group="chest", equipment="bodyweight", difficulty="beginner", instructions="Start in plank position. Lower chest to floor, push back up. Keep core tight and elbows at 45°."),
                Exercise(name="Wide Push-ups", muscle_group="chest", equipment="bodyweight", difficulty="beginner", instructions="Hands wider than shoulders. Targets outer chest more."),
                Exercise(name="Diamond Push-ups", muscle_group="chest", equipment="bodyweight", difficulty="intermediate", instructions="Hands form a diamond shape. Targets inner chest and triceps."),
                Exercise(name="Decline Push-ups", muscle_group="chest", equipment="bodyweight", difficulty="intermediate", instructions="Feet elevated on a chair. Targets upper chest."),
                Exercise(name="Bench Press", muscle_group="chest", equipment="barbell", difficulty="intermediate", instructions="Lie on bench. Lower bar to chest with elbows at 45°. Drive up explosively."),
                Exercise(name="Dumbbell Flyes", muscle_group="chest", equipment="dumbbells", difficulty="intermediate", instructions="Lie on bench. Arms wide, slight bend in elbows. Bring dumbbells together in arc."),
                Exercise(name="Cable Crossover", muscle_group="chest", equipment="cable", difficulty="intermediate", instructions="Stand between cables. Bring handles together in front of chest."),
                # Back
                Exercise(name="Pull-ups", muscle_group="back", equipment="pull-up bar", difficulty="intermediate", instructions="Hang from bar, pull chin over bar. Full extension at bottom. Squeeze shoulder blades at top."),
                Exercise(name="Inverted Rows", muscle_group="back", equipment="bodyweight", difficulty="beginner", instructions="Lie under a table or bar. Pull chest up to bar, squeeze back."),
                Exercise(name="Superman Hold", muscle_group="back", equipment="bodyweight", difficulty="beginner", instructions="Lie face down. Lift arms and legs simultaneously. Hold for 2 seconds."),
                Exercise(name="Bent-over Row", muscle_group="back", equipment="barbell", difficulty="intermediate", instructions="Hinge forward 45°. Pull bar to lower chest. Squeeze shoulder blades."),
                Exercise(name="Lat Pulldown", muscle_group="back", equipment="cable", difficulty="beginner", instructions="Pull bar to upper chest. Lean back slightly. Full extension at top."),
                Exercise(name="Seated Cable Row", muscle_group="back", equipment="cable", difficulty="beginner", instructions="Pull handle to abdomen. Keep back straight. Squeeze shoulder blades."),
                Exercise(name="Dumbbell Row", muscle_group="back", equipment="dumbbells", difficulty="beginner", instructions="One knee on bench. Pull dumbbell to hip. Keep back flat."),
                # Legs
                Exercise(name="Squats", muscle_group="legs", equipment="bodyweight", difficulty="beginner", instructions="Feet shoulder-width apart. Sit back and down. Knees track over toes. Full depth."),
                Exercise(name="Goblet Squat", muscle_group="legs", equipment="dumbbells", difficulty="beginner", instructions="Hold weight at chest. Squat deep. Elbows inside knees at bottom."),
                Exercise(name="Barbell Back Squat", muscle_group="legs", equipment="barbell", difficulty="intermediate", instructions="Bar on traps. Brace core. Squat to parallel or below. Drive through heels."),
                Exercise(name="Lunges", muscle_group="legs", equipment="bodyweight", difficulty="beginner", instructions="Step forward. Lower back knee toward floor. Drive through front heel to return."),
                Exercise(name="Romanian Deadlift", muscle_group="legs", equipment="barbell", difficulty="intermediate", instructions="Hinge at hips, soft knees. Bar slides down legs. Feel hamstring stretch. Drive hips forward."),
                Exercise(name="Leg Press", muscle_group="legs", equipment="machine", difficulty="beginner", instructions="Feet shoulder-width on platform. Lower until 90°. Press through heels."),
                Exercise(name="Calf Raises", muscle_group="legs", equipment="bodyweight", difficulty="beginner", instructions="Stand on edge of step. Rise up on toes. Full range of motion. Slow and controlled."),
                Exercise(name="Glute Bridges", muscle_group="legs", equipment="bodyweight", difficulty="beginner", instructions="Lie on back, knees bent. Drive hips up. Squeeze glutes hard at top. Hold 2s."),
                Exercise(name="Wall Sit", muscle_group="legs", equipment="bodyweight", difficulty="beginner", instructions="Back against wall. Thighs parallel to floor. Hold as long as possible."),
                Exercise(name="Step-ups", muscle_group="legs", equipment="bodyweight", difficulty="beginner", instructions="Step onto box or step. Drive through heel. Fully extend hip at top."),
                # Shoulders
                Exercise(name="Pike Push-ups", muscle_group="shoulders", equipment="bodyweight", difficulty="intermediate", instructions="Form inverted V shape. Lower head toward floor. Targets shoulders like OHP."),
                Exercise(name="Overhead Press", muscle_group="shoulders", equipment="barbell", difficulty="intermediate", instructions="Press bar overhead from shoulder height. Full lockout. Keep core braced."),
                Exercise(name="Dumbbell Shoulder Press", muscle_group="shoulders", equipment="dumbbells", difficulty="beginner", instructions="Press dumbbells overhead. Don't flare elbows excessively."),
                Exercise(name="Lateral Raises", muscle_group="shoulders", equipment="dumbbells", difficulty="beginner", instructions="Raise arms out to sides to shoulder height. Slight bend in elbow. Control lowering."),
                Exercise(name="Face Pulls", muscle_group="shoulders", equipment="cable", difficulty="beginner", instructions="Pull rope to face level. Elbows high. Great for rear deltoids and rotator cuff."),
                # Arms
                Exercise(name="Bicep Curls", muscle_group="arms", equipment="dumbbells", difficulty="beginner", instructions="Curl weights up. Squeeze bicep at top. Slow eccentric (lowering) phase."),
                Exercise(name="Hammer Curls", muscle_group="arms", equipment="dumbbells", difficulty="beginner", instructions="Neutral grip (thumbs up). Curl up. Also works brachialis for arm thickness."),
                Exercise(name="Tricep Dips", muscle_group="arms", equipment="bodyweight", difficulty="intermediate", instructions="Hands on chair behind you. Lower until elbows 90°. Press back up."),
                Exercise(name="Skull Crushers", muscle_group="arms", equipment="barbell", difficulty="intermediate", instructions="Lie on bench. Lower bar to forehead. Extend arms to lockout."),
                Exercise(name="Tricep Pushdowns", muscle_group="arms", equipment="cable", difficulty="beginner", instructions="Push rope or bar down. Fully extend arms. Keep elbows at sides."),
                # Core
                Exercise(name="Plank", muscle_group="core", equipment="bodyweight", difficulty="beginner", instructions="Forearms on floor. Body in straight line. Brace core. Don't let hips sag or rise."),
                Exercise(name="Side Plank", muscle_group="core", equipment="bodyweight", difficulty="beginner", instructions="Support on one forearm. Hips stacked. Hold position. Both sides."),
                Exercise(name="Bicycle Crunches", muscle_group="core", equipment="bodyweight", difficulty="beginner", instructions="Elbow to opposite knee. Extend other leg. Slow and controlled. Don't pull neck."),
                Exercise(name="Russian Twists", muscle_group="core", equipment="bodyweight", difficulty="beginner", instructions="Seated, lean back 45°. Rotate torso side to side. Add weight to progress."),
                Exercise(name="Hollow Body Hold", muscle_group="core", equipment="bodyweight", difficulty="intermediate", instructions="Lie on back. Arms overhead, legs straight. Lower back pressed to floor. Hold."),
                Exercise(name="Dead Bug", muscle_group="core", equipment="bodyweight", difficulty="beginner", instructions="Lie on back. Opposite arm/leg extend toward floor. Lower back stays flat."),
                Exercise(name="Mountain Climbers", muscle_group="core", equipment="bodyweight", difficulty="beginner", instructions="From plank position, drive knees to chest alternately. Keep hips level."),
                Exercise(name="Hanging Leg Raises", muscle_group="core", equipment="pull-up bar", difficulty="intermediate", instructions="Hang from bar. Raise legs to 90° or higher. Control the lowering."),
                # Cardio
                Exercise(name="Burpees", muscle_group="cardio", equipment="bodyweight", difficulty="intermediate", instructions="Jump up, hands to floor, jump feet back to plank, push-up, jump feet forward, jump up with arms overhead."),
                Exercise(name="Jump Rope", muscle_group="cardio", equipment="jump rope", difficulty="beginner", instructions="Stay on balls of feet. Minimal ground contact. Wrists do the rotation, not arms."),
                Exercise(name="High Knees", muscle_group="cardio", equipment="bodyweight", difficulty="beginner", instructions="Run in place, driving knees to hip height. Pump arms. Land softly on balls of feet."),
                Exercise(name="Box Jumps", muscle_group="cardio", equipment="box", difficulty="intermediate", instructions="Jump onto box, land softly with bent knees. Step down. Build height gradually."),
                Exercise(name="Squat Jumps", muscle_group="cardio", equipment="bodyweight", difficulty="intermediate", instructions="Squat down, explode upward. Land softly, immediately go into next squat."),
            ]
            for ex in exercises:
                db.add(ex)

        # ── Badges ───────────────────────────────────────────────────────────
        badge_count = (await db.execute(select(func.count(Badge.id)))).scalar()
        if badge_count == 0:
            badges = [
                Badge(name="First Workout", description="Complete your first workout session", icon="🏋️", trigger_type="workout_count", trigger_value=1),
                Badge(name="Week Warrior", description="Complete 7 workout sessions", icon="💪", trigger_type="workout_count", trigger_value=7),
                Badge(name="Monthly Grind", description="Complete 20 workout sessions", icon="🔥", trigger_type="workout_count", trigger_value=20),
                Badge(name="Century Club", description="Complete 100 workout sessions", icon="💯", trigger_type="workout_count", trigger_value=100),
                Badge(name="Streak Starter", description="Work out 3 days in a row", icon="⚡", trigger_type="streak", trigger_value=3),
                Badge(name="Iron Will", description="Work out 7 days in a row", icon="🦾", trigger_type="streak", trigger_value=7),
            ]
            for b in badges:
                db.add(b)

        # ── Challenges ───────────────────────────────────────────────────────
        ch_count = (await db.execute(select(func.count(Challenge.id)))).scalar()
        if ch_count == 0:
            now = datetime.utcnow()
            challenges = [
                Challenge(title="30-Day Push-up Challenge", description="Complete 1000 total push-ups this month", metric="push_ups", target_value=1000, start_date=now, end_date=now + timedelta(days=30), is_active=True),
                Challenge(title="April Step Challenge", description="Walk 100,000 steps this month", metric="steps", target_value=100000, start_date=now, end_date=now + timedelta(days=30), is_active=True),
                Challenge(title="Weekly Plank Hold", description="Accumulate 10 minutes of planking this week", metric="plank_seconds", target_value=600, start_date=now, end_date=now + timedelta(days=7), is_active=True),
                Challenge(title="5 Workouts This Week", description="Log 5 completed workouts this week", metric="workouts", target_value=5, start_date=now, end_date=now + timedelta(days=7), is_active=True),
            ]
            for ch in challenges:
                db.add(ch)

        # ── Videos ───────────────────────────────────────────────────────────
        vid_count = (await db.execute(select(func.count(Video.id)))).scalar()
        if vid_count == 0:
            videos = [
                Video(title="Full Body Beginner Workout", description="Perfect for beginners. No equipment needed.", duration_seconds=1200, thumbnail_url="https://img.youtube.com/vi/UBMk30rjy0o/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=UBMk30rjy0o", level="beginner", muscle_groups='["full body"]', equipment='["bodyweight"]', is_premium=False),
                Video(title="20-Min HIIT Workout", description="High intensity interval training. Burns maximum calories.", duration_seconds=1200, thumbnail_url="https://img.youtube.com/vi/ml6cT4AZdqI/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=ml6cT4AZdqI", level="intermediate", muscle_groups='["full body", "cardio"]', equipment='["bodyweight"]', is_premium=False),
                Video(title="5-Minute Ab Workout", description="Core blaster. Do this every day.", duration_seconds=300, thumbnail_url="https://img.youtube.com/vi/AnYl6Nk9GOA/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=AnYl6Nk9GOA", level="beginner", muscle_groups='["core"]', equipment='["bodyweight"]', is_premium=False),
                Video(title="30-Min Strength Training", description="Build muscle with minimal equipment.", duration_seconds=1800, thumbnail_url="https://img.youtube.com/vi/R6gZoAzAhCg/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=R6gZoAzAhCg", level="intermediate", muscle_groups='["chest", "back", "legs"]', equipment='["dumbbells"]', is_premium=False),
                Video(title="Yoga for Athletes", description="Improve flexibility and prevent injury.", duration_seconds=1800, thumbnail_url="https://img.youtube.com/vi/v7AYKMP6rOE/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=v7AYKMP6rOE", level="beginner", muscle_groups='["full body"]', equipment='["bodyweight"]', is_premium=False),
                Video(title="Advanced HIIT & Strength", description="Advanced combo — not for the faint of heart!", duration_seconds=2700, thumbnail_url="https://img.youtube.com/vi/Mvo2snJGhtM/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=Mvo2snJGhtM", level="advanced", muscle_groups='["full body"]', equipment='["bodyweight"]', is_premium=True),
                Video(title="Legs & Glutes Burner", description="Targeted lower body workout.", duration_seconds=1500, thumbnail_url="https://img.youtube.com/vi/2pLT-olgUJs/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=2pLT-olgUJs", level="intermediate", muscle_groups='["legs"]', equipment='["bodyweight"]', is_premium=False),
                Video(title="Upper Body Push Workout", description="Chest, shoulders, triceps focused.", duration_seconds=1800, thumbnail_url="https://img.youtube.com/vi/IODxDxX7oi4/maxresdefault.jpg", video_url="https://www.youtube.com/watch?v=IODxDxX7oi4", level="intermediate", muscle_groups='["chest", "shoulders", "arms"]', equipment='["dumbbells"]', is_premium=False),
            ]
            for v in videos:
                db.add(v)

        await db.commit()
        # Report what was seeded
        ex_total = (await db.execute(select(func.count(Exercise.id)))).scalar()
        print(f"   Exercises: {ex_total} | Badges: {(await db.execute(select(func.count(Badge.id)))).scalar()} | Challenges: {(await db.execute(select(func.count(Challenge.id)))).scalar()} | Videos: {(await db.execute(select(func.count(Video.id)))).scalar()}")
