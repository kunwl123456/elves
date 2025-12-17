#!/bin/bash

# 飞书智能助手启动脚本

echo "================================"
echo "🚀 飞书智能助手启动脚本"
echo "================================"

# 检查.env文件
if [ ! -f ".env" ]; then
    echo "❌ 错误: 未找到 .env 文件"
    echo "请复制 config.example 为 .env 并填写配置"
    exit 1
fi

# 创建必要的目录
mkdir -p data/chroma
mkdir -p logs

echo "✅ 目录检查完成"

# 检查Python版本
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "🐍 Python版本: $python_version"

# 安装依赖（可选）
read -p "是否安装/更新依赖? (y/n): " install_deps
if [ "$install_deps" = "y" ]; then
    echo "📦 正在安装依赖..."
    pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
fi

# 启动服务
echo "🚀 正在启动服务..."
python3 main.py

