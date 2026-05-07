from fastapi import APIRouter, Depends, HTTPException, Response, Request, UploadFile, File
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import bcrypt, jwt, httpx
from datetime import datetime, timedelta
from urllib.parse import urlencode
from database import get_db
from models.user import User
from schemas.schemas import RegisterRequest, LoginRequest, TokenResponse, RefreshRequest, UserUpdate, UserResponse
from config import settings

router = APIRouter()


def hash_password(p: str) -> str:
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p: str, h: str) -> bool:
    return bcrypt.checkpw(p.encode(), h.encode())


def make_access(user_id: int, email: str) -> str:
    return jwt.encode(
        {"sub": str(user_id), "email": email,
         "exp": datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
         "type": "access"},
        settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )


def make_refresh(user_id: int) -> str:
    return jwt.encode(
        {"sub": str(user_id),
         "exp": datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
         "type": "refresh"},
        settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )


async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    uid = getattr(request.state, "user_id", None)
    if not uid:
        raise HTTPException(401)
    user = (await db.execute(select(User).where(User.id == int(uid)))).scalar_one_or_none()
    if not user:
        raise HTTPException(404, "User not found")
    return user


def set_cookies(response: Response, access: str, refresh: str):
    response.set_cookie("access_token", access, httponly=True, max_age=900, samesite="lax")
    response.set_cookie("refresh_token", refresh, httponly=True, max_age=604800, samesite="lax")


@router.post("/register", response_model=TokenResponse)
async def register(body: RegisterRequest, response: Response, db: AsyncSession = Depends(get_db)):
    if (await db.execute(select(User).where(User.email == body.email))).scalar_one_or_none():
        raise HTTPException(400, "Email already registered")
    user = User(email=body.email, hashed_password=hash_password(body.password), full_name=body.full_name)
    db.add(user)
    await db.flush()
    await db.refresh(user)
    a, r = make_access(user.id, user.email), make_refresh(user.id)
    set_cookies(response, a, r)
    return TokenResponse(access_token=a, refresh_token=r)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
    if not user or not user.hashed_password or not verify_password(body.password, user.hashed_password):
        raise HTTPException(401, "Invalid credentials")
    a, r = make_access(user.id, user.email), make_refresh(user.id)
    set_cookies(response, a, r)
    return TokenResponse(access_token=a, refresh_token=r)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, response: Response, db: AsyncSession = Depends(get_db)):
    try:
        p = jwt.decode(body.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        if p.get("type") != "refresh":
            raise HTTPException(401, "Invalid token type")
        user_id = int(p["sub"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid refresh token")
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(404)
    a, r = make_access(user.id, user.email), make_refresh(user.id)
    set_cookies(response, a, r)
    return TokenResponse(access_token=a, refresh_token=r)


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    response.delete_cookie("refresh_token")
    return {"message": "Logged out"}


@router.get("/me", response_model=UserResponse)
async def get_me(u: User = Depends(current_user)):
    return u


@router.patch("/me", response_model=UserResponse)
async def update_me(body: UserUpdate, db: AsyncSession = Depends(get_db), u: User = Depends(current_user)):
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(u, k, v)
    u.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(u)
    return u


@router.post("/me/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    u: User = Depends(current_user)
):
    from services.cloudinary_service import upload_avatar as _upload
    contents = await file.read()
    url = await _upload(contents, u.id)
    u.avatar_url = url
    u.updated_at = datetime.utcnow()
    await db.flush()
    await db.refresh(u)
    return u


@router.get("/google")
async def google_oauth():
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
    })
    return RedirectResponse(url)


@router.get("/google/callback")
async def google_callback(code: str, response: Response, db: AsyncSession = Depends(get_db)):
    async with httpx.AsyncClient() as client:
        td = (await client.post("https://oauth2.googleapis.com/token", data={
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "grant_type": "authorization_code",
        })).json()
        ui = (await client.get(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {td['access_token']}"}
        )).json()

    gid, email = ui["sub"], ui["email"]
    name = ui.get("name", "")
    avatar = ui.get("picture", None)

    user = (await db.execute(select(User).where(User.google_id == gid))).scalar_one_or_none()
    if not user:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user:
            user.google_id = gid
        else:
            user = User(email=email, google_id=gid, full_name=name, avatar_url=avatar)
            db.add(user)
            await db.flush()
            await db.refresh(user)

    a, r = make_access(user.id, user.email), make_refresh(user.id)
    set_cookies(response, a, r)
    return RedirectResponse(f"{settings.FRONTEND_URL}/dashboard.html")
