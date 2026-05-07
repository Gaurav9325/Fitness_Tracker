"""
AI Coach service — works with OR without an OpenAI API key.
- With key: uses GPT-4o for real AI responses
- Without key: uses a built-in fitness knowledge engine (no external calls)
"""
from config import settings
from typing import AsyncGenerator
import json
import re

# ── OpenAI client (lazy, only if key is set) ──────────────────────────────────
_client = None

def _get_client():
    global _client
    if _client is None:
        from openai import AsyncOpenAI
        _client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    return _client

SYSTEM_PROMPT = """You are FitPro Coach, an expert personal trainer and nutritionist with 15+ years of experience.
You provide science-backed, personalized fitness and nutrition advice. You are supportive, motivating, and precise.
When generating workout plans, always return valid JSON. Keep advice actionable and evidence-based."""

# ── Built-in workout plans by goal ────────────────────────────────────────────
BUILTIN_PLANS = {
    "weight_loss": {
        "name": "Fat Burn & Cardio Plan",
        "days_per_week": 4,
        "duration_weeks": 8,
        "days": [
            {"day_name": "Monday", "focus": "Full Body HIIT", "exercises": [
                {"name": "Jumping Jacks", "sets": 3, "reps": "30", "weight": 0, "rest_seconds": 30, "notes": "Keep pace high"},
                {"name": "Burpees", "sets": 3, "reps": "12", "weight": 0, "rest_seconds": 45, "notes": "Full extension at top"},
                {"name": "Mountain Climbers", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Drive knees to chest"},
                {"name": "Squat Jumps", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 45, "notes": "Land softly"},
                {"name": "Push-ups", "sets": 3, "reps": "12", "weight": 0, "rest_seconds": 45, "notes": "Keep core tight"},
            ]},
            {"day_name": "Wednesday", "focus": "Core & Cardio", "exercises": [
                {"name": "Plank", "sets": 3, "reps": "45s", "weight": 0, "rest_seconds": 30, "notes": "Neutral spine"},
                {"name": "High Knees", "sets": 3, "reps": "30s", "weight": 0, "rest_seconds": 30, "notes": "Pump arms"},
                {"name": "Russian Twists", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Control rotation"},
                {"name": "Bicycle Crunches", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Slow and controlled"},
                {"name": "Jump Rope (simulate)", "sets": 3, "reps": "60s", "weight": 0, "rest_seconds": 45, "notes": "Stay on balls of feet"},
            ]},
            {"day_name": "Friday", "focus": "Lower Body Burn", "exercises": [
                {"name": "Bodyweight Squats", "sets": 4, "reps": "20", "weight": 0, "rest_seconds": 45, "notes": "Full depth"},
                {"name": "Reverse Lunges", "sets": 3, "reps": "12 each", "weight": 0, "rest_seconds": 45, "notes": "Step back, knee hovers"},
                {"name": "Glute Bridges", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Squeeze at top"},
                {"name": "Wall Sit", "sets": 3, "reps": "45s", "weight": 0, "rest_seconds": 45, "notes": "90° knee angle"},
                {"name": "Calf Raises", "sets": 3, "reps": "25", "weight": 0, "rest_seconds": 30, "notes": "Full range of motion"},
            ]},
            {"day_name": "Saturday", "focus": "Active Recovery + Stretching", "exercises": [
                {"name": "Light Walk / Jog", "sets": 1, "reps": "20 min", "weight": 0, "rest_seconds": 0, "notes": "Easy pace, zone 2"},
                {"name": "Hip Flexor Stretch", "sets": 2, "reps": "30s each", "weight": 0, "rest_seconds": 15, "notes": "Hold and breathe"},
                {"name": "Hamstring Stretch", "sets": 2, "reps": "30s each", "weight": 0, "rest_seconds": 15, "notes": "Don't bounce"},
            ]},
        ]
    },
    "muscle_gain": {
        "name": "Strength & Hypertrophy Plan",
        "days_per_week": 4,
        "duration_weeks": 8,
        "days": [
            {"day_name": "Monday", "focus": "Chest & Triceps", "exercises": [
                {"name": "Push-ups", "sets": 4, "reps": "15", "weight": 0, "rest_seconds": 60, "notes": "Progress to weighted"},
                {"name": "Wide Push-ups", "sets": 3, "reps": "12", "weight": 0, "rest_seconds": 60, "notes": "Wider than shoulder width"},
                {"name": "Diamond Push-ups", "sets": 3, "reps": "10", "weight": 0, "rest_seconds": 60, "notes": "Triceps focus"},
                {"name": "Dips (chair)", "sets": 3, "reps": "12", "weight": 0, "rest_seconds": 60, "notes": "Keep elbows close"},
                {"name": "Pike Push-ups", "sets": 3, "reps": "10", "weight": 0, "rest_seconds": 60, "notes": "Shoulder focus"},
            ]},
            {"day_name": "Tuesday", "focus": "Back & Biceps", "exercises": [
                {"name": "Pull-ups / Inverted Rows", "sets": 4, "reps": "8", "weight": 0, "rest_seconds": 90, "notes": "Full extension at bottom"},
                {"name": "Superman Hold", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 45, "notes": "Squeeze glutes and back"},
                {"name": "Resistance Band Row", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 60, "notes": "Squeeze shoulder blades"},
                {"name": "Bicep Curls (band/bottle)", "sets": 3, "reps": "15", "weight": 5, "rest_seconds": 60, "notes": "Slow eccentric"},
            ]},
            {"day_name": "Thursday", "focus": "Legs & Glutes", "exercises": [
                {"name": "Squats", "sets": 4, "reps": "15", "weight": 20, "rest_seconds": 90, "notes": "Drive through heels"},
                {"name": "Romanian Deadlift", "sets": 3, "reps": "12", "weight": 20, "rest_seconds": 90, "notes": "Hinge at hips, soft knees"},
                {"name": "Lunges", "sets": 3, "reps": "12 each", "weight": 0, "rest_seconds": 60, "notes": "Step forward, control descent"},
                {"name": "Glute Bridges", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 45, "notes": "Add weight on hips to progress"},
                {"name": "Calf Raises", "sets": 4, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Single leg for more intensity"},
            ]},
            {"day_name": "Saturday", "focus": "Shoulders & Core", "exercises": [
                {"name": "Pike Push-ups", "sets": 4, "reps": "12", "weight": 0, "rest_seconds": 60, "notes": "Move feet closer for more shoulder work"},
                {"name": "Lateral Raises", "sets": 3, "reps": "15", "weight": 5, "rest_seconds": 45, "notes": "Light weight, full arc"},
                {"name": "Plank", "sets": 3, "reps": "60s", "weight": 0, "rest_seconds": 45, "notes": "Brace core hard"},
                {"name": "Hollow Body Hold", "sets": 3, "reps": "30s", "weight": 0, "rest_seconds": 45, "notes": "Lower back pressed to floor"},
                {"name": "Dead Bug", "sets": 3, "reps": "10 each", "weight": 0, "rest_seconds": 30, "notes": "Opposite arm/leg"},
            ]},
        ]
    },
    "endurance": {
        "name": "Endurance & Stamina Plan",
        "days_per_week": 5,
        "duration_weeks": 8,
        "days": [
            {"day_name": "Monday", "focus": "Steady State Cardio", "exercises": [
                {"name": "Jog / Run", "sets": 1, "reps": "30 min", "weight": 0, "rest_seconds": 0, "notes": "Zone 2 — conversational pace"},
                {"name": "Walking Lunges", "sets": 3, "reps": "20m", "weight": 0, "rest_seconds": 45, "notes": "Maintain upright posture"},
            ]},
            {"day_name": "Tuesday", "focus": "Circuit Training", "exercises": [
                {"name": "Jump Rope", "sets": 5, "reps": "60s", "weight": 0, "rest_seconds": 30, "notes": "Minimal ground contact"},
                {"name": "Box Step-ups", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Drive through heel"},
                {"name": "Push-ups", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 30, "notes": "Don't rush"},
                {"name": "Squat Jumps", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 30, "notes": "Explode upward"},
            ]},
            {"day_name": "Thursday", "focus": "Intervals", "exercises": [
                {"name": "Sprint Intervals", "sets": 8, "reps": "30s on / 30s off", "weight": 0, "rest_seconds": 30, "notes": "Max effort on sprints"},
                {"name": "Burpees", "sets": 3, "reps": "10", "weight": 0, "rest_seconds": 60, "notes": "Full extension"},
                {"name": "High Knees", "sets": 3, "reps": "45s", "weight": 0, "rest_seconds": 30, "notes": "Arms drive pace"},
            ]},
            {"day_name": "Friday", "focus": "Long Slow Distance", "exercises": [
                {"name": "Easy Run / Walk", "sets": 1, "reps": "45 min", "weight": 0, "rest_seconds": 0, "notes": "Comfortable pace, build base"},
            ]},
            {"day_name": "Sunday", "focus": "Active Recovery", "exercises": [
                {"name": "Yoga / Stretching", "sets": 1, "reps": "20 min", "weight": 0, "rest_seconds": 0, "notes": "Focus on hips, hamstrings, calves"},
            ]},
        ]
    },
    "maintain": {
        "name": "Balanced Maintenance Plan",
        "days_per_week": 3,
        "duration_weeks": 8,
        "days": [
            {"day_name": "Monday", "focus": "Full Body Strength", "exercises": [
                {"name": "Squats", "sets": 3, "reps": "12", "weight": 20, "rest_seconds": 60, "notes": "Maintain form"},
                {"name": "Push-ups", "sets": 3, "reps": "12", "weight": 0, "rest_seconds": 60, "notes": "Controlled movement"},
                {"name": "Plank", "sets": 3, "reps": "45s", "weight": 0, "rest_seconds": 45, "notes": "Breathe normally"},
                {"name": "Lunges", "sets": 2, "reps": "10 each", "weight": 0, "rest_seconds": 60, "notes": "Keep torso upright"},
            ]},
            {"day_name": "Wednesday", "focus": "Cardio & Core", "exercises": [
                {"name": "Jog", "sets": 1, "reps": "20 min", "weight": 0, "rest_seconds": 0, "notes": "Comfortable pace"},
                {"name": "Russian Twists", "sets": 3, "reps": "20", "weight": 0, "rest_seconds": 30, "notes": "Slow and controlled"},
                {"name": "Bicycle Crunches", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 30, "notes": "Touch elbow to knee"},
            ]},
            {"day_name": "Friday", "focus": "Flexibility & Strength", "exercises": [
                {"name": "Bodyweight Squats", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 45, "notes": "Slow descent"},
                {"name": "Glute Bridges", "sets": 3, "reps": "15", "weight": 0, "rest_seconds": 45, "notes": "Squeeze glutes"},
                {"name": "Cat-Cow Stretch", "sets": 2, "reps": "10", "weight": 0, "rest_seconds": 0, "notes": "Breathe into each position"},
                {"name": "Child's Pose", "sets": 2, "reps": "30s", "weight": 0, "rest_seconds": 0, "notes": "Relax completely"},
            ]},
        ]
    }
}

# ── Built-in fitness knowledge base for chat ──────────────────────────────────
FITNESS_KB = [
    # Workout advice
    (r"progressive overload", "**Progressive overload** is the gradual increase of stress placed on the body during training. Increase weight by 2.5–5% once you can complete all reps with good form. You can also progress by adding reps, sets, reducing rest time, or increasing range of motion."),
    (r"how (many|much).*(sets?|reps?)", "A solid general guideline:\n- **Strength (1–5 reps):** 3–5 sets, heavy weight, 3–5 min rest\n- **Hypertrophy (6–12 reps):** 3–4 sets, moderate weight, 60–90s rest\n- **Endurance (15+ reps):** 2–3 sets, lighter weight, 30–60s rest\n\nFor beginners, 3 sets of 8–12 reps per exercise works well for everything."),
    (r"(protein|macros|nutrition).*(muscle|gain|build)", "For muscle building aim for **1.6–2.2g of protein per kg of bodyweight** daily. Split your calories roughly:\n- Protein: 30%\n- Carbs: 40%\n- Fat: 30%\n\nEat a protein-rich meal within 2 hours post-workout (e.g. chicken + rice, eggs, Greek yogurt)."),
    (r"lose.*(fat|weight)|fat loss|calorie deficit", "Fat loss fundamentals:\n1. **Calorie deficit of 300–500 kcal/day** — enough to lose 0.5–1kg/week without muscle loss\n2. Keep protein high (1.8–2.2g/kg) to preserve muscle\n3. Prioritize strength training + cardio\n4. Sleep 7–9 hours — poor sleep increases hunger hormones\n5. Don't cut below 1200 kcal (women) or 1500 kcal (men)"),
    (r"(warm.?up|warmup|before workout)", "A good warm-up (5–10 min):\n1. **Light cardio** — 3 min jog, jumping jacks, or bike\n2. **Dynamic stretches** — leg swings, arm circles, hip rotations\n3. **Activation sets** — 1–2 light sets of your first exercise (50% weight)\n\nThis reduces injury risk and improves performance by 10–15%."),
    (r"(rest|recover|rest day|sleep)", "Recovery is where growth happens:\n- **48–72 hours** rest between training the same muscle group\n- **7–9 hours** of sleep per night is non-negotiable for gains\n- Active recovery (walking, yoga, swimming) on rest days beats complete rest\n- Signs of overtraining: persistent fatigue, declining performance, poor sleep"),
    (r"(squat|deadlift|bench).*(form|technique|how to)", "Key form cues:\n**Squat:** Feet shoulder-width, toes slightly out, chest up, knees track over toes, sit back and down, full depth\n**Deadlift:** Hip hinge not squat, bar over mid-foot, neutral spine, drive hips forward to lock out\n**Bench Press:** Arch back slightly, feet flat, bar over lower chest, flare elbows 45°, full ROM"),
    (r"(beginner|start|new to|just start)", "Welcome! Start with **3 days/week full-body training** with rest days between. Focus on the basics:\n- Squat, Hinge (deadlift), Push (push-up/press), Pull (row/pull-up), Core\n- 3 sets × 10 reps each\n- Learn form before adding weight\n- Consistency beats intensity — just show up!"),
    (r"(creatine|supplement)", "**Creatine monohydrate** is the most evidence-backed supplement:\n- 3–5g daily (no loading needed)\n- Increases strength and muscle mass\n- Safe for long-term use\n\nOther helpful ones: protein powder (convenient, not magic), caffeine (performance boost), vitamin D, omega-3. Skip most others."),
    (r"(plank|core|abs)", "Core training tips:\n- **Plank:** Keep hips level, don't let lower back sag, breathe normally. Progress to 60s+ before adding variations\n- **Ab work 2–3x/week** is plenty — core is worked in squats, deadlifts, push-ups too\n- Best exercises: Plank, Dead Bug, Hollow Hold, Pallof Press, Ab Wheel\n- Visible abs come from **low body fat**, not just training them"),
    (r"(cardio|running|cycling)", "Cardio guidelines:\n- **Zone 2 (60–70% max HR):** Best for fat burning and aerobic base — you can hold a conversation\n- **HIIT:** Efficient for time, boosts metabolism 24–48h after\n- Aim for **150 min moderate** or **75 min vigorous** cardio per week (WHO guideline)\n- Combine both: 2–3 steady sessions + 1 HIIT per week"),
    (r"(meal prep|what to eat|diet|nutrition)", "Meal prep basics:\n1. **Batch cook** proteins: chicken breast, eggs, canned fish, legumes\n2. **Prep carbs**: rice, oats, sweet potatoes, quinoa\n3. **Stock veggies**: broccoli, spinach, peppers (high volume, low calories)\n4. Aim for **3–4 meals/day** with protein at every meal\n5. Healthy fats: avocado, nuts, olive oil"),
    (r"(motivation|stay motivated|discipline)", "Motivation fades — **discipline and habits** are what matter:\n1. Set specific, measurable goals (not 'get fit' but 'run 5km in 30 min by June')\n2. Track progress — seeing improvement is motivating\n3. Find a workout you enjoy — the best plan is one you'll stick to\n4. Workout at the same time each day to build habit\n5. Celebrate small wins 🏆"),
]

def _builtin_response(message: str) -> str:
    """Rule-based fitness response when OpenAI is not available."""
    msg = message.lower()
    for pattern, response in FITNESS_KB:
        if re.search(pattern, msg):
            return response
    # Generic helpful response
    topics = []
    if any(w in msg for w in ["workout", "exercise", "training", "gym"]):
        topics.append("workout programming")
    if any(w in msg for w in ["eat", "food", "diet", "calorie", "protein"]):
        topics.append("nutrition")
    if any(w in msg for w in ["lose", "weight", "fat"]):
        topics.append("fat loss")
    if any(w in msg for w in ["muscle", "gain", "bulk", "strong"]):
        topics.append("muscle building")

    if topics:
        return (f"Great question about {' and '.join(topics)}! Here's what I recommend:\n\n"
                f"For **{topics[0]}**, the key principles are consistency, progressive overload, "
                f"and adequate recovery. Start with the fundamentals — compound movements like squats, "
                f"deadlifts, push-ups, and rows cover 80% of what you need.\n\n"
                f"Track your workouts, aim for 7–9 hours of sleep, eat enough protein (1.6–2g/kg bodyweight), "
                f"and be patient — real results take 8–12 weeks to show.\n\n"
                f"💡 *Add your OpenAI API key to .env for personalized AI coaching!*")
    return ("I'm your FitPro AI Coach! I can help with:\n"
            "- 💪 **Workout programming** — sets, reps, exercises\n"
            "- 🥗 **Nutrition advice** — macros, meal timing, foods\n"
            "- 📈 **Progressive overload** — how to keep improving\n"
            "- 😴 **Recovery** — rest, sleep, deloading\n"
            "- 🏃 **Cardio** — running, HIIT, zone 2\n\n"
            "Ask me anything! For example: *'How do I build muscle?'* or *'What should I eat before training?'*\n\n"
            "💡 *Add your OpenAI API key to .env to unlock full GPT-4o AI coaching.*")


# ── Public API ─────────────────────────────────────────────────────────────────
async def generate_workout_plan(
    fitness_goal: str, equipment: list, experience_level: str,
    days_per_week: int, session_duration_minutes: int
) -> dict:
    if settings.OPENAI_API_KEY:
        prompt = f"""Create a detailed {days_per_week}-day/week workout plan:
- Goal: {fitness_goal}
- Experience: {experience_level}
- Equipment: {', '.join(equipment) or 'bodyweight only'}
- Session duration: {session_duration_minutes} minutes

Return ONLY valid JSON:
{{
  "name": "Plan Name",
  "days_per_week": {days_per_week},
  "duration_weeks": 8,
  "days": [
    {{
      "day_name": "Monday",
      "focus": "Chest & Triceps",
      "exercises": [
        {{"name": "Bench Press", "sets": 4, "reps": "8-10", "weight": 60, "rest_seconds": 90, "notes": "Focus on form"}}
      ]
    }}
  ]
}}"""
        client = _get_client()
        response = await client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7
        )
        return json.loads(response.choices[0].message.content)

    # Built-in plan — match by goal keyword
    goal_key = "maintain"
    for key in ["weight_loss", "muscle_gain", "endurance"]:
        if key.replace("_", " ") in fitness_goal.lower() or key.split("_")[0] in fitness_goal.lower():
            goal_key = key
            break
    if "los" in fitness_goal.lower() or "fat" in fitness_goal.lower() or "slim" in fitness_goal.lower():
        goal_key = "weight_loss"
    elif "muscle" in fitness_goal.lower() or "gain" in fitness_goal.lower() or "bulk" in fitness_goal.lower() or "strength" in fitness_goal.lower():
        goal_key = "muscle_gain"
    elif "endur" in fitness_goal.lower() or "cardio" in fitness_goal.lower() or "run" in fitness_goal.lower():
        goal_key = "endurance"

    plan = dict(BUILTIN_PLANS[goal_key])
    # Trim days to match requested days_per_week
    plan["days"] = plan["days"][:days_per_week]
    plan["days_per_week"] = days_per_week
    return plan


async def stream_chat(messages: list, new_message: str) -> AsyncGenerator[str, None]:
    if settings.OPENAI_API_KEY:
        client = _get_client()
        all_messages = [{"role": "system", "content": SYSTEM_PROMPT}] + messages + \
                       [{"role": "user", "content": new_message}]
        stream = await client.chat.completions.create(
            model="gpt-4o", messages=all_messages, stream=True, temperature=0.8, max_tokens=1000
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta
    else:
        # Built-in response, streamed word by word for realistic effect
        response = _builtin_response(new_message)
        words = response.split(" ")
        for i, word in enumerate(words):
            yield word + (" " if i < len(words) - 1 else "")
