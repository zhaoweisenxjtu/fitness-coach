#!/usr/bin/env python3
"""
健身教练习惯引擎 — Phase 3
功能：
  1. 习惯打卡系统（训练/饮食/体重/饮水/睡眠打卡 + 连续天数统计）
  2. 动作推荐引擎（基于目标肌群/设备/水平推荐 + 替代动作）
"""

import sqlite3
import datetime
import json
import sys
import os
import random

DB_USER = os.environ.get('FITNESS_DB', '/root/.openclaw/workspace/data/fitness_coach.db')
KNOWLEDGE_DB = os.environ.get('KNOWLEDGE_DB', '/root/.openclaw/workspace/knowledge/fitness/db/fitness.db')


def get_db():
    return sqlite3.connect(DB_USER)


def get_user(user_id=1):
    db = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    cols = [d[0] for d in cur.description]
    row = cur.fetchone()
    db.close()
    if not row:
        return None
    return dict(zip(cols, row))


# ============================================================
# 习惯打卡系统
# ============================================================

HABIT_TYPES = {
    'workout': '🏋️ 训练',
    'diet': '🍽️ 饮食记录',
    'weight': '⚖️ 称重',
    'water': '💧 饮水达标',
    'sleep': '😴 睡眠达标',
}


def checkin_habit(user_id=1, habit_type='workout', date=None):
    """打卡一个习惯"""
    if date is None:
        date = datetime.datetime.now().strftime('%Y-%m-%d')

    db = get_db()
    cur = db.cursor()

    # 确保 daily_summary 记录存在
    cur.execute("SELECT id FROM daily_summary WHERE user_id = ? AND date = ?", (user_id, date))
    row = cur.fetchone()
    if not row:
        cur.execute("INSERT INTO daily_summary (user_id, date) VALUES (?, ?)", (user_id, date))
        summary_id = cur.lastrowid
    else:
        summary_id = row[0]

    # 根据习惯类型更新对应字段
    updates = {
        'workout': "UPDATE daily_summary SET notes = COALESCE(notes || ' | ', '') || '🏋️训练' WHERE id = ?",
        'diet': "UPDATE daily_summary SET notes = COALESCE(notes || ' | ', '') || '🍽️饮食' WHERE id = ?",
        'weight': "UPDATE daily_summary SET notes = COALESCE(notes || ' | ', '') || '⚖️称重' WHERE id = ?",
        'water': "UPDATE daily_summary SET notes = COALESCE(notes || ' | ', '') || '💧饮水' WHERE id = ?",
        'sleep': "UPDATE daily_summary SET notes = COALESCE(notes || ' | ', '') || '😴睡眠' WHERE id = ?",
    }

    if habit_type in updates:
        cur.execute(updates[habit_type], (summary_id,))

    db.commit()
    db.close()
    return True


def get_habit_streak(user_id=1, habit_type='workout', days_back=30):
    """计算连续打卡天数"""
    db = get_db()
    cur = db.cursor()

    today = datetime.datetime.now().strftime('%Y-%m-%d')
    start = (datetime.datetime.now() - datetime.timedelta(days=days_back)).strftime('%Y-%m-%d')

    # 获取 daily_summary 记录
    cur.execute("""
        SELECT date, notes FROM daily_summary
        WHERE user_id = ? AND date >= ? AND date <= ?
        ORDER BY date DESC
    """, (user_id, start, today))
    rows = cur.fetchall()

    # 对于 workout 类型，也检查 workout_sessions
    workout_dates = set()
    if habit_type == 'workout':
        cur.execute("""
            SELECT DISTINCT date FROM workout_sessions
            WHERE user_id = ? AND date >= ? AND date <= ?
            ORDER BY date DESC
        """, (user_id, start, today))
        workout_dates = {r[0] for r in cur.fetchall()}

    db.close()

    # 解析打卡日期
    checkin_dates = set()
    for date_str, notes in rows:
        if notes:
            if habit_type == 'workout' and '🏋️' in notes:
                checkin_dates.add(date_str)
            elif habit_type == 'diet' and '🍽️' in notes:
                checkin_dates.add(date_str)
            elif habit_type == 'weight' and '⚖️' in notes:
                checkin_dates.add(date_str)
            elif habit_type == 'water' and '💧' in notes:
                checkin_dates.add(date_str)
            elif habit_type == 'sleep' and '😴' in notes:
                checkin_dates.add(date_str)

    # 合并训练打卡
    if habit_type == 'workout':
        checkin_dates.update(workout_dates)

    # 计算连续天数（从今天往前数）
    streak = 0
    check_date = datetime.datetime.now()
    for _ in range(days_back):
        ds = check_date.strftime('%Y-%m-%d')
        if ds in checkin_dates:
            streak += 1
            check_date -= datetime.timedelta(days=1)
        else:
            break

    # 本月打卡天数
    month_start = datetime.datetime.now().replace(day=1).strftime('%Y-%m-%d')
    month_days = sum(1 for d in checkin_dates if d >= month_start)

    return {
        "habit_type": habit_type,
        "habit_name": HABIT_TYPES.get(habit_type, habit_type),
        "current_streak": streak,
        "month_total": month_days,
        "total_days": len(checkin_dates),
    }


def get_all_streaks(user_id=1):
    """获取所有习惯的打卡状态"""
    results = {}
    for htype in HABIT_TYPES:
        results[htype] = get_habit_streak(user_id, htype)
    return results


def format_streaks(data):
    """格式化打卡报告"""
    lines = ["📊 习惯打卡状态", "──────────────────────────"]

    for htype, info in data.items():
        streak = info['current_streak']
        month = info['month_total']
        # 根据连续天数显示不同表情
        if streak >= 14:
            emoji = "🔥🔥🔥"
        elif streak >= 7:
            emoji = "🔥🔥"
        elif streak >= 3:
            emoji = "🔥"
        elif streak >= 1:
            emoji = "✅"
        else:
            emoji = "⬜"

        lines.append(f"  {info['habit_name']}: {emoji} 连续{streak}天 | 本月{month}天")

    lines.append("")
    lines.append("💡 保持连续打卡，习惯21天形成！")
    return "\n".join(lines)


# ============================================================
# 动作推荐引擎
# ============================================================

MUSCLE_GROUPS = {
    '胸': 'chest',
    'chest': 'chest',
    '背': 'lats',
    'back': 'lats',
    'lats': 'lats',
    '腿': 'quadriceps',
    'legs': 'quadriceps',
    'quadriceps': 'quadriceps',
    '肩': 'shoulders',
    'shoulders': 'shoulders',
    '二头': 'biceps',
    'biceps': 'biceps',
    '三头': 'triceps',
    'triceps': 'triceps',
    '腹': 'abdominals',
    'abs': 'abdominals',
    'core': 'abdominals',
    '臀': 'glutes',
    'glutes': 'glutes',
    '腘绳': 'hamstrings',
    'hamstrings': 'hamstrings',
    '小腿': 'calves',
    'calves': 'calves',
    '前臂': 'forearms',
    'forearms': 'forearms',
    '下背': 'lower back',
    'lower back': 'lower back',
    '中背': 'middle back',
    'middle back': 'middle back',
    '斜方': 'traps',
    'traps': 'traps',
}


def recommend_exercises(muscle, equipment=None, level='beginner', limit=5):
    """推荐指定肌群的动作（优先复合动作、有中文名的训练动作）"""
    muscle_en = MUSCLE_GROUPS.get(muscle.lower(), muscle.lower())

    db = sqlite3.connect(KNOWLEDGE_DB)
    cur = db.cursor()

    # 排除非训练动作（拉伸/SMR等）
    exclude_keywords = ['stretch', 'smr', 'release', 'massage', 'roll', 'mobilization', 'stretching']

    # 先找复合动作
    query = """
        SELECT name, name_cn, equipment, level, primary_muscles, secondary_muscles, instructions, mechanic
        FROM exercises
        WHERE primary_muscles LIKE ?
          AND mechanic = 'compound'
    """
    params = [f'%{muscle_en}%']

    for kw in exclude_keywords:
        query += f" AND LOWER(name) NOT LIKE '%{kw}%'"

    if equipment:
        query += " AND equipment = ?"
        params.append(equipment)

    if level == 'beginner':
        query += " AND level IN ('beginner', 'intermediate')"
    elif level == 'intermediate':
        query += " AND level IN ('beginner', 'intermediate', 'expert')"

    query += " ORDER BY CASE level WHEN 'beginner' THEN 0 WHEN 'intermediate' THEN 1 ELSE 2 END, name LIMIT ?"
    params.append(limit * 3)

    cur.execute(query, params)
    rows = cur.fetchall()

    # 如果复合动作不够，补充孤立动作
    if len(rows) < limit:
        query2 = """
            SELECT name, name_cn, equipment, level, primary_muscles, secondary_muscles, instructions, mechanic
            FROM exercises
            WHERE primary_muscles LIKE ?
        """
        params2 = [f'%{muscle_en}%']
        for kw in exclude_keywords:
            query2 += f" AND LOWER(name) NOT LIKE '%{kw}%'"
        if equipment:
            query2 += " AND equipment = ?"
            params2.append(equipment)
        if level == 'beginner':
            query2 += " AND level IN ('beginner', 'intermediate')"
        elif level == 'intermediate':
            query2 += " AND level IN ('beginner', 'intermediate', 'expert')"
        query2 += " ORDER BY CASE level WHEN 'beginner' THEN 0 WHEN 'intermediate' THEN 1 ELSE 2 END, name LIMIT ?"
        params2.append(limit * 3)
        cur.execute(query2, params2)
        rows = cur.fetchall()

    db.close()

    if not rows:
        return []

    random.shuffle(rows)
    results = []
    for r in rows[:limit]:
        instructions = json.loads(r[6]) if r[6] else []
        results.append({
            "name": r[0],
            "name_cn": r[1] or r[0],
            "equipment": r[2],
            "level": r[3],
            "primary_muscles": json.loads(r[4]) if r[4] else [],
            "secondary_muscles": json.loads(r[5]) if r[5] else [],
            "instructions": instructions,
            "mechanic": r[7],
        })

    return results


def find_alternatives(exercise_name, limit=3):
    """查找指定动作的替代动作（同肌群、不同器材）"""
    db = sqlite3.connect(KNOWLEDGE_DB)
    cur = db.cursor()

    # 先查目标动作
    cur.execute("""
        SELECT name, name_cn, equipment, primary_muscles, level
        FROM exercises
        WHERE name = ? OR name_cn = ?
        LIMIT 1
    """, (exercise_name, exercise_name))
    target = cur.fetchone()

    if not target:
        db.close()
        return []

    target_name, target_cn, target_equip, target_muscles_json, target_level = target
    target_muscles = json.loads(target_muscles_json) if target_muscles_json else []

    if not target_muscles:
        db.close()
        return []

    # 找同肌群、不同器材的动作
    primary = target_muscles[0]
    cur.execute("""
        SELECT name, name_cn, equipment, level
        FROM exercises
        WHERE primary_muscles LIKE ?
          AND name != ?
          AND (equipment != ? OR ? = 'body only')
        ORDER BY level, name
        LIMIT ?
    """, (f'%{primary}%', target_name, target_equip, target_equip, limit * 2))

    rows = cur.fetchall()
    db.close()

    # 随机选
    random.shuffle(rows)
    return [{"name": r[0], "name_cn": r[1] or r[0], "equipment": r[2], "level": r[3]} for r in rows[:limit]]


def format_recommendations(results, muscle_name):
    """格式化动作推荐"""
    if not results:
        return f"未找到 {muscle_name} 相关动作"

    lines = [f"🏋️ {muscle_name} 动作推荐", "──────────────────────────"]

    for r in results:
        equip = r['equipment'] if r['equipment'] != 'body only' else '自重'
        level_labels = {'beginner': '初级', 'intermediate': '中级', 'expert': '高级'}
        lvl = level_labels.get(r['level'], r['level'])
        lines.append(f"  {r['name_cn']} ({r['name']})")
        lines.append(f"    器材: {equip} | 难度: {lvl}")

    return "\n".join(lines)


def format_alternatives(results, exercise_name):
    """格式化替代动作"""
    if not results:
        return f"未找到 {exercise_name} 的替代动作"

    lines = [f"🔄 {exercise_name} 替代动作", "──────────────────────────"]

    for r in results:
        equip = r['equipment'] if r['equipment'] != 'body only' else '自重'
        lines.append(f"  {r['name_cn']} ({r['name']}) — {equip}")

    return "\n".join(lines)


# ============================================================
# 每日总结（整合打卡 + 推荐）
# ============================================================

def daily_summary(user_id=1):
    """生成每日总结"""
    user = get_user(user_id)
    if not user:
        return {"error": "用户未注册"}

    today = datetime.datetime.now().strftime('%Y-%m-%d')

    db = get_db()
    cur = db.cursor()

    # 今日训练
    cur.execute("""
        SELECT focus, duration_minutes, total_volume
        FROM workout_sessions
        WHERE user_id = ? AND date = ?
        ORDER BY start_time
    """, (user_id, today))
    today_workouts = cur.fetchall()

    # 今日饮食
    cur.execute("""
        SELECT COUNT(*), COALESCE(SUM(estimated_calories), 0), COALESCE(SUM(protein), 0)
        FROM meal_records
        WHERE user_id = ? AND date = ?
    """, (user_id, today))
    meal_count, total_cal, total_protein = cur.fetchone()

    # 今日体重
    cur.execute("""
        SELECT weight FROM body_metrics
        WHERE user_id = ? AND recorded_at LIKE ?
        ORDER BY recorded_at DESC LIMIT 1
    """, (user_id, f"{today}%"))
    weight_row = cur.fetchone()

    db.close()

    # 打卡状态
    streaks = get_all_streaks(user_id)

    lines = [
        "📋 每日总结",
        "──────────────────────────",
        f"📅 {today}",
        "",
    ]

    # 训练
    if today_workouts:
        lines.append("🏋️ 今日训练:")
        for w in today_workouts:
            vol = f" | 训练量 {w[2]:.0f}kg" if w[2] else ""
            dur = f"{w[1]}min" if w[1] else "-"
            lines.append(f"  {w[0] or '未标注'} | {dur}{vol}")
    else:
        lines.append("🏋️ 今日训练: 未记录")

    # 饮食
    if meal_count > 0:
        lines.append(f"🍽️ 今日饮食: {meal_count}餐 | {total_cal:.0f}kcal | 蛋白质{total_protein:.0f}g")
    else:
        lines.append("🍽️ 今日饮食: 未记录")

    # 体重
    if weight_row:
        lines.append(f"⚖️ 今日体重: {weight_row[0]}kg")

    lines.append("")
    lines.append("📊 打卡状态:")
    for htype, info in streaks.items():
        s = info['current_streak']
        emoji = "🔥" if s >= 3 else "✅" if s >= 1 else "⬜"
        lines.append(f"  {info['habit_name']}: {emoji} {s}天")

    return "\n".join(lines)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'

    if cmd == 'checkin':
        habit = sys.argv[2] if len(sys.argv) > 2 else 'workout'
        checkin_habit(habit_type=habit)
        print(f"✅ {HABIT_TYPES.get(habit, habit)} 打卡成功！")
        print()
        streaks = get_all_streaks()
        print(format_streaks(streaks))

    elif cmd == 'streaks':
        streaks = get_all_streaks()
        print(format_streaks(streaks))

    elif cmd == 'recommend':
        muscle = sys.argv[2] if len(sys.argv) > 2 else '胸'
        equip = sys.argv[3] if len(sys.argv) > 3 else None
        level = sys.argv[4] if len(sys.argv) > 4 else 'beginner'
        results = recommend_exercises(muscle, equip, level)
        print(format_recommendations(results, muscle))

    elif cmd == 'alternative':
        ex = sys.argv[2] if len(sys.argv) > 2 else 'Pullups'
        results = find_alternatives(ex)
        print(format_alternatives(results, ex))

    elif cmd == 'daily':
        print(daily_summary())

    elif cmd == 'help':
        print("用法: python3 habit_engine.py <command> [args]")
        print("  checkin [habit]     - 打卡（workout/diet/weight/water/sleep）")
        print("  streaks             - 查看所有打卡状态")
        print("  recommend <肌群> [器材] [水平] - 动作推荐")
        print("  alternative <动作名> - 查找替代动作")
        print("  daily               - 每日总结")
    else:
        print("未知命令。可用: checkin, streaks, recommend, alternative, daily, help")
