-- 健身教练常用查询模板

-- ============================================================
-- 1. 用户信息查询
-- ============================================================

-- 获取用户完整信息
SELECT * FROM users WHERE id = ? AND is_active = 1;

-- 更新用户体重和TDEE
UPDATE users SET weight = ?, tdee = ?, target_calories = ?,
    target_protein = ?, target_fat = ?, target_carbs = ?,
    updated_at = datetime('now', '+8 hours')
WHERE id = ?;

-- ============================================================
-- 2. 身体指标
-- ============================================================

-- 最近7天体重趋势
SELECT recorded_at, weight, body_fat
FROM body_metrics
WHERE user_id = ? AND recorded_at >= date('now', '-7 days', '+8 hours')
ORDER BY recorded_at;

-- 体重变化（首尾对比）
SELECT
    (SELECT weight FROM body_metrics WHERE user_id = ? ORDER BY recorded_at LIMIT 1) as first_weight,
    (SELECT weight FROM body_metrics WHERE user_id = ? ORDER BY recorded_at DESC LIMIT 1) as last_weight;

-- ============================================================
-- 3. 训练记录
-- ============================================================

-- 最近训练会话
SELECT id, date, focus, duration_minutes, total_volume, rpe_overall
FROM workout_sessions
WHERE user_id = ?
ORDER BY date DESC
LIMIT 10;

-- 某次训练的详细组记录
SELECT ws.exercise_name, ws.set_number, ws.reps, ws.weight, ws.rpe
FROM workout_sets ws
JOIN workout_sessions sess ON ws.session_id = sess.id
WHERE sess.id = ?
ORDER BY ws.exercise_name, ws.set_number;

-- 某动作的历史表现（渐进超负荷分析）
SELECT sess.date, ws.set_number, ws.reps, ws.weight, ws.rpe
FROM workout_sets ws
JOIN workout_sessions sess ON ws.session_id = sess.id
WHERE sess.user_id = ? AND ws.exercise_name = ?
ORDER BY sess.date DESC, ws.set_number
LIMIT 20;

-- 每周训练量趋势
SELECT strftime('%Y-%W', date) as week, SUM(total_volume) as weekly_volume
FROM workout_sessions
WHERE user_id = ? AND date >= date('now', '-8 weeks')
GROUP BY week
ORDER BY week;

-- ============================================================
-- 4. 饮食记录
-- ============================================================

-- 今日饮食记录
SELECT meal_type, time, food_name_cn, portion, estimated_calories, protein, fat, carbohydrate
FROM meal_records
WHERE user_id = ? AND date = date('now', '+8 hours')
ORDER BY time;

-- 今日营养汇总
SELECT
    SUM(estimated_calories) as total_cal,
    SUM(protein) as total_protein,
    SUM(fat) as total_fat,
    SUM(carbohydrate) as total_carbs,
    SUM(fiber) as total_fiber
FROM meal_records
WHERE user_id = ? AND date = date('now', '+8 hours');

-- 最近7天热量趋势
SELECT date, SUM(estimated_calories) as daily_cal
FROM meal_records
WHERE user_id = ? AND date >= date('now', '-7 days', '+8 hours')
GROUP BY date
ORDER BY date;

-- ============================================================
-- 5. 每日汇总
-- ============================================================

-- 获取或创建今日汇总
INSERT OR IGNORE INTO daily_summary (user_id, date, tdee_target, target_calories)
VALUES (?, date('now', '+8 hours'), ?, ?);

-- 更新今日汇总（从meal_records和workout_sessions聚合）
UPDATE daily_summary
SET
    total_calories = (SELECT COALESCE(SUM(estimated_calories), 0) FROM meal_records WHERE user_id = ? AND date = date('now', '+8 hours')),
    total_protein = (SELECT COALESCE(SUM(protein), 0) FROM meal_records WHERE user_id = ? AND date = date('now', '+8 hours')),
    total_fat = (SELECT COALESCE(SUM(fat), 0) FROM meal_records WHERE user_id = ? AND date = date('now', '+8 hours')),
    total_carbs = (SELECT COALESCE(SUM(carbohydrate), 0) FROM meal_records WHERE user_id = ? AND date = date('now', '+8 hours')),
    total_fiber = (SELECT COALESCE(SUM(fiber), 0) FROM meal_records WHERE user_id = ? AND date = date('now', '+8 hours')),
    workout_volume = (SELECT COALESCE(SUM(total_volume), 0) FROM workout_sessions WHERE user_id = ? AND date = date('now', '+8 hours')),
    calorie_balance = (SELECT COALESCE(SUM(estimated_calories), 0) FROM meal_records WHERE user_id = ? AND date = date('now', '+8 hours')) - target_calories
WHERE user_id = ? AND date = date('now', '+8 hours');

-- 最近7天每日汇总
SELECT date, total_calories, target_calories, calorie_balance, workout_volume
FROM daily_summary
WHERE user_id = ? AND date >= date('now', '-7 days', '+8 hours')
ORDER BY date;

-- ============================================================
-- 6. 知识库查询
-- ============================================================

-- 按肌群查动作
SELECT name, equipment, level, mechanic
FROM exercises
WHERE primary_muscles LIKE '%' || ? || '%'
ORDER BY level;

-- 按器材查动作
SELECT name, primary_muscles, level
FROM exercises
WHERE equipment = ?
ORDER BY level;

-- 按热量范围查食物
SELECT name_cn, energy, protein, carbohydrate, fat
FROM foods
WHERE energy BETWEEN ? AND ?
ORDER BY energy;

-- 查训练指南
SELECT goal, variable, value, source
FROM training_guidelines
WHERE goal = ?
ORDER BY variable;

-- 查训练模板
SELECT name, goal, level, frequency, duration_minutes, description
FROM workout_templates
WHERE goal = ? AND level = ?
LIMIT 5;
