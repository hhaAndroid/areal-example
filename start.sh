#!/bin/bash
# 一键启动完整的 areal-example 服务栈
# 包括：N 个 Mock Engine + Rollout Server + Gateway

set -e  # 出错时退出

# 配置
NUM_ENGINES=${NUM_ENGINES:-3}          # 默认 3 个 engine
BASE_PORT=${BASE_PORT:-9000}           # Engine 起始端口
ROLLOUT_PORT=${ROLLOUT_PORT:-8001}     # Rollout Server 端口
GATEWAY_PORT=${GATEWAY_PORT:-8000}     # Gateway 端口

echo "🚀 areal-example 一键启动"
echo "========================"
echo ""
echo "配置:"
echo "  Engine 数量: $NUM_ENGINES"
echo "  Engine 端口: $BASE_PORT - $((BASE_PORT + NUM_ENGINES - 1))"
echo "  Rollout Server: $ROLLOUT_PORT"
echo "  Gateway: $GATEWAY_PORT"
echo ""

# 检查依赖
echo "📦 检查依赖..."
python -c "import fastapi, uvicorn, aiohttp" 2>/dev/null || {
    echo "❌ 缺少依赖，请先运行: pip install -r requirements.txt"
    exit 1
}
echo "  ✅ 依赖已安装"
echo ""

# 清理旧进程
echo "🧹 清理旧进程..."
pkill -f "mock_engine.py" 2>/dev/null || true
pkill -f "rollout_server.py" 2>/dev/null || true
pkill -f "gateway.py" 2>/dev/null || true
sleep 1
echo "  ✅ 已清理"
echo ""

# 创建日志目录
mkdir -p logs

# 存储进程 ID 和引擎地址
ENGINE_PIDS=()
ENGINE_URLS=()

# 1. 启动所有 Mock Engine
echo "🔧 启动 $NUM_ENGINES 个 Mock Engine..."
for i in $(seq 0 $((NUM_ENGINES - 1))); do
    port=$((BASE_PORT + i))
    name="engine-$i"
    
    python mock_engine.py --port $port --name $name > logs/$name.log 2>&1 &
    pid=$!
    ENGINE_PIDS+=($pid)
    ENGINE_URLS+=("http://localhost:$port")
    
    echo "  🟢 $name on port $port (PID: $pid)"
done

# 等待 engine 启动
echo ""
echo "⏳ 等待 Engines 就绪..."
sleep 2

# 健康检查 engines
echo "🔍 Engine 健康检查..."
for i in $(seq 0 $((NUM_ENGINES - 1))); do
    port=$((BASE_PORT + i))
    if curl -s "http://localhost:$port/health" > /dev/null 2>&1; then
        echo "  ✅ engine-$i (port $port)"
    else
        echo "  ❌ engine-$i (port $port) 启动失败"
        exit 1
    fi
done

# 2. 启动 Rollout Server
echo ""
echo "🔧 启动 Rollout Server..."

# 更新 Rollout Server 的配置（通过环境变量传递 engine 地址）
export ENGINE_URLS=$(IFS=,; echo "${ENGINE_URLS[*]}")

python rollout_server.py > logs/rollout_server.log 2>&1 &
ROLLOUT_PID=$!
echo "  🟢 Rollout Server on port $ROLLOUT_PORT (PID: $ROLLOUT_PID)"

echo "⏳ 等待 Rollout Server 就绪..."
sleep 2

if curl -s "http://localhost:$ROLLOUT_PORT/health" > /dev/null 2>&1; then
    echo "  ✅ Rollout Server"
else
    echo "  ❌ Rollout Server 启动失败"
    exit 1
fi

# 3. 启动 Gateway
echo ""
echo "🔧 启动 Gateway..."
python gateway.py > logs/gateway.log 2>&1 &
GATEWAY_PID=$!
echo "  🟢 Gateway on port $GATEWAY_PORT (PID: $GATEWAY_PID)"

echo "⏳ 等待 Gateway 就绪..."
sleep 2

if curl -s "http://localhost:$GATEWAY_PORT/health" > /dev/null 2>&1; then
    echo "  ✅ Gateway"
else
    echo "  ❌ Gateway 启动失败"
    exit 1
fi

# 保存 PID 到文件
echo "${ENGINE_PIDS[@]} $ROLLOUT_PID $GATEWAY_PID" > .pids
echo "$NUM_ENGINES" > .num_engines

echo ""
echo "========================================"
echo "🎉 areal-example 服务已启动!"
echo "========================================"
echo ""
echo "服务地址:"
echo "  Gateway:        http://localhost:$GATEWAY_PORT"
echo "  Rollout Server: http://localhost:$ROLLOUT_PORT"
echo "  Engines:"
for i in $(seq 0 $((NUM_ENGINES - 1))); do
    port=$((BASE_PORT + i))
    echo "    - engine-$i: http://localhost:$port"
done

echo ""
echo "运行测试:"
echo "  python test_request.py           # 单条请求测试"
echo "  python test_batch_rollout.py     # Batch Rollout 测试"
echo "  python test_multi_engine.py      # 多 Engine 测试"

echo ""
echo "查看日志:"
echo "  tail -f logs/*.log"

echo ""
echo "停止服务:"
echo "  ./stop.sh"
echo ""
echo "========================================"

# 保持脚本运行（可选，如果用户想前台运行）
# wait
