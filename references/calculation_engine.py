#!/usr/bin/env python3
"""
健身教练计算引擎
BMR / TDEE / 训练量 / 宏量营养素计算
"""
import math

# ============================================================
# BMR 计算（Mifflin-St Jeor 公式）
# ============================================================
def calc_bmr(weight_kg, height_cm, age, gender):
    """
    计算基础代谢率
    weight_kg: 体重(kg)
    height_cm: 身高(cm)
    age: 年龄
    gender: 'male' 或 'female'
    """
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age
    if gender == 'male':
        bmr += 5
    else:
        bmr -= 161
    return round(bmr, 1)

# ============================================================
# TDEE 计算
# ============================================================
ACTIVITY_FACTORS = {
    'sedentary': 1.2,      # 久坐
    'light': 1.375,        # 轻度活动
    'moderate': 1.55,      # 中度活动
    'active': 1.725,       # 活跃
    'very_active': 1.9,    # 高强度
}

def calc_tdee(bmr, activity_level):
    """计算每日总能量消耗"""
    factor = ACTIVITY_FACTORS.get(activity_level, 1.2)
    return round(bmr * factor, 1)

# ============================================================
# 目标摄入计算
# ============================================================
GOAL_ADJUSTMENTS = {
    'fat_loss': -400,          # 减脂：缺口400kcal
    'muscle_gain': 350,        # 增肌：盈余350kcal
    'maintenance': 0,          # 维持
    'recomposition': -250,     # 身体重组：轻微缺口
}

PROTEIN_RANGES = {
    'fat_loss': (1.8, 2.2),
    'muscle_gain': (1.6, 2.2),
    'maintenance': (1.2, 1.6),
    'recomposition': (2.0, 2.4),
}

FAT_RANGE = (0.8, 1.2)  # g/kg 体重

def calc_targets(weight_kg, tdee, goal):
    """计算目标宏量营养素"""
    adj = GOAL_ADJUSTMENTS.get(goal, 0)
    target_cal = round(tdee + adj)

    # 蛋白质
    p_min, p_max = PROTEIN_RANGES.get(goal, (1.2, 1.6))
    protein_g = round(weight_kg * ((p_min + p_max) / 2))

    # 脂肪
    fat_g = round(weight_kg * ((FAT_RANGE[0] + FAT_RANGE[1]) / 2))

    # 碳水（剩余热量）
    protein_cal = protein_g * 4
    fat_cal = fat_g * 9
    carb_cal = target_cal - protein_cal - fat_cal
    carb_g = max(round(carb_cal / 4), 100)  # 最低100g

    return {
        'calories': target_cal,
        'protein_g': protein_g,
        'fat_g': fat_g,
        'carbs_g': carb_g,
    }

# ============================================================
# 训练量计算
# ============================================================
def calc_volume(sets, reps, weight):
    """计算单动作训练量"""
    return sets * reps * weight

def calc_total_volume(exercises):
    """
    计算总训练量
    exercises: [(sets, reps, weight), ...]
    """
    return sum(s * r * w for s, r, w in exercises)

# ============================================================
# 渐进超负荷分析
# ============================================================
def analyze_progression(current_volume, history_volumes):
    """
    分析渐进超负荷
    current_volume: 本次训练量
    history_volumes: 历史训练量列表（最近3次）
    返回: (趋势, 变化百分比, 建议)
    """
    if not history_volumes:
        return ('new', 0, '首次记录，建立基线')

    avg_history = sum(history_volumes) / len(history_volumes)
    delta = current_volume - avg_history
    delta_pct = round((delta / avg_history) * 100, 1) if avg_history > 0 else 0

    if delta_pct > 5:
        trend = 'up'
        suggestion = f'训练量增加 {delta_pct}%，继续保持渐进超负荷'
    elif delta_pct >= -5:
        trend = 'stable'
        suggestion = f'训练量持平 ({delta_pct}%)，建议下周增加重量或次数'
    else:
        trend = 'down'
        suggestion = f'训练量下降 {delta_pct}%，检查是否过度训练或恢复不足'

    return (trend, delta_pct, suggestion)

# ============================================================
# 热量分析
# ============================================================
def analyze_calories(actual_cal, target_cal, actual_protein, target_protein,
                     actual_fat, target_fat, actual_carbs, target_carbs):
    """分析每日热量和营养素摄入"""
    balance = actual_cal - target_cal
    results = {
        'calorie_balance': round(balance, 1),
        'calorie_status': 'over' if balance > 100 else ('under' if balance < -100 else 'on_target'),
        'protein_pct': round((actual_protein / target_protein) * 100, 1) if target_protein > 0 else 0,
        'fat_pct': round((actual_fat / target_fat) * 100, 1) if target_fat > 0 else 0,
        'carbs_pct': round((actual_carbs / target_carbs) * 100, 1) if target_carbs > 0 else 0,
    }

    suggestions = []
    if results['calorie_status'] == 'over':
        suggestions.append(f'热量超标 {abs(balance)}kcal，建议减少高热量食物')
    elif results['calorie_status'] == 'under':
        suggestions.append(f'热量不足 {abs(balance)}kcal，建议适当增加摄入')

    if results['protein_pct'] < 80:
        suggestions.append(f'蛋白质摄入不足（仅达目标的{results["protein_pct"]}%），建议增加肉蛋奶或蛋白粉')
    if results['fat_pct'] > 120:
        suggestions.append('脂肪摄入偏高，注意控制烹饪油和坚果量')

    results['suggestions'] = suggestions
    return results

# ============================================================
# 年龄计算
# ============================================================
def calc_age(birth_date):
    """从出生日期计算年龄"""
    from datetime import datetime
    if not birth_date:
        return 30  # 默认
    try:
        born = datetime.strptime(birth_date, '%Y-%m-%d')
        today = datetime.now()
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    except:
        return 30

# ============================================================
# 测试
# ============================================================
if __name__ == '__main__':
    # 示例：30岁男性，175cm，75kg，中度活动，减脂
    bmr = calc_bmr(75, 175, 30, 'male')
    tdee = calc_tdee(bmr, 'moderate')
    targets = calc_targets(75, tdee, 'fat_loss')

    print(f"BMR: {bmr} kcal")
    print(f"TDEE: {tdee} kcal")
    print(f"目标: {targets}")

    # 训练量分析
    current = calc_volume(3, 8, 80) + calc_volume(3, 10, 60)
    history = [calc_volume(3, 8, 75) + calc_volume(3, 10, 55),
               calc_volume(3, 8, 75) + calc_volume(3, 10, 55)]
    trend, pct, sug = analyze_progression(current, history)
    print(f"\n训练量: {current} kg")
    print(f"趋势: {trend} ({pct}%)")
    print(f"建议: {sug}")
