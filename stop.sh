#!/bin/bash
# 一键停止所有 areal-example 服务

if [ -f .pids ]; then
    echo "🛑 停止 areal-example 服务..."
    
    # 读取所有 PID
    pids=$(cat .pids)
    
    for pid in $pids; do
        if kill -0 $pid 2>/dev/null; then
            kill $pid 2>/dev/null
            echo "  ✅ 停止 PID $pid"
        fi
    done
    
    rm -f .pids .num_engines
    
    # 额外清理可能残留的进程
    pkill -f "mock_engine.py" 2>/dev/null || true
    pkill -f "rollout_server.py" 2>/dev/null || true
    pkill -f "gateway.py" 2>/dev/null || true
    
    echo ""
    echo "🎉 所有服务已停止"
else
    echo "⚠️  未找到运行中的服务 (.pids 文件不存在)"
    echo "尝试强制清理..."
    pkill -f "mock_engine.py" 2>/dev/null || true
    pkill -f "rollout_server.py" 2>/dev/null || true
    pkill -f "gateway.py" 2>/dev/null || true
    echo "✅ 已清理"
fi
