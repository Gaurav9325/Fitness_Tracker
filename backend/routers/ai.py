from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json
from database import get_db
from models.community import ChatMessage
from models.workout import WorkoutPlan          # correct source
from schemas.schemas import PlanGenerateRequest, ChatRequest
from routers.auth import current_user
from services.openai_service import generate_workout_plan, stream_chat
from models.user import User

router = APIRouter()


@router.post("/generate-plan")
async def gen_plan(body: PlanGenerateRequest, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    plan_data = await generate_workout_plan(
        fitness_goal=body.fitness_goal, equipment=body.equipment,
        experience_level=body.experience_level, days_per_week=body.days_per_week,
        session_duration_minutes=body.session_duration_minutes
    )
    await db.execute(
        WorkoutPlan.__table__.update()
        .where(WorkoutPlan.user_id == u.id)
        .values(is_active=False)
    )
    plan = WorkoutPlan(
        user_id=u.id, name=f"{body.fitness_goal} Plan",
        plan_json=json.dumps(plan_data), is_active=True
    )
    db.add(plan)
    await db.flush()
    await db.refresh(plan)
    return {"plan": plan_data, "plan_id": plan.id}


@router.post("/chat")
async def chat(body: ChatRequest, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    history = (await db.execute(
        select(ChatMessage).where(ChatMessage.user_id == u.id)
        .order_by(ChatMessage.created_at.desc()).limit(20)
    )).scalars().all()
    history.reverse()
    messages = [{"role": m.role, "content": m.content} for m in history]
    db.add(ChatMessage(user_id=u.id, role="user", content=body.message))
    await db.flush()

    async def event_generator():
        full = ""
        async for chunk in stream_chat(messages=messages, new_message=body.message):
            full += chunk
            yield f"data: {json.dumps({'chunk': chunk})}\n\n"
        db.add(ChatMessage(user_id=u.id, role="assistant", content=full))
        await db.commit()
        yield f"data: {json.dumps({'done': True})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/chat/history")
async def chat_history(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    msgs = (await db.execute(
        select(ChatMessage).where(ChatMessage.user_id == u.id)
        .order_by(ChatMessage.created_at)
    )).scalars().all()
    return msgs
