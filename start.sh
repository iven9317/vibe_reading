#!/bin/bash

# 学习资料解析工具 - 启动脚本

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}  学习资料解析与学习成果生成工具${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# 检查是否存在 .env 文件
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}未找到 .env 配置文件，正在从示例文件创建...${NC}"
    cp .env.example .env
    echo -e "${YELLOW}请编辑 .env 文件，填入您的 OpenAI API Key${NC}"
    echo -e "${YELLOW}编辑完成后重新运行此脚本${NC}"
    exit 1
fi

# 检查 OPENAI_API_KEY
source .env
if [ -z "$OPENAI_API_KEY" ] || [ "$OPENAI_API_KEY" = "sk-your-api-key-here" ]; then
    echo -e "${RED}错误：请在 .env 文件中配置有效的 OPENAI_API_KEY${NC}"
    exit 1
fi

# 创建必要的目录
mkdir -p uploads outputs

# 检查启动方式
if command -v docker-compose &> /dev/null || command -v docker &> /dev/null; then
    echo -e "${GREEN}检测到 Docker，使用 Docker 方式启动...${NC}"

    if command -v docker-compose &> /dev/null; then
        docker-compose up --build -d
    else
        docker compose up --build -d
    fi

    echo ""
    echo -e "${GREEN}服务已启动！${NC}"
    echo -e "访问地址: ${GREEN}http://localhost:${BACKEND_PORT:-8000}${NC}"
    echo ""
    echo "查看日志: docker-compose logs -f"
    echo "停止服务: docker-compose down"
else
    echo -e "${YELLOW}未检测到 Docker，使用本地 Python 环境启动...${NC}"

    # 检查 Python
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}错误：未找到 Python3，请先安装 Python 3.10+${NC}"
        exit 1
    fi

    # 检查虚拟环境
    if [ ! -d "venv" ]; then
        echo "创建虚拟环境..."
        python3 -m venv venv
    fi

    # 激活虚拟环境
    source venv/bin/activate

    # 安装依赖
    echo "安装依赖..."
    pip install -r backend/requirements.txt

    # 设置环境变量
    export PYTHONPATH="$(pwd)/backend"

    # 启动服务
    echo ""
    echo -e "${GREEN}启动服务...${NC}"
    echo -e "访问地址: ${GREEN}http://localhost:${BACKEND_PORT:-8000}${NC}"
    echo ""

    cd backend
    uvicorn app.main:app --host 0.0.0.0 --port ${BACKEND_PORT:-8000} --reload
fi
