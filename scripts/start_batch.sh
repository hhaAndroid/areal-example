#!/bin/bash
# Start Batch RL Router and SGLang servers

set -e

# Configuration
ROUTER_PORT=${ROUTER_PORT:-8080}
NUM_WORKERS=${NUM_WORKERS:-4}
MODEL_PATH=${MODEL_PATH:-"Qwen/Qwen2.5-0.5B-Instruct"}
BASE_PORT=${BASE_PORT:-30000}

echo "🚀 Starting Batch RL Infrastructure"
echo "===================================="
echo "Router Port: $ROUTER_PORT"
echo "Num Workers: $NUM_WORKERS"
echo "Model: $MODEL_PATH"
echo ""

# Build SGLang URL list
SGLANG_URLS=""
for i in $(seq 0 $((NUM_WORKERS-1))); do
    PORT=$((BASE_PORT + i))
    if [ -n "$SGLANG_URLS" ]; then
        SGLANG_URLS="${SGLANG_URLS},"
    fi
    SGLANG_URLS="${SGLANG_URLS}http://localhost:${PORT}"
done

echo "🔗 SGLang URLs: $SGLANG_URLS"
echo ""

# Create logs directory
mkdir -p logs

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Stopping all servers..."
    pkill -f "sglang.launch_server" 2>/dev/null || true
    pkill -f "batch_rl.router" 2>/dev/null || true
    exit 0
}
trap cleanup INT TERM

# Start SGLang servers
echo "📡 Starting SGLang servers..."
for i in $(seq 0 $((NUM_WORKERS-1))); do
    PORT=$((BASE_PORT + i))
    echo "   Starting worker $i on port $PORT..."
    
    python -m sglang.launch_server \
        --model-path "$MODEL_PATH" \
        --port $PORT \
        --host 0.0.0.0 \
        --dp-size 1 \
        2>&1 | tee "logs/sglang_$i.log" &
    
    WORKER_PIDS[$i]=$!
done

# Wait for SGLang servers to be ready
echo ""
echo "⏳ Waiting for SGLang servers to be ready..."
sleep 10

# Check if servers are healthy
for i in $(seq 0 $((NUM_WORKERS-1))); do
    PORT=$((BASE_PORT + i))
    MAX_RETRIES=30
    RETRY=0
    
    while ! curl -s "http://localhost:$PORT/health" > /dev/null 2>&1; do
        RETRY=$((RETRY+1))
        if [ $RETRY -ge $MAX_RETRIES ]; then
            echo "❌ Worker $i failed to start!"
            cleanup
            exit 1
        fi
        echo "   Waiting for worker $i... ($RETRY/$MAX_RETRIES)"
        sleep 2
    done
    echo "   ✅ Worker $i is ready"
done

echo ""
echo "✅ All SGLang servers are ready!"
echo ""

# Start Router
echo "🌐 Starting Batch RL Router on port $ROUTER_PORT..."
python -m batch_rl.router \
    --sglang-urls "$SGLANG_URLS" \
    --port $ROUTER_PORT \
    --host 0.0.0.0 \
    2>&1 | tee "logs/router.log" &

ROUTER_PID=$!

# Wait for router
echo "⏳ Waiting for Router to be ready..."
sleep 2
MAX_RETRIES=10
RETRY=0

while ! curl -s "http://localhost:$ROUTER_PORT/v1/models" > /dev/null 2>&1; do
    RETRY=$((RETRY+1))
    if [ $RETRY -ge $MAX_RETRIES ]; then
        echo "❌ Router failed to start!"
        cleanup
        exit 1
    fi
    echo "   Waiting for router... ($RETRY/$MAX_RETRIES)"
    sleep 1
done

echo ""
echo "✅ Router is ready!"
echo ""

# Print status
echo "===================================="
echo "🎉 Batch RL Infrastructure Ready!"
echo "===================================="
echo ""
echo "Router Endpoint: http://localhost:$ROUTER_PORT/v1"
echo "Admin Stats:     http://localhost:$ROUTER_PORT/admin/stats"
echo "Export API:      POST http://localhost:$ROUTER_PORT/admin/export"
echo ""
echo "Example usage:"
echo "   export OPENAI_BASE_URL=http://localhost:$ROUTER_PORT/v1"
echo "   export OPENAI_API_KEY=dummy"
echo "   export AGENT_SESSION_ID=agent_001"
echo "   python examples/tool_agent.py"
echo ""
echo "Run batch:"
echo "   python examples/batch_run.py --num-agents 10"
echo ""
echo "Press Ctrl+C to stop all servers"
echo ""

# Wait for interrupt
wait
