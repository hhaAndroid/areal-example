#!/bin/bash
# 停止所有服务

if [ -f .pids ]; then
    echo "🛑 停止 Mini-AReaL 服务..."
    for pid in $(cat .pids); do
        kill $pid 2>/dev/null && echo "  停止 PID $pid"
    done
    rm .pids
    echo "✅ 所有服务已停止"
else
    echo "⚠️  未找到运行中的服务"
fi
