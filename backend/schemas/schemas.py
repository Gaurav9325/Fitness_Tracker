from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime, date


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    age: Optional[int] = None
    weight_kg: Optional[float] = None
    height_cm: Optional[float] = None
    fitness_goal: Optional[str] = None
    experience_level: Optional[str] = None
    weekly_availability: Optional[int] = None
    daily_calorie_goal: Optional[int] = None
    daily_water_goal_ml: Optional[int] = None


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    avatar_url: Optional[str]
    age: Optional[int]
    weight_kg: Optional[float]
    height_cm: Optional[float]
    fitness_goal: str
    experience_level: str
    weekly_availability: int
    daily_calorie_goal: int
    daily_water_goal_ml: int
    is_premium: bool
    streak_count: int
    created_at: datetime
    model_config = {"from_attributes": True}


class WorkoutSessionCreate(BaseModel):
    name: str = "Workout"
    notes: str = ""


class WorkoutSessionUpdate(BaseModel):
    name: Optional[str] = None
    notes: Optional[str] = None
    sets_json: Optional[str] = None
    finished_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    total_volume_kg: Optional[float] = None
    completed: Optional[bool] = None


class TemplateCreate(BaseModel):
    name: str
    description: str = ""
    exercises_json: str = "[]"


class WeeklyScheduleUpdate(BaseModel):
    week_data: str
    week_start: datetime


class MealLogCreate(BaseModel):
    meal_type: str
    food_name: str
    serving_size: float = 100.0
    serving_unit: str = "g"
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float = 0.0
    sugar_g: float = 0.0
    sodium_mg: float = 0.0
    log_date: date


class WaterLogUpdate(BaseModel):
    cups_filled: int
    log_date: date


class ProgressEntryCreate(BaseModel):
    entry_date: date
    weight_kg: Optional[float] = None
    body_fat_pct: Optional[float] = None
    chest_cm: Optional[float] = None
    waist_cm: Optional[float] = None
    hips_cm: Optional[float] = None
    arms_cm: Optional[float] = None
    thighs_cm: Optional[float] = None
    notes: str = ""


class ProgressEntryResponse(BaseModel):
    id: int
    entry_date: date
    weight_kg: Optional[float]
    body_fat_pct: Optional[float]
    chest_cm: Optional[float]
    waist_cm: Optional[float]
    hips_cm: Optional[float]
    arms_cm: Optional[float]
    thighs_cm: Optional[float]
    photo_front_url: Optional[str]
    photo_side_url: Optional[str]
    photo_back_url: Optional[str]
    notes: str
    created_at: datetime
    model_config = {"from_attributes": True}


class PlanGenerateRequest(BaseModel):
    fitness_goal: str
    equipment: List[str]
    experience_level: str
    days_per_week: int
    session_duration_minutes: int


class ChatRequest(BaseModel):
    message: str


class PostCreate(BaseModel):
    post_type: str = "custom_post"
    content: str
    image_url: Optional[str] = None


class CommentCreate(BaseModel):
    content: str
    parent_id: Optional[int] = None


class CheckoutRequest(BaseModel):
    price_id: str
    success_url: str
    cancel_url: str
