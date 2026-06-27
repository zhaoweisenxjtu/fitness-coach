#!/usr/bin/env python3
"""
健身教练分析引擎 — Phase 1
功能：
  1. 渐进超负荷分析（同动作跨session对比）
  2. 热量与宏量营养素分析（BMR→TDEE→目标摄入→实际对比）
"""

import sqlite3
import datetime
import json
import sys
import os

DB_USER = os.environ.get('FITNESS_DB', '/root/.openclaw/workspace/data/fitness_coach.db')
DB_KNOWLEDGE = os.environ.get('KNOWLEDGE_DB', '/root/.openclaw/workspace/knowledge/fitness/db/fitness.db')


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


def calc_bmr(user):
    """Mifflin-St Jeor 公式"""
    age = datetime.datetime.now().year - int(user['birth_date'][:4])
    bmr = 10 * user['weight'] + 6.25 * user['height'] - 5 * age
    bmr += 5 if user['gender'] == 'male' else -161
    return round(bmr)


def calc_tdee(bmr, activity_level):
    factors = {
        'sedentary': 1.2,
        'light': 1.375,
        'moderate': 1.55,
        'active': 1.725,
        'very_active': 1.9,
    }
    return round(bmr * factors.get(activity_level, 1.2))


def calc_target_calories(tdee, goal):
    adjustments = {
        'fat_loss': -400,
        'muscle_gain': 300,
        'maintenance': 0,
        'recomposition': -200,
    }
    return tdee + adjustments.get(goal, 0)


def calc_macros(target_cal, weight, goal):
    """按目标计算宏量营养素"""
    if goal == 'fat_loss':
        protein = round(weight * 2.0)  # 2.0g/kg
        fat = round(weight * 0.8)      # 0.8g/kg
    elif goal == 'muscle_gain':
        protein = round(weight * 2.2)
        fat = round(weight * 0.9)
    else:
        protein = round(weight * 1.8)
        fat = round(weight * 0.7)

    carbs = round((target_cal - protein * 4 - fat * 9) / 4)
    return protein, fat, max(carbs, 0)


def analyze_nutrition(user_id=1):
    """热量与宏量营养素分析"""
    user = get_user(user_id)
    if not user:
        return {"error": "用户未注册"}

    bmr = calc_bmr(user)
    tdee = calc_tdee(bmr, user['activity_level'])
    target_cal = calc_target_calories(tdee, user['goal'])
    target_protein, target_fat, target_carbs = calc_macros(target_cal, user['weight'], user['goal'])

    # 获取今日饮食记录
    today = datetime.datetime.now().strftime('%Y-%m-%d')
    db = get_db()
    cur = db.cursor()
    cur.execute("""
        SELECT COALESCE(SUM(estimated_calories), 0),
               COALESCE(SUM(protein), 0),
               COALESCE(SUM(fat), 0),
               COALESCE(SUM(carbohydrate), 0)
        FROM meal_records
        WHERE user_id = ? AND date = ?
    """, (user_id, today))
    actual_cal, actual_protein, actual_fat, actual_carbs = cur.fetchone()
    db.close()

    def pct(a, b):
        return round(a / b * 100, 1) if b > 0 else 0

    return {
        "user": user['name'],
        "date": today,
        "bmr": bmr,
        "tdee": tdee,
        "target_calories": target_cal,
        "target_protein": target_protein,
        "target_fat": target_fat,
        "target_carbs": target_carbs,
        "actual_calories": actual_cal,
        "actual_protein": actual_protein,
        "actual_fat": actual_fat,
        "actual_carbs": actual_carbs,
        "calorie_balance": actual_cal - target_cal,
        "protein_pct": pct(actual_protein, target_protein),
        "fat_pct": pct(actual_fat, target_fat),
        "carbs_pct": pct(actual_carbs, target_carbs),
    }


def analyze_progressive_overload(user_id=1, exercise_name=None, limit_sessions=5):
    """
    渐进超负荷分析
    对比同动作最近 N 次训练的重量/次数/组数趋势
    """
    db = get_db()
    cur = db.cursor()

    # 获取用户所有训练过的动作
    if exercise_name:
        cur.execute("""
            SELECT DISTINCT s.exercise_name, s.exercise_name_cn
            FROM workout_sets s
            JOIN workout_sessions sess ON s.session_id = sess.id
            WHERE sess.user_id = ? AND s.exercise_name = ?
            ORDER BY s.exercise_name
        """, (user_id, exercise_name))
    else:
        cur.execute("""
            SELECT DISTINCT s.exercise_name, s.exercise_name_cn
            FROM workout_sets s
            JOIN workout_sessions sess ON s.session_id = sess.id
            WHERE sess.user_id = ?
            ORDER BY s.exercise_name
        """, (user_id,))

    exercises = cur.fetchall()
    results = []

    for ex_name, ex_cn in exercises:
        # 获取最近 N 次训练该动作的 session
        cur.execute("""
            SELECT sess.id, sess.date, sess.focus
            FROM workout_sessions sess
            JOIN workout_sets s ON s.session_id = sess.id
            WHERE sess.user_id = ? AND s.exercise_name = ?
            GROUP BY sess.id
            ORDER BY sess.date DESC
            LIMIT ?
        """, (user_id, ex_name, limit_sessions))

        sessions = cur.fetchall()
        if len(sessions) < 2:
            continue  # 至少需要2次才能对比

        session_data = []
        for sid, sdate, sfocus in reversed(sessions):
            cur.execute("""
                SELECT set_number, reps, weight, rpe
                FROM workout_sets
                WHERE session_id = ? AND exercise_name = ?
                ORDER BY set_number
            """, (sid, ex_name))
            sets = cur.fetchall()
            total_volume = sum(s[1] * s[2] for s in sets if s[2] > 0)
            total_reps = sum(s[1] for s in sets)
            max_weight = max(s[2] for s in sets) if sets else 0
            avg_rpe = round(sum(s[3] for s in sets if s[3]) / max(len([s for s in sets if s[3]]), 1), 1)

            session_data.append({
                "date": sdate,
                "focus": sfocus,
                "sets": len(sets),
                "total_reps": total_reps,
                "total_volume": total_volume,
                "max_weight": max_weight,
                "avg_rpe": avg_rpe,
                "set_details": [{"set": s[0], "reps": s[1], "weight": s[2], "rpe": s[3]} for s in sets]
            })

        # 计算趋势
        first, last = session_data[0], session_data[-1]
        vol_delta = last['total_volume'] - first['total_volume']
        vol_pct = round(vol_delta / first['total_volume'] * 100, 1) if first['total_volume'] > 0 else 0
        weight_delta = last['max_weight'] - first['max_weight']
        reps_delta = last['total_reps'] - first['total_reps']

        # 判断趋势
        if vol_pct > 5:
            trend = "进步 ✅"
        elif vol_pct < -5:
            trend = "退步 ❌"
        else:
            trend = "持平 ⚠️"

        results.append({
            "exercise_name": ex_name,
            "exercise_name_cn": ex_cn or ex_name,
            "sessions_compared": len(session_data),
            "trend": trend,
            "volume_delta_pct": vol_pct,
            "weight_delta_kg": weight_delta,
            "reps_delta": reps_delta,
            "first_session": first,
            "last_session": last,
            "all_sessions": session_data,
        })

    db.close()
    return results


def format_nutrition_report(data):
    """格式化营养分析报告"""
    bal = data['calorie_balance']
    bal_str = f"+{bal}" if bal > 0 else str(bal)

    lines = [
        "📊 每日营养分析",
        "──────────────────────────",
        f"🔥 BMR: {data['bmr']} kcal",
        f"📈 TDEE: {data['tdee']} kcal",
        f"🎯 目标摄入: {data['target_calories']} kcal",
        f"🍽️ 实际摄入: {data['actual_calories']} kcal",
        f"📊 热量平衡: {bal_str} kcal ({'盈余' if bal > 0 else '缺口'})",
        "",
        "宏量营养素:",
    ]

    def macro_line(name, actual, target, pct):
        status = "✅" if pct >= 80 else "⚠️" if pct >= 50 else "❌"
        return f"  {name}: {actual}g / 目标 {target}g ({pct}%) {status}"

    lines.append(macro_line("蛋白质", data['actual_protein'], data['target_protein'], data['protein_pct']))
    lines.append(macro_line("碳水", data['actual_carbs'], data['target_carbs'], data['carbs_pct']))
    lines.append(macro_line("脂肪", data['actual_fat'], data['target_fat'], data['fat_pct']))

    # 建议
    suggestions = []
    if data['protein_pct'] < 80:
        suggestions.append(f"蛋白质不足，建议补充 {round(data['target_protein'] - data['actual_protein'])}g")
    if data['calorie_balance'] > 0 and data['user_goal'] == 'fat_loss':
        suggestions.append("热量盈余，注意控制总摄入")
    if data['calorie_balance'] < -500:
        suggestions.append("热量缺口过大，注意不要低于TDEE-500，防止代谢下降")

    if suggestions:
        lines.append("")
        lines.append("💡 改进建议:")
        for s in suggestions:
            lines.append(f"  - {s}")

    return "\n".join(lines)


def format_overload_report(results):
    """格式化渐进超负荷分析报告"""
    if not results:
        return "暂无足够数据进行分析（至少需要2次训练记录）"

    lines = ["📈 渐进超负荷分析", "──────────────────────────"]

    for r in results:
        lines.append("")
        lines.append(f"🏋️ {r['exercise_name_cn']} ({r['exercise_name']})")
        lines.append(f"  对比最近 {r['sessions_compared']} 次训练")
        lines.append(f"  趋势: {r['trend']}")
        lines.append(f"  训练量变化: {r['volume_delta_pct']}%")
        if r['weight_delta_kg'] != 0:
            lines.append(f"  最大重量变化: {r['weight_delta_kg']:+.1f}kg")
        if r['reps_delta'] != 0:
            lines.append(f"  总次数变化: {r['reps_delta']:+d}次")

        # 显示最近两次对比
        lines.append("")
        lines.append(f"  📅 {r['first_session']['date']} → {r['last_session']['date']}:")
        lines.append(f"    组数: {r['first_session']['sets']} → {r['last_session']['sets']}")
        lines.append(f"    总次数: {r['first_session']['total_reps']} → {r['last_session']['total_reps']}")
        lines.append(f"    训练量: {r['first_session']['total_volume']:.0f}kg → {r['last_session']['total_volume']:.0f}kg")

        # 建议
        if '进步' in r['trend']:
            lines.append(f"  💡 建议: 保持节奏，下次可尝试增加1-2次或加2.5kg")
        elif '退步' in r['trend']:
            lines.append(f"  💡 建议: 检查恢复状态，考虑减载一周或增加组间休息")
        else:
            lines.append(f"  💡 建议: 尝试小幅增加训练量（+1组或+1次）")

    return "\n".join(lines)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'help'

    if cmd == 'nutrition':
        data = analyze_nutrition()
        print(format_nutrition_report(data))

    elif cmd == 'overload':
        ex = sys.argv[2] if len(sys.argv) > 2 else None
        results = analyze_progressive_overload(exercise_name=ex)
        print(format_overload_report(results))

    elif cmd == 'all':
        print("=" * 50)
        print("📊 健身分析报告")
        print("=" * 50)
        print()
        nutrition = analyze_nutrition()
        print(format_nutrition_report(nutrition))
        print()
        overload = analyze_progressive_overload()
        print(format_overload_report(overload))

    else:
        print("用法: python3 analysis_engine.py <command>")
        print("  nutrition  - 热量与营养素分析")
        print("  overload   - 渐进超负荷分析")
        print("  overload <exercise_name> - 指定动作分析")
        print("  all        - 完整报告")
