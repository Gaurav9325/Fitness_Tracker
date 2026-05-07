"""seed exercises and badges"""
from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None
branch_labels = None
depends_on = None

EXERCISES = [
    # chest
    ("Bench Press", "chest", "barbell", "intermediate", "Lie flat, lower bar to chest, press up explosively"),
    ("Incline Bench Press", "chest", "barbell", "intermediate", "45° incline, lower to upper chest"),
    ("Dumbbell Flyes", "chest", "dumbbells", "beginner", "Wide arc motion, squeeze at top"),
    ("Push-Up", "chest", "bodyweight", "beginner", "Straight body, lower to floor, press up"),
    ("Cable Crossover", "chest", "cable", "intermediate", "Cross arms in front, squeeze chest"),
    ("Dips", "chest", "bodyweight", "intermediate", "Lower until shoulders below elbows"),
    ("Decline Bench Press", "chest", "barbell", "intermediate", "Decline angle, lower to lower chest"),
    ("Chest Press Machine", "chest", "machine", "beginner", "Controlled press, full ROM"),
    # back
    ("Pull-Up", "back", "bodyweight", "intermediate", "Dead hang, pull chin over bar"),
    ("Barbell Row", "back", "barbell", "intermediate", "Hinge at hip, row to lower chest"),
    ("Seated Cable Row", "back", "cable", "beginner", "Pull to navel, retract scapulae"),
    ("Lat Pulldown", "back", "cable", "beginner", "Pull bar to upper chest"),
    ("Deadlift", "back", "barbell", "advanced", "Neutral spine, drive through heels"),
    ("Single Arm DB Row", "back", "dumbbells", "beginner", "Support on bench, row to hip"),
    ("Face Pull", "back", "cable", "beginner", "Pull to forehead, external rotation"),
    ("Hyperextension", "back", "bodyweight", "beginner", "Neutral spine, squeeze glutes at top"),
    # legs
    ("Squat", "legs", "barbell", "intermediate", "Depth below parallel, knees out"),
    ("Romanian Deadlift", "legs", "barbell", "intermediate", "Hip hinge, feel hamstring stretch"),
    ("Leg Press", "legs", "machine", "beginner", "Full ROM, don't lock knees"),
    ("Leg Curl", "legs", "machine", "beginner", "Controlled curl, pause at top"),
    ("Leg Extension", "legs", "machine", "beginner", "Full extension, controlled return"),
    ("Walking Lunge", "legs", "dumbbells", "beginner", "Long stride, back knee near floor"),
    ("Bulgarian Split Squat", "legs", "dumbbells", "intermediate", "Rear foot elevated, full depth"),
    ("Calf Raise", "legs", "machine", "beginner", "Full ROM, pause at top"),
    ("Hip Thrust", "legs", "barbell", "intermediate", "Drive hips up, squeeze glutes"),
    ("Box Jump", "legs", "bodyweight", "intermediate", "Explosive jump, land softly"),
    # shoulders
    ("Overhead Press", "shoulders", "barbell", "intermediate", "Press overhead, slight forward lean"),
    ("Lateral Raise", "shoulders", "dumbbells", "beginner", "Raise to shoulder height"),
    ("Front Raise", "shoulders", "dumbbells", "beginner", "Raise to eye level"),
    ("Rear Delt Fly", "shoulders", "dumbbells", "beginner", "Hinge forward, raise arms"),
    ("Arnold Press", "shoulders", "dumbbells", "intermediate", "Rotate palms during press"),
    ("Upright Row", "shoulders", "barbell", "intermediate", "Pull to chin, elbows high"),
    ("Machine Shoulder Press", "shoulders", "machine", "beginner", "Controlled press, full ROM"),
    # arms
    ("Barbell Curl", "arms", "barbell", "beginner", "Strict form, no swing"),
    ("Hammer Curl", "arms", "dumbbells", "beginner", "Neutral grip, slow eccentric"),
    ("Tricep Pushdown", "arms", "cable", "beginner", "Lock elbows, extend fully"),
    ("Skull Crusher", "arms", "barbell", "intermediate", "Lower to forehead, extend"),
    ("Preacher Curl", "arms", "barbell", "beginner", "Full stretch at bottom"),
    ("Overhead Tricep Extension", "arms", "dumbbells", "beginner", "Lower behind head, extend"),
    ("Cable Curl", "arms", "cable", "beginner", "Constant tension throughout"),
    ("Dip (tricep focus)", "arms", "bodyweight", "intermediate", "Narrow grip, lean forward slightly"),
    # core
    ("Plank", "core", "bodyweight", "beginner", "Straight line from head to toe"),
    ("Crunches", "core", "bodyweight", "beginner", "Don't pull neck, exhale up"),
    ("Leg Raise", "core", "bodyweight", "intermediate", "Lower slowly, no swing"),
    ("Russian Twist", "core", "bodyweight", "beginner", "Rotate fully, engage obliques"),
    ("Ab Rollout", "core", "bodyweight", "advanced", "Extend fully, pull back with abs"),
    ("Cable Crunch", "core", "cable", "intermediate", "Round spine, pull elbows to knees"),
    ("Mountain Climber", "core", "bodyweight", "beginner", "Alternate knees to chest quickly"),
    ("Dead Bug", "core", "bodyweight", "beginner", "Extend opposite limbs, lower back flat"),
    # cardio
    ("Running", "cardio", "bodyweight", "beginner", "Maintain aerobic pace"),
    ("Cycling", "cardio", "machine", "beginner", "Consistent RPM, steady effort"),
    ("Rowing Machine", "cardio", "machine", "beginner", "Drive with legs first"),
    ("Jump Rope", "cardio", "bodyweight", "beginner", "Wrist rotation, stay on balls of feet"),
    ("Burpee", "cardio", "bodyweight", "intermediate", "Full push-up + jump"),
    ("Stair Climber", "cardio", "machine", "beginner", "Steady pace, upright posture"),
    ("Battle Ropes", "cardio", "other", "intermediate", "Alternating or simultaneous waves"),
    ("Swimming", "cardio", "other", "beginner", "Efficient stroke, breathe every 3"),
]

BADGES = [
    ("First Step", "Complete your first workout", "🏋️", "first_workout", 1),
    ("Week Warrior", "Complete 7 workouts", "⚔️", "workout_count", 7),
    ("Monthly Grind", "Complete 30 workouts", "💪", "workout_count", 30),
    ("Century Club", "Complete 100 workouts", "🏆", "workout_count", 100),
    ("Streak Starter", "Maintain a 7-day streak", "🔥", "streak", 7),
    ("Streak Master", "Maintain a 30-day streak", "💎", "streak", 30),
    ("Nutrition Pro", "Log meals for 7 days", "🥗", "nutrition_days", 7),
    ("Hydration Hero", "Hit water goal 7 days", "💧", "water_days", 7),
    ("Progress Tracker", "Log body measurements 4x", "📊", "progress_count", 4),
    ("Photo Journey", "Upload 10 progress photos", "📸", "photo_count", 10),
    ("Community Star", "Get 50 likes on posts", "❤️", "likes_received", 50),
    ("Helper", "Leave 20 comments", "💬", "comments_count", 20),
    ("Challenge Accepted", "Join your first challenge", "🎯", "challenges_joined", 1),
    ("Challenge Champion", "Win a weekly challenge", "👑", "challenges_won", 1),
    ("Iron Will", "Work out 5 days in a row", "⚡", "streak", 5),
    ("Volume King", "Lift 10,000 kg total", "🦁", "total_volume", 10000),
    ("Early Bird", "Log a workout before 7am", "🌅", "early_workout", 1),
    ("Night Owl", "Log a workout after 10pm", "🌙", "late_workout", 1),
    ("Consistent", "Work out every week for a month", "📅", "consistent_weeks", 4),
    ("Personal Best", "Break a personal record", "🎖️", "pr_count", 1),
]


def upgrade():
    exercises_table = sa.table("exercises",
                               sa.column("name", sa.String),
                               sa.column("muscle_group", sa.String),
                               sa.column("equipment", sa.String),
                               sa.column("difficulty", sa.String),
                               sa.column("instructions", sa.Text))
    op.bulk_insert(exercises_table, [
        {"name": e[0], "muscle_group": e[1], "equipment": e[2], "difficulty": e[3], "instructions": e[4]}
        for e in EXERCISES
    ])

    badges_table = sa.table("badges",
                            sa.column("name", sa.String),
                            sa.column("description", sa.String),
                            sa.column("icon", sa.String),
                            sa.column("trigger_type", sa.String),
                            sa.column("trigger_value", sa.Float))
    op.bulk_insert(badges_table, [
        {"name": b[0], "description": b[1], "icon": b[2], "trigger_type": b[3], "trigger_value": b[4]}
        for b in BADGES
    ])


def downgrade():
    op.execute("DELETE FROM exercises")
    op.execute("DELETE FROM badges")
