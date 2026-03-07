#!/bin/bash
# 启动所有服务的便捷脚本

echo "🚀 启动 Mini-AReaL 服务..."

# 检查依赖
python -c "import fastapi, uvicorn, aiohttp" 2>/dev/null || {
    echo "❌ 请先安装依赖: pip install -r requirements.txt"
    exit 1
}

# 创建日志目录
mkdir -p logs

# 启动 Mock 引擎 (端口 9000)
echo "[1/3] 启动 Mock 推理引擎 (端口 9000)..."
python mock_engine.py > logs/mock_engine.log 2>&1 &
MOCK_PID=$!
echo "   PID: $MOCK_PID"

# 等待启动
sleep 2

# 启动 Rollout Server (端口 8001)
echo "[2/3] 启动 Rollout Server (端口 8001)..."
python rollout_server.py > logs/rollout_server.log 2>&1 &
ROLLOUT_PID=$!
echo "   PID: $ROLLOUT_PID"

# 等待启动
sleep 2

# 启动 Gateway (端口 8000)
echo "[3/3] 启动 Gateway (端口 8000)..."
python gateway.py > logs/gateway.log 2>&1 &
GATEWAY_PID=$!
echo "   PID: $GATEWAY_PID"

# 保存 PID
echo "$MOCK_PID $ROLLOUT_PID $GATEWAY_PID" > .pids

echo ""
echo "✅ 所有服务已启动!"
echo ""
echo "查看日志:"
echo "  tail -f logs/mock_engine.log"
echo "  tail -f logs/rollout_server.log"
echo "  tail -f logs/gateway.log"
echo ""
echo "运行测试:"
echo "  python test_request.py"
echo ""
echo "停止服务:"
echo "  ./stop.sh"
