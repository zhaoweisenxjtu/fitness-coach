#!/bin/bash
# 健身教练数据库初始化脚本

DB_DIR="/root/.openclaw/workspace/data"
DB_PATH="$DB_DIR/fitness_coach.db"
SCHEMA_PATH="$(dirname "$0")/../references/schema.sql"
KNOWLEDGE_DB="/root/.openclaw/workspace/knowledge/fitness/db/fitness.db"

echo "🏋️ 健身教练数据库初始化"
echo "──────────────────────────"

# 创建数据目录
mkdir -p "$DB_DIR"

# 检查知识库是否存在
if [ -f "$KNOWLEDGE_DB" ]; then
    EXERCISES=$(sqlite3 "$KNOWLEDGE_DB" "SELECT COUNT(*) FROM exercises;" 2>/dev/null)
    FOODS=$(sqlite3 "$KNOWLEDGE_DB" "SELECT COUNT(*) FROM foods;" 2>/dev/null)
    echo "✅ 知识库已就绪: $EXERCISES 个动作, $FOODS 条食物数据"
else
    echo "⚠️  知识库不存在: $KNOWLEDGE_DB"
    echo "   请先运行知识库初始化"
fi

# 创建用户数据库
if [ -f "$DB_PATH" ]; then
    echo "ℹ️  用户数据库已存在: $DB_PATH"
else
    echo "📦 创建用户数据库..."
    sqlite3 "$DB_PATH" < "$SCHEMA_PATH"
    if [ $? -eq 0 ]; then
        echo "✅ 用户数据库创建成功"
    else
        echo "❌ 用户数据库创建失败"
        exit 1
    fi
fi

# 验证
echo ""
echo "📊 数据库状态:"
echo "──────────────────────────"
sqlite3 "$DB_PATH" ".tables"
echo ""
echo "✅ 初始化完成"
