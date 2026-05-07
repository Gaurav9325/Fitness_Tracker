from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from datetime import date
from database import get_db
from models.progress import ProgressEntry
from schemas.schemas import ProgressEntryCreate, ProgressEntryResponse
from routers.auth import current_user
from services.cloudinary_service import upload_image
from models.user import User

router = APIRouter()


@router.post("/entries")
async def create_entry(body: ProgressEntryCreate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    entry = ProgressEntry(user_id=u.id, **body.model_dump())
    db.add(entry)
    await db.flush()
    await db.refresh(entry)
    return entry


@router.get("/entries")
async def list_entries(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    res = await db.execute(
        select(ProgressEntry).where(ProgressEntry.user_id == u.id)
        .order_by(ProgressEntry.entry_date.desc())
    )
    return res.scalars().all()


@router.get("/entries/{eid}")
async def get_entry(eid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    e = (await db.execute(select(ProgressEntry).where(
        and_(ProgressEntry.id == eid, ProgressEntry.user_id == u.id)
    ))).scalar_one_or_none()
    if not e:
        raise HTTPException(404)
    return e


@router.post("/entries/{eid}/photos")
async def upload_progress_photo(
    eid: int,
    position: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    u: User = Depends(current_user)
):
    e = (await db.execute(select(ProgressEntry).where(
        and_(ProgressEntry.id == eid, ProgressEntry.user_id == u.id)
    ))).scalar_one_or_none()
    if not e:
        raise HTTPException(404)
    contents = await file.read()
    url = await upload_image(contents, folder=f"fitpro/progress/{u.id}", public_id=f"{eid}_{position}")
    if position == "front":
        e.photo_front_url = url
    elif position == "side":
        e.photo_side_url = url
    elif position == "back":
        e.photo_back_url = url
    else:
        raise HTTPException(400, "position must be front/side/back")
    await db.flush()
    await db.refresh(e)
    return e


@router.get("/chart/{metric}")
async def metric_chart(metric: str, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    valid = {"weight_kg", "body_fat_pct", "chest_cm", "waist_cm", "hips_cm", "arms_cm", "thighs_cm"}
    if metric not in valid:
        raise HTTPException(400, "Invalid metric")
    res = await db.execute(
        select(ProgressEntry).where(ProgressEntry.user_id == u.id)
        .order_by(ProgressEntry.entry_date)
    )
    entries = res.scalars().all()
    data = [{"date": str(e.entry_date), "value": getattr(e, metric)} for e in entries if getattr(e, metric) is not None]
    if len(data) >= 7:
        for i in range(6, len(data)):
            avg = sum(d["value"] for d in data[i - 6:i + 1]) / 7
            data[i]["rolling_avg"] = round(avg, 2)
    return {"metric": metric, "data": data}
