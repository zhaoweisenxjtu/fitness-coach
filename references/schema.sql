-- 健身教练用户数据表 schema
-- 运行时创建，位于 data/fitness_coach.db

-- ============================================================
-- 1. 用户信息
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    gender TEXT CHECK(gender IN ('male','female','other')),
    birth_date TEXT,
    height REAL,              -- cm
    weight REAL,              -- kg
    body_fat REAL,            -- 体脂率 %
    activity_level TEXT CHECK(activity_level IN ('sedentary','light','moderate','active','very_active')),
    goal TEXT CHECK(goal IN ('fat_loss','muscle_gain','maintenance','recomposition')),
    tdee REAL,                -- 计算得出的每日总消耗
    target_calories REAL,     -- 目标摄入
    target_protein REAL,      -- 目标蛋白质(g)
    target_fat REAL,          -- 目标脂肪(g)
    target_carbs REAL,        -- 目标碳水(g)
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now', '+8 hours')),
    updated_at TEXT DEFAULT (datetime('now', '+8 hours'))
);

-- ============================================================
-- 2. 身体指标历史
-- ============================================================
CREATE TABLE IF NOT EXISTS body_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    weight REAL,
    body_fat REAL,
    waist_circumference REAL,
    hip_circumference REAL,
    chest_circumference REAL,
    arm_circumference REAL,
    thigh_circumference REAL,
    notes TEXT,
    recorded_at TEXT DEFAULT (datetime('now', '+8 hours'))
);

CREATE INDEX IF NOT EXISTS idx_body_metrics_user ON body_metrics(user_id);
CREATE INDEX IF NOT EXISTS idx_body_metrics_date ON body_metrics(recorded_at);

-- ============================================================
-- 3. 训练会话
-- ============================================================
CREATE TABLE IF NOT EXISTS workout_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    date TEXT NOT NULL,
    start_time TEXT,
    end_time TEXT,
    duration_minutes INTEGER,
    focus TEXT,               -- 训练重点（胸/背/腿/全身等）
    rpe_overall REAL,         -- 整体训练感受 1-10
    total_volume REAL,        -- 总训练量（自动计算）
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now', '+8 hours'))
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON workout_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_date ON workout_sessions(date);

-- ============================================================
-- 4. 训练组记录
-- ============================================================
CREATE TABLE IF NOT EXISTS workout_sets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER REFERENCES workout_sessions(id),
    exercise_name TEXT NOT NULL,
    exercise_name_cn TEXT,
    set_number INTEGER,
    reps INTEGER,
    weight REAL,              -- kg
    rpe REAL,                 -- 该组RPE 1-10
    is_warmup INTEGER DEFAULT 0,
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_sets_session ON workout_sets(session_id);
CREATE INDEX IF NOT EXISTS idx_sets_exercise ON workout_sets(exercise_name);

-- ============================================================
-- 5. 饮食记录
-- ============================================================
CREATE TABLE IF NOT EXISTS meal_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    meal_type TEXT CHECK(meal_type IN ('breakfast','lunch','dinner','snack','other')),
    date TEXT NOT NULL,
    time TEXT,
    food_name TEXT,           -- 食物名称（英文）
    food_name_cn TEXT,        -- 食物名称（中文）
    portion REAL,             -- 份量(g)
    estimated_calories REAL,
    protein REAL,
    fat REAL,
    carbohydrate REAL,
    fiber REAL,
    image_path TEXT,          -- 照片路径（如有）
    source TEXT CHECK(source IN ('manual','photo_ai','text_parse')),
    confidence REAL,          -- 识别置信度（photo_ai时）
    created_at TEXT DEFAULT (datetime('now', '+8 hours'))
);

CREATE INDEX IF NOT EXISTS idx_meals_user ON meal_records(user_id);
CREATE INDEX IF NOT EXISTS idx_meals_date ON meal_records(date);

-- ============================================================
-- 6. 每日汇总
-- ============================================================
CREATE TABLE IF NOT EXISTS daily_summary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    date TEXT NOT NULL UNIQUE,
    total_calories REAL,
    total_protein REAL,
    total_fat REAL,
    total_carbs REAL,
    total_fiber REAL,
    tdee_target REAL,
    target_calories REAL,
    calorie_balance REAL,     -- 摄入 - 目标
    workout_volume REAL,      -- 当日训练总量
    steps INTEGER,
    water_ml REAL,
    sleep_hours REAL,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now', '+8 hours'))
);

CREATE INDEX IF NOT EXISTS idx_summary_user ON daily_summary(user_id);
CREATE INDEX IF NOT EXISTS idx_summary_date ON daily_summary(date);

-- ============================================================
-- 7. 训练计划
-- ============================================================
CREATE TABLE IF NOT EXISTS workout_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id),
    name TEXT NOT NULL,
    goal TEXT,
    level TEXT DEFAULT 'beginner',
    weekly_frequency INTEGER,
    duration_minutes INTEGER,
    start_date TEXT,
    end_date TEXT,
    is_active INTEGER DEFAULT 1,
    notes TEXT,
    created_at TEXT DEFAULT (datetime('now', '+8 hours'))
);

-- ============================================================
-- 8. 计划日安排
-- ============================================================
CREATE TABLE IF NOT EXISTS plan_days (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER REFERENCES workout_plans(id),
    day_of_week INTEGER CHECK(day_of_week BETWEEN 1 AND 7),
    focus TEXT,
    exercises TEXT,           -- JSON: [{name, sets, reps, weight, rest, notes}]
    notes TEXT
);

-- ============================================================
-- 验证
-- ============================================================
SELECT 'users' AS tbl, COUNT(*) AS cnt FROM users
UNION ALL SELECT 'body_metrics', COUNT(*) FROM body_metrics
UNION ALL SELECT 'workout_sessions', COUNT(*) FROM workout_sessions
UNION ALL SELECT 'workout_sets', COUNT(*) FROM workout_sets
UNION ALL SELECT 'meal_records', COUNT(*) FROM meal_records
UNION ALL SELECT 'daily_summary', COUNT(*) FROM daily_summary
UNION ALL SELECT 'workout_plans', COUNT(*) FROM workout_plans
UNION ALL SELECT 'plan_days', COUNT(*) FROM plan_days;
