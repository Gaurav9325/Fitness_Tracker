from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from database import get_db
from models.community import Post, PostLike, Comment, Challenge, ChallengeParticipant, Badge, UserBadge, Video
from schemas.schemas import PostCreate, CommentCreate
from routers.auth import current_user
from models.user import User

router = APIRouter()


@router.get("/feed")
async def get_feed(skip: int = 0, limit: int = 20, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    posts = (await db.execute(
        select(Post).order_by(Post.created_at.desc()).offset(skip).limit(limit)
    )).scalars().all()
    result = []
    for p in posts:
        author = (await db.execute(select(User).where(User.id == p.user_id))).scalar_one_or_none()
        liked = (await db.execute(
            select(PostLike).where(and_(PostLike.post_id == p.id, PostLike.user_id == u.id))
        )).scalar_one_or_none()
        result.append({
            "id": p.id, "user_id": p.user_id, "post_type": p.post_type,
            "content": p.content, "image_url": p.image_url,
            "likes_count": p.likes_count, "comments_count": p.comments_count,
            "created_at": p.created_at.isoformat(),
            "author_name": author.full_name if author else "Unknown",
            "author_avatar": author.avatar_url if author else None,
            "is_liked": liked is not None
        })
    return result


@router.post("/posts")
async def create_post(body: PostCreate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    post = Post(user_id=u.id, **body.model_dump())
    db.add(post)
    await db.flush()
    await db.refresh(post)
    return post


@router.post("/posts/{pid}/like")
async def toggle_like(pid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    post = (await db.execute(select(Post).where(Post.id == pid))).scalar_one_or_none()
    if not post:
        raise HTTPException(404)
    like = (await db.execute(
        select(PostLike).where(and_(PostLike.post_id == pid, PostLike.user_id == u.id))
    )).scalar_one_or_none()
    if like:
        await db.delete(like)
        post.likes_count = max(0, post.likes_count - 1)
        return {"liked": False}
    else:
        db.add(PostLike(post_id=pid, user_id=u.id))
        post.likes_count += 1
        return {"liked": True}


@router.get("/posts/{pid}/comments")
async def get_comments(pid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    comments = (await db.execute(
        select(Comment).where(and_(Comment.post_id == pid, Comment.parent_id == None))
        .order_by(Comment.created_at)
    )).scalars().all()
    result = []
    for c in comments:
        author = (await db.execute(select(User).where(User.id == c.user_id))).scalar_one_or_none()
        replies_raw = (await db.execute(select(Comment).where(Comment.parent_id == c.id))).scalars().all()
        replies = []
        for r in replies_raw:
            ra = (await db.execute(select(User).where(User.id == r.user_id))).scalar_one_or_none()
            replies.append({"id": r.id, "content": r.content, "created_at": r.created_at.isoformat(),
                            "author_name": ra.full_name if ra else "Unknown"})
        result.append({"id": c.id, "content": c.content, "created_at": c.created_at.isoformat(),
                       "author_name": author.full_name if author else "Unknown", "replies": replies})
    return result


@router.post("/posts/{pid}/comments")
async def add_comment(pid: int, body: CommentCreate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    post = (await db.execute(select(Post).where(Post.id == pid))).scalar_one_or_none()
    if not post:
        raise HTTPException(404)
    c = Comment(post_id=pid, user_id=u.id, content=body.content, parent_id=body.parent_id)
    post.comments_count += 1
    db.add(c)
    await db.flush()
    await db.refresh(c)
    return c


@router.get("/challenges")
async def list_challenges(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    chs = (await db.execute(select(Challenge).where(Challenge.is_active == True))).scalars().all()
    result = []
    for ch in chs:
        joined = (await db.execute(select(ChallengeParticipant).where(
            and_(ChallengeParticipant.challenge_id == ch.id, ChallengeParticipant.user_id == u.id)
        ))).scalar_one_or_none()
        count = len(ch.participants)
        result.append({
            "id": ch.id, "title": ch.title, "description": ch.description,
            "metric": ch.metric, "target_value": ch.target_value,
            "start_date": ch.start_date.isoformat(), "end_date": ch.end_date.isoformat(),
            "participant_count": count, "is_joined": joined is not None,
            "my_value": joined.current_value if joined else 0
        })
    return result


@router.post("/challenges/{cid}/join")
async def join_challenge(cid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    ch = (await db.execute(select(Challenge).where(Challenge.id == cid))).scalar_one_or_none()
    if not ch:
        raise HTTPException(404)
    existing = (await db.execute(select(ChallengeParticipant).where(
        and_(ChallengeParticipant.challenge_id == cid, ChallengeParticipant.user_id == u.id)
    ))).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        return {"joined": False}
    db.add(ChallengeParticipant(challenge_id=cid, user_id=u.id))
    return {"joined": True}


@router.get("/challenges/{cid}/leaderboard")
async def leaderboard(cid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    participants = (await db.execute(
        select(ChallengeParticipant).where(ChallengeParticipant.challenge_id == cid)
        .order_by(ChallengeParticipant.current_value.desc()).limit(10)
    )).scalars().all()
    result = []
    for rank, p in enumerate(participants, 1):
        user = (await db.execute(select(User).where(User.id == p.user_id))).scalar_one_or_none()
        result.append({"rank": rank, "user_name": user.full_name if user else "Unknown",
                       "value": p.current_value, "is_me": p.user_id == u.id})
    return result


@router.get("/badges")
async def get_badges(db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    ubs = (await db.execute(select(UserBadge).where(UserBadge.user_id == u.id))).scalars().all()
    result = []
    for ub in ubs:
        badge = (await db.execute(select(Badge).where(Badge.id == ub.badge_id))).scalar_one_or_none()
        if badge:
            result.append({"id": ub.id, "badge_id": ub.badge_id, "name": badge.name,
                           "description": badge.description, "icon": badge.icon,
                           "is_pinned": ub.is_pinned, "earned_at": ub.earned_at.isoformat()})
    return result


@router.patch("/badges/{ubid}/pin")
async def pin_badge(ubid: int, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    ub = (await db.execute(select(UserBadge).where(
        and_(UserBadge.id == ubid, UserBadge.user_id == u.id)
    ))).scalar_one_or_none()
    if not ub:
        raise HTTPException(404)
    ub.is_pinned = not ub.is_pinned
    return {"is_pinned": ub.is_pinned}


@router.get("/videos")
async def list_videos(
    level: str = Query(""), muscle_group: str = Query(""),
    equipment: str = Query(""), duration_max: int = Query(0),
    skip: int = 0, limit: int = 24,
    db: AsyncSession = Depends(get_db), u: User = Depends(current_user)
):
    stmt = select(Video)
    if level:
        stmt = stmt.where(Video.level == level)
    if muscle_group:
        stmt = stmt.where(Video.muscle_groups.contains(muscle_group))
    if equipment:
        stmt = stmt.where(Video.equipment.contains(equipment))
    if duration_max:
        stmt = stmt.where(Video.duration_seconds <= duration_max)
    if not u.is_premium:
        stmt = stmt.where(Video.is_premium == False)
    stmt = stmt.offset(skip).limit(limit)
    return (await db.execute(stmt)).scalars().all()
