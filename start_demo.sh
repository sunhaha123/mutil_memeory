#!/bin/bash

echo "=========================================="
echo "🚀 多Agent上下文管理演示系统"
echo "核心概念：每个Agent有自己的小上下文，全局上下文同步整体进度"
echo "=========================================="

echo ""
echo "📋 系统验证..."
python validate_system.py

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ 验证通过！启动LangGraph开发服务器..."
    echo ""
    echo "🌐 服务将在 http://localhost:6007 启动"
    echo "📖 请在浏览器中打开该地址使用LangGraph Studio"
    echo ""
    echo "🎯 使用说明："
    echo "1. 选择图表: multi_agent_system"
    echo "2. 输入消息: 启动多Agent协作系统"
    echo "3. 观察多Agent协作过程"
    echo ""
    echo "按Ctrl+C退出服务器"
    echo ""
    
    # 启动开发服务器
    langgraph dev --port 6007
else
    echo ""
    echo "❌ 验证失败，请检查错误信息"
    exit 1
fi