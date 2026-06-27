---
name: fitness-coach
description: "AI fitness coach that tracks body metrics, workouts, and diet via SQLite database. Provides evidence-based training advice (ACSM 2026), calorie analysis, and meal photo recognition. Trigger when: (1) User describes a workout session, (2) User asks for training advice or plan, (3) User logs food or sends a meal photo, (4) User asks about calorie intake or nutrition, (5) User wants progress reports or body metric tracking, (6) User registers or updates personal info."
---

# Fitness Coach — AI 健身教练

## Overview

AI-powered fitness coach that stores user data in SQLite, analyzes training performance against ACSM 2026 guidelines, tracks diet with photo recognition, and provides personalized recommendations.

The agent reads this skill on trigger, then:

1. Checks if database exists → runs `scripts/init_db.sh` if not
2. Loads `scripts/analysis_engine.py` for progressive overload & nutrition analysis
3. Loads `references/calculation_engine.py` for BMR/TDEE/Volume calculations
4. Queries `knowledge/fitness/db/fitness.db` for exercise database, food composition, and training guidelines
5. Operates via SQL queries against the user data tables
6. Outputs structured analysis following built-in templates

## Core Capabilities

### 1. User Management

Register or update user profile:

```
📋 用户注册
──────────────────────────
姓名 / 性别 / 出生日期 / 身高(cm) / 体重(kg)
体脂率(%) / 活动水平 / 健身目标
```

**活动水平 (Activity Level):**
| 级别 | 描述 | 系数 |
|------|------|------|
| sedentary | 久坐办公，几乎不运动 | 1.2 |
| light | 每周运动1-3天 | 1.375 |
| moderate | 每周运动3-5天 | 1.55 |
| active | 每周运动6-7天 | 1.725 |
| very_active | 高强度运动/体力劳动 | 1.9 |

**健身目标 (Goal):**
- `fat_loss` — 减脂
- `muscle_gain` — 增肌
- `maintenance` — 维持
- `recomposition` — 身体重组（同时减脂增肌）

### 2. Workout Tracking & Analysis

**记录训练：**
用户描述训练内容 → 解析动作/组数/次数/重量/RPE → 存入数据库

```
🏋️ 训练记录
──────────────────────────
日期: 2026-06-26
动作: 深蹲 3×8×80kg RPE 8
      卧推 3×10×60kg RPE 7
      划船 3×10×50kg RPE 7
```

**训练量计算 (Volume):**
- 单动作训练量 = 组数 × 次数 × 重量
- 总训练量 = Σ 所有动作训练量
- 密度 = 总训练量 / 训练时长

**渐进超负荷分析（Phase 1）：**
使用 `scripts/analysis_engine.py overload [exercise_name]` 自动分析：
- 对比同动作最近 N 次训练（默认5次）
- 分析维度：训练量、最大重量、总次数、RPE趋势
- 判断：进步 ✅ / 持平 ⚠️ / 退步 ❌
- 基于 ACSM 2026 给出建议（最小有效剂量原则）

**训练表现报告模板：**
```
📊 训练分析
──────────────────────────
📅 本次训练: {日期} | {时长}分钟
🏆 总训练量: {volume} kg
📈 对比上周: +{delta}% {趋势}

动作分析:
  {动作1}: {当前} vs 历史平均 {历史} → {趋势}
  {动作2}: {当前} vs 历史平均 {历史} → {趋势}

💡 建议:
  - {基于ACSM 2026指南的具体建议}
```

**完整分析报告：**
```bash
python3 scripts/analysis_engine.py all
```
输出营养分析 + 渐进超负荷分析

### 3. Diet Tracking & Photo Recognition

**文字记录饮食：**
用户描述吃了什么 → 匹配食物成分表 → 计算热量和营养素

```
🍽️ 饮食记录
──────────────────────────
早餐: 全麦面包2片(60g) + 鸡蛋1个(50g) + 牛奶200ml
午餐: 鸡胸肉150g + 米饭200g + 西兰花100g
```

**拍照识别饮食：**
用户发送食物照片 → Agent 视觉识别食物种类和份量 → 匹配食物成分表 → 自动记录

```
📸 饮食识别
──────────────────────────
识别结果: 米饭(约200g) + 红烧鸡腿(约150g) + 炒青菜(约100g)
热量估算: 约 520 kcal
蛋白质: 32g | 脂肪: 18g | 碳水: 62g
```

### 4. Daily Calorie Analysis

**计算流程（由 analysis_engine.py 自动执行）：**
1. BMR = 10×体重(kg) + 6.25×身高(cm) - 5×年龄 + 修正值(男+5/女-161)
2. TDEE = BMR × 活动系数
3. 目标摄入 = TDEE + 调整值（减脂-400 / 增肌+300 / 维持0 / 重组-200）
4. 宏量营养素目标：蛋白质2.0g/kg（减脂）/ 2.2g/kg（增肌），脂肪0.8g/kg（减脂）/ 0.9g/kg（增肌），剩余热量分配给碳水
5. 对比实际摄入 → 热量缺口/盈余分析

**调用方式：**
```bash
python3 scripts/analysis_engine.py nutrition
```

**每日报告模板：**
```
📊 每日营养分析
──────────────────────────
🔥 BMR: {bmr} kcal
📈 TDEE: {tdee} kcal
🎯 目标摄入: {target} kcal
🍽️ 实际摄入: {actual} kcal
📊 热量平衡: {balance} kcal ({盈余/缺口})

宏量营养素:
  蛋白质: {protein}g / 目标 {target_protein}g ({pct}%) ✅/⚠️/❌
  碳水:   {carbs}g / 目标 {target_carbs}g ({pct}%) ✅/⚠️/❌
  脂肪:   {fat}g / 目标 {target_fat}g ({pct}%) ✅/⚠️/❌

💡 改进建议:
  - {具体建议}
```

### 5. Training Plan Generation (Phase 2)

使用 `scripts/plan_engine.py` 基于 ACSM 2026 指南自动生成个性化训练计划。

**调用方式：**
```bash
# 生成并预览（不保存）
python3 scripts/plan_engine.py generate [频率] [水平]
# 示例：每周3次，初级
python3 scripts/plan_engine.py generate 3 beginner

# 生成并保存到数据库
python3 scripts/plan_engine.py save [频率] [水平]
```

**支持模板：**
| 目标 | 频率 | 水平 | 说明 |
|------|------|------|------|
| 减脂 | 3次/周 | 初级 | 全身训练×3，复合动作为主 |
| 减脂 | 4次/周 | 初级 | 下肢/上肢推/上肢拉/全身分化 |
| 减脂 | 4次/周 | 中级 | 下肢/上肢推/上肢拉/下肢+核心 |
| 增肌 | 3次/周 | 初级 | 全身A/B/C循环，复合+孤立 |

**输出模板：**
```
📋 训练计划
──────────────────────────
👤 {user_name}
🎯 目标: {goal}
📊 水平: {level}
📅 频率: 每周{frequency}次

Day 1 - 周一 | {focus}
----------------------------------------
  {动作}: {组数}×{次数}  休息{rest}s
  ...

💡 注意事项:
  - ACSM 2026: 最小有效剂量即可产生显著效果
  - 每组保留1-2次余量（RPE 8-9）
  - 每周增加2.5-5%训练量实现渐进超负荷
```

### 6. Weekly Report (Phase 2)

使用 `scripts/plan_engine.py weekly` 生成周训练报告。

**调用方式：**
```bash
python3 scripts/plan_engine.py weekly
```

**输出模板：**
```
📅 周训练报告
──────────────────────────
📆 {week_range}
👤 {user_name}

🏋️ 训练统计:
  训练次数: {n}/{plan}次 ({pct}%)
  总训练量: {volume} kg
  总组数: {sets} 组

📋 训练明细:
  {date} | {focus} | {duration}min | {sets}组 | {volume}kg

⚖️ 体重: {weight}kg ({change})

🍽️ 饮食记录:
  记录天数: {days}
  总热量: {cal} kcal

💡 改进建议:
  - {建议}
```

### 7. Habit Check-in System (Phase 3)

使用 `scripts/habit_engine.py` 管理习惯打卡。

**支持的习惯类型：**
- `workout` — 🏋️ 训练
- `diet` — 🍽️ 饮食记录
- `weight` — ⚖️ 称重
- `water` — 💧 饮水达标
- `sleep` — 😴 睡眠达标

**调用方式：**
```bash
# 打卡
python3 scripts/habit_engine.py checkin workout
python3 scripts/habit_engine.py checkin diet

# 查看所有打卡状态
python3 scripts/habit_engine.py streaks

# 每日总结
python3 scripts/habit_engine.py daily
```

**输出模板：**
```
📊 习惯打卡状态
──────────────────────────
  🏋️ 训练: 🔥 连续7天 | 本月10天
  🍽️ 饮食记录: ✅ 连续3天 | 本月5天
  ⚖️ 称重: ⬜ 连续0天 | 本月0天
  ...

💡 保持连续打卡，习惯21天形成！
```

### 8. Exercise Recommendation Engine (Phase 3)

使用 `scripts/habit_engine.py` 推荐动作和查找替代。

**调用方式：**
```bash
# 按肌群推荐动作
python3 scripts/habit_engine.py recommend 背
python3 scripts/habit_engine.py recommend 胸 barbell
python3 scripts/habit_engine.py recommend 腿 beginner

# 查找替代动作
python3 scripts/habit_engine.py alternative Pullups
python3 scripts/habit_engine.py alternative "Barbell Squat"
```

**支持肌群：** 胸/背/腿/肩/二头/三头/腹/臀/腘绳/小腿/前臂/下背/中背/斜方

**输出模板：**
```
🏋️ 背 动作推荐
──────────────────────────
  V-Bar Pullup (V-Bar Pullup)
    器材: 自重 | 难度: 初级
  Leverage Iso Row (Leverage Iso Row)
    器材: machine | 难度: 初级
  ...
```

## Database

### 知识库表（只读，位于 knowledge/fitness/db/fitness.db）
```
exercises              → 873 exercises from free-exercise-db
foods                  → China food composition data (6th edition)
training_guidelines    → ACSM 2026 / WHO guidelines
training_principles    → NSCA training principles
injury_knowledge       → Sports injury prevention & treatment
supplements            → Evidence-based supplement guide
posture_correction     → Posture correction protocols
macronutrient_reference → Macronutrient recommendations
workout_templates      → Pre-built workout plans
```

### 用户数据表（运行时创建，位于 data/fitness_coach.db）
```
users                  → User profiles & goals
body_metrics           → Body measurement history
workout_sessions       → Workout session records
workout_sets           → Individual set records
meal_records           → Diet/meal records
daily_summary          → Daily nutrition & workout summary
workout_plans          → Generated training plans
plan_days              → Daily plan details
```

## Initialization

1. Create user database: `scripts/init_db.sh`
2. Verify knowledge base exists at `knowledge/fitness/db/fitness.db`
3. After init, prompt user for: name, gender, birth date, height, weight, activity level, goal

## References

- `scripts/analysis_engine.py` — Progressive overload & nutrition analysis engine (Phase 1)
- `scripts/plan_engine.py` — Training plan generation & weekly report engine (Phase 2)
- `scripts/habit_engine.py` — Habit check-in & exercise recommendation engine (Phase 3)
- `references/calculation_engine.py` — BMR/TDEE/Volume calculation functions
- `references/schema.sql` — User data table schema
- `references/query_templates.sql` — Common analysis queries
- `knowledge/fitness/db/fitness.db` — Knowledge base (exercises, foods, guidelines)
