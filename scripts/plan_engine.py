#!/usr/bin/env python3
"""
健身教练计划引擎 — Phase 2
功能：
  1. 训练计划自动生成（基于ACSM 2026指南）
  2. 周训练报告
"""

import sqlite3
import datetime
import json
import sys
import os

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
# 训练计划生成
# ============================================================

# 动作库（按肌群分类，从知识库查询）
def get_exercises_by_muscle(muscle, limit=8):
    """从知识库获取指定肌群的动作"""
    db = sqlite3.connect(KNOWLEDGE_DB)
    cur = db.cursor()
    cur.execute("""
        SELECT name, name_cn, equipment, level
        FROM exercises
        WHERE primary_muscles LIKE ?
        ORDER BY level, name
        LIMIT ?
    """, (f'%{muscle}%', limit))
    rows = cur.fetchall()
    db.close()
    return [{"name": r[0], "name_cn": r[1] or r[0], "equipment": r[2], "level": r[3]} for r in rows]


# 训练模板（按目标/频率/水平）
TEMPLATES = {
    'fat_loss': {
        'beginner': {
            3: [
                {"focus": "全身", "exercises": [
                    {"name": "Goblet Squat", "name_cn": "高脚杯深蹲", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Dumbbell Bench Press", "name_cn": "哑铃卧推", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Seated Cable Row", "name_cn": "坐姿划船", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Dumbbell Shoulder Press", "name_cn": "哑铃推举", "sets": 2, "reps": "10-12", "rest": 60},
                    {"name": "Plank", "name_cn": "平板支撑", "sets": 3, "reps": "30s", "rest": 45},
                ]},
                {"focus": "全身", "exercises": [
                    {"name": "Romanian Deadlift", "name_cn": "罗马尼亚硬拉", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Dumbbell Row", "name_cn": "哑铃划船", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Push-ups", "name_cn": "俯卧撑", "sets": 3, "reps": "8-12", "rest": 60},
                    {"name": "Lunges", "name_cn": "箭步蹲", "sets": 2, "reps": "10-12", "rest": 60},
                    {"name": "Dead Bug", "name_cn": "死虫式", "sets": 2, "reps": "8-10", "rest": 45},
                ]},
                {"focus": "全身", "exercises": [
                    {"name": "Leg Press", "name_cn": "腿举", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Lat Pulldown", "name_cn": "高位下拉", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Dumbbell Lateral Raise", "name_cn": "哑铃侧平举", "sets": 2, "reps": "12-15", "rest": 45},
                    {"name": "Cable Bicep Curl", "name_cn": "绳索二头弯举", "sets": 2, "reps": "12-15", "rest": 45},
                    {"name": "Cable Tricep Pushdown", "name_cn": "绳索三头下压", "sets": 2, "reps": "12-15", "rest": 45},
                ]},
            ],
            4: [
                {"focus": "下肢", "exercises": [
                    {"name": "Barbell Squat", "name_cn": "杠铃深蹲", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Romanian Deadlift", "name_cn": "罗马尼亚硬拉", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Leg Press", "name_cn": "腿举", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Walking Lunges", "name_cn": "行走箭步蹲", "sets": 2, "reps": "10-12", "rest": 60},
                    {"name": "Calf Raises", "name_cn": "提踵", "sets": 3, "reps": "15-20", "rest": 45},
                ]},
                {"focus": "上肢推", "exercises": [
                    {"name": "Barbell Bench Press", "name_cn": "杠铃卧推", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Dumbbell Shoulder Press", "name_cn": "哑铃推举", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Incline Dumbbell Press", "name_cn": "上斜哑铃卧推", "sets": 2, "reps": "10-12", "rest": 60},
                    {"name": "Lateral Raise", "name_cn": "侧平举", "sets": 3, "reps": "12-15", "rest": 45},
                    {"name": "Tricep Pushdown", "name_cn": "三头下压", "sets": 2, "reps": "12-15", "rest": 45},
                ]},
                {"focus": "上肢拉", "exercises": [
                    {"name": "Pullups", "name_cn": "引体向上", "sets": 3, "reps": "3-5", "rest": 90},
                    {"name": "Barbell Row", "name_cn": "杠铃划船", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Seated Cable Row", "name_cn": "坐姿划船", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Face Pull", "name_cn": "面拉", "sets": 3, "reps": "12-15", "rest": 45},
                    {"name": "Dumbbell Curl", "name_cn": "哑铃弯举", "sets": 2, "reps": "12-15", "rest": 45},
                ]},
                {"focus": "全身", "exercises": [
                    {"name": "Deadlift", "name_cn": "硬拉", "sets": 3, "reps": "8-10", "rest": 120},
                    {"name": "Overhead Press", "name_cn": "实力推", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Pullups", "name_cn": "引体向上", "sets": 3, "reps": "3-5", "rest": 90},
                    {"name": "Dumbbell Row", "name_cn": "哑铃划船", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Plank", "name_cn": "平板支撑", "sets": 3, "reps": "30s", "rest": 45},
                ]},
            ],
        },
        'intermediate': {
            4: [
                {"focus": "下肢", "exercises": [
                    {"name": "Barbell Squat", "name_cn": "杠铃深蹲", "sets": 4, "reps": "8-10", "rest": 120},
                    {"name": "Romanian Deadlift", "name_cn": "罗马尼亚硬拉", "sets": 4, "reps": "8-10", "rest": 90},
                    {"name": "Leg Press", "name_cn": "腿举", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Bulgarian Split Squat", "name_cn": "保加利亚分腿蹲", "sets": 3, "reps": "8-10", "rest": 60},
                    {"name": "Calf Raises", "name_cn": "提踵", "sets": 4, "reps": "12-15", "rest": 45},
                ]},
                {"focus": "上肢推", "exercises": [
                    {"name": "Barbell Bench Press", "name_cn": "杠铃卧推", "sets": 4, "reps": "8-10", "rest": 120},
                    {"name": "Incline Barbell Press", "name_cn": "上斜杠铃卧推", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Dumbbell Shoulder Press", "name_cn": "哑铃推举", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Lateral Raise", "name_cn": "侧平举", "sets": 4, "reps": "12-15", "rest": 45},
                    {"name": "Tricep Pushdown", "name_cn": "三头下压", "sets": 3, "reps": "12-15", "rest": 45},
                ]},
                {"focus": "上肢拉", "exercises": [
                    {"name": "Pullups", "name_cn": "引体向上", "sets": 4, "reps": "5-8", "rest": 120},
                    {"name": "Barbell Row", "name_cn": "杠铃划船", "sets": 4, "reps": "8-10", "rest": 90},
                    {"name": "Face Pull", "name_cn": "面拉", "sets": 3, "reps": "12-15", "rest": 45},
                    {"name": "Dumbbell Curl", "name_cn": "哑铃弯举", "sets": 3, "reps": "10-12", "rest": 45},
                    {"name": "Hammer Curl", "name_cn": "锤式弯举", "sets": 2, "reps": "10-12", "rest": 45},
                ]},
                {"focus": "下肢+核心", "exercises": [
                    {"name": "Deadlift", "name_cn": "硬拉", "sets": 3, "reps": "6-8", "rest": 150},
                    {"name": "Front Squat", "name_cn": "前蹲", "sets": 3, "reps": "8-10", "rest": 120},
                    {"name": "Hanging Leg Raise", "name_cn": "悬垂举腿", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Russian Twist", "name_cn": "俄罗斯转体", "sets": 3, "reps": "12-15", "rest": 45},
                    {"name": "Farmer Walk", "name_cn": "农夫行走", "sets": 3, "reps": "30m", "rest": 60},
                ]},
            ],
        },
    },
    'muscle_gain': {
        'beginner': {
            3: [
                {"focus": "全身A", "exercises": [
                    {"name": "Barbell Squat", "name_cn": "杠铃深蹲", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Barbell Bench Press", "name_cn": "杠铃卧推", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Barbell Row", "name_cn": "杠铃划船", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Dumbbell Curl", "name_cn": "哑铃弯举", "sets": 2, "reps": "10-12", "rest": 60},
                    {"name": "Tricep Pushdown", "name_cn": "三头下压", "sets": 2, "reps": "10-12", "rest": 60},
                ]},
                {"focus": "全身B", "exercises": [
                    {"name": "Deadlift", "name_cn": "硬拉", "sets": 3, "reps": "8-10", "rest": 120},
                    {"name": "Overhead Press", "name_cn": "实力推", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Pullups", "name_cn": "引体向上", "sets": 3, "reps": "5-8", "rest": 90},
                    {"name": "Lunges", "name_cn": "箭步蹲", "sets": 2, "reps": "10-12", "rest": 60},
                    {"name": "Plank", "name_cn": "平板支撑", "sets": 3, "reps": "30s", "rest": 45},
                ]},
                {"focus": "全身C", "exercises": [
                    {"name": "Leg Press", "name_cn": "腿举", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Incline Dumbbell Press", "name_cn": "上斜哑铃卧推", "sets": 3, "reps": "8-10", "rest": 90},
                    {"name": "Seated Cable Row", "name_cn": "坐姿划船", "sets": 3, "reps": "10-12", "rest": 60},
                    {"name": "Lateral Raise", "name_cn": "侧平举", "sets": 3, "reps": "12-15", "rest": 45},
                    {"name": "Face Pull", "name_cn": "面拉", "sets": 2, "reps": "12-15", "rest": 45},
                ]},
            ],
        },
    },
}


def generate_plan(user_id=1, frequency=None, level=None):
    """生成训练计划"""
    user = get_user(user_id)
    if not user:
        return {"error": "用户未注册"}

    goal = user['goal']
    freq = frequency or 3  # 默认每周3次
    lvl = level or 'beginner'

    # 查找匹配模板
    goal_templates = TEMPLATES.get(goal, TEMPLATES['fat_loss'])
    freq_templates = goal_templates.get(lvl, goal_templates.get('beginner', {}))
    days_template = freq_templates.get(freq, freq_templates.get(3, []))

    if not days_template:
        return {"error": f"未找到匹配模板: goal={goal}, freq={freq}, level={lvl}"}

    # 构建计划
    plan_name = f"{'减脂' if goal == 'fat_loss' else '增肌'}计划 ({freq}次/周)"
    plan_days = []

    for i, day in enumerate(days_template):
        day_num = i + 1
        # 分配星期几（从周一开始）
        dow = day_num  # 1=周一, 2=周二, ...
        if dow > 7:
            dow = dow % 7 or 7

        plan_days.append({
            "day_of_week": dow,
            "focus": day['focus'],
            "exercises": day['exercises'],
        })

    return {
        "user_name": user['name'],
        "plan_name": plan_name,
        "goal": goal,
        "level": lvl,
        "frequency": freq,
        "days": plan_days,
    }


def save_plan(user_id, plan_data):
    """保存计划到数据库"""
    db = get_db()
    cur = db.cursor()

    # 先停用旧计划
    cur.execute("UPDATE workout_plans SET is_active = 0 WHERE user_id = ?", (user_id,))

    # 创建新计划
    cur.execute("""
        INSERT INTO workout_plans (user_id, name, goal, level, weekly_frequency, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
    """, (user_id, plan_data['plan_name'], plan_data['goal'], plan_data['level'], plan_data['frequency']))
    plan_id = cur.lastrowid

    # 保存每天
    for day in plan_data['days']:
        cur.execute("""
            INSERT INTO plan_days (plan_id, day_of_week, focus, exercises)
            VALUES (?, ?, ?, ?)
        """, (plan_id, day['day_of_week'], day['focus'], json.dumps(day['exercises'], ensure_ascii=False)))

    db.commit()
    db.close()
    return plan_id


def format_plan(plan_data):
    """格式化计划输出"""
    goal_labels = {'fat_loss': '减脂', 'muscle_gain': '增肌', 'maintenance': '维持', 'recomposition': '重组'}
    level_labels = {'beginner': '初级', 'intermediate': '中级', 'advanced': '高级'}
    dow_labels = {1: '周一', 2: '周二', 3: '周三', 4: '周四', 5: '周五', 6: '周六', 7: '周日'}

    lines = [
        "📋 训练计划",
        "──────────────────────────",
        f"👤 {plan_data['user_name']}",
        f"🎯 目标: {goal_labels.get(plan_data['goal'], plan_data['goal'])}",
        f"📊 水平: {level_labels.get(plan_data['level'], plan_data['level'])}",
        f"📅 频率: 每周{plan_data['frequency']}次",
        "",
    ]

    for day in plan_data['days']:
        dow_name = dow_labels.get(day['day_of_week'], f"Day {day['day_of_week']}")
        lines.append(f"Day {day['day_of_week']} - {dow_name} | {day['focus']}")
        lines.append("-" * 40)
        for ex in day['exercises']:
            rest = f"休息{ex['rest']}s" if ex.get('rest') else ""
            lines.append(f"  {ex['name_cn']} ({ex['name']}): {ex['sets']}×{ex['reps']}  {rest}")
        lines.append("")

    lines.append("💡 注意事项:")
    lines.append("  - ACSM 2026: 最小有效剂量即可产生显著效果，不必追求完美")
    lines.append("  - 每组保留1-2次余量（RPE 8-9），不必每组力竭")
    lines.append("  - 复合动作优先，辅助动作补充")
    lines.append("  - 每周增加2.5-5%训练量实现渐进超负荷")

    return "\n".join(lines)


# ============================================================
# 周报告
# ============================================================

def weekly_report(user_id=1):
    """生成周训练报告"""
    user = get_user(user_id)
    if not user:
        return {"error": "用户未注册"}

    today = datetime.datetime.now()
    # 本周一
    monday = today - datetime.timedelta(days=today.weekday())
    monday_str = monday.strftime('%Y-%m-%d')
    sunday_str = (monday + datetime.timedelta(days=6)).strftime('%Y-%m-%d')

    db = get_db()
    cur = db.cursor()

    # 本周训练
    cur.execute("""
        SELECT sess.date, sess.focus, sess.duration_minutes,
               COUNT(s.id) as total_sets,
               COALESCE(SUM(s.reps * s.weight), 0) as total_volume
        FROM workout_sessions sess
        LEFT JOIN workout_sets s ON s.session_id = sess.id
        WHERE sess.user_id = ? AND sess.date >= ? AND sess.date <= ?
        GROUP BY sess.id
        ORDER BY sess.date
    """, (user_id, monday_str, sunday_str))
    sessions = cur.fetchall()

    # 本周体重
    cur.execute("""
        SELECT recorded_at, weight FROM body_metrics
        WHERE user_id = ? AND recorded_at >= ?
        ORDER BY recorded_at DESC LIMIT 1
    """, (user_id, f"{monday_str} 00:00:00"))
    latest_weight = cur.fetchone()

    # 本周饮食汇总
    cur.execute("""
        SELECT COUNT(DISTINCT date) as days_with_meals,
               COALESCE(SUM(estimated_calories), 0) as total_cal,
               COALESCE(SUM(protein), 0) as total_protein
        FROM meal_records
        WHERE user_id = ? AND date >= ? AND date <= ?
    """, (user_id, monday_str, sunday_str))
    meal_stats = cur.fetchone()

    db.close()

    # 计算
    num_sessions = len(sessions)
    total_volume = sum(s[4] for s in sessions)
    total_sets = sum(s[3] for s in sessions)
    avg_duration = round(sum(s[2] or 0 for s in sessions) / max(num_sessions, 1))

    # 周目标完成率
    plan_freq = 3  # 默认每周3次
    completion_pct = round(num_sessions / plan_freq * 100)

    return {
        "user_name": user['name'],
        "week_range": f"{monday_str} ~ {sunday_str}",
        "num_sessions": num_sessions,
        "plan_frequency": plan_freq,
        "completion_pct": completion_pct,
        "total_volume": round(total_volume),
        "total_sets": total_sets,
        "avg_duration": avg_duration,
        "sessions": [{"date": s[0], "focus": s[1], "duration": s[2], "sets": s[3], "volume": round(s[4])} for s in sessions],
        "latest_weight": latest_weight[1] if latest_weight else user['weight'],
        "weight_change": round((latest_weight[1] - user['weight']), 1) if latest_weight else 0,
        "meal_days": meal_stats[0],
        "total_calories": round(meal_stats[1]),
        "total_protein": round(meal_stats[2]),
    }


def format_weekly_report(data):
    """格式化周报告"""
    lines = [
        "📅 周训练报告",
        "──────────────────────────",
        f"📆 {data['week_range']}",
        f"👤 {data['user_name']}",
        "",
        "🏋️ 训练统计:",
        f"  训练次数: {data['num_sessions']}/{data['plan_frequency']}次 ({data['completion_pct']}%)",
        f"  总训练量: {data['total_volume']} kg",
        f"  总组数: {data['total_sets']} 组",
        f"  平均时长: {data['avg_duration']} 分钟/次",
        "",
    ]

    if data['sessions']:
        lines.append("📋 训练明细:")
        for s in data['sessions']:
            lines.append(f"  {s['date']} | {s['focus'] or '未标注'} | {s['duration'] or '-'}min | {s['sets']}组 | {s['volume']}kg")
        lines.append("")

    lines.append(f"⚖️ 体重: {data['latest_weight']}kg ({data['weight_change']:+.1f}kg)")
    lines.append("")

    lines.append("🍽️ 饮食记录:")
    lines.append(f"  记录天数: {data['meal_days']}天")
    lines.append(f"  总热量: {data['total_calories']} kcal")
    lines.append(f"  总蛋白质: {data['total_protein']}g")
    lines.append("")

    # 建议
    suggestions = []
    if data['completion_pct'] < 80:
        suggestions.append(f"本周训练完成率 {data['completion_pct']}%，争取下周达到3次")
    if data['meal_days'] < 3:
        suggestions.append("饮食记录较少，建议每天记录以追踪热量")
    if data['weight_change'] > 0 and data.get('goal') == 'fat_loss':
        suggestions.append("体重上升，检查热量控制")

    if suggestions:
        lines.append("💡 改进建议:")
        for s in suggestions:
            lines.append(f"  - {s}")

    return "\n".join(lines)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'

    if cmd == 'generate':
        freq = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        level = sys.argv[3] if len(sys.argv) > 3 else 'beginner'
        plan = generate_plan(frequency=freq, level=level)
        if 'error' in plan:
            print(f"❌ {plan['error']}")
        else:
            print(format_plan(plan))

    elif cmd == 'save':
        freq = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        level = sys.argv[3] if len(sys.argv) > 3 else 'beginner'
        plan = generate_plan(frequency=freq, level=level)
        if 'error' in plan:
            print(f"❌ {plan['error']}")
        else:
            pid = save_plan(1, plan)
            print(f"✅ 计划已保存 (ID: {pid})")
            print()
            print(format_plan(plan))

    elif cmd == 'weekly':
        report = weekly_report()
        if 'error' in report:
            print(f"❌ {report['error']}")
        else:
            print(format_weekly_report(report))

    elif cmd == 'help':
        print("用法: python3 plan_engine.py <command> [args]")
        print("  generate [freq] [level]  - 生成训练计划（默认3次/周, beginner）")
    else:
        print("未知命令。可用: generate, save, weekly, help")
