# Batch RL Router

为黑盒 Agent 提供透明的轨迹收集服务，支持批量强化学习训练。

## 架构

```
黑盒 Agent ──HTTP/OpenAI API──► Router + Collector ──► SGLang 1-N
     ↑                              │
     └──────────────────────────────┘
            (透明拦截，Agent 无感知)
```

## 快速开始

### 1. 启动基础设施

```bash
# 启动 Router + 4 个 SGLang workers
NUM_WORKERS=4 MODEL_PATH="Qwen/Qwen2.5-0.5B-Instruct" ./scripts/start_batch.sh
```

### 2. 运行单个 Agent

```bash
export OPENAI_BASE_URL=http://localhost:8080/v1
export OPENAI_API_KEY=dummy
export AGENT_SESSION_ID=agent_001

python examples/tool_agent.py
```

### 3. 批量运行 Agents

```bash
python examples/batch_run.py \
    --num-agents 10 \
    --max-concurrent 4 \
    --output-dir ./trajectories
```

## 组件

### Router (`batch_rl/router.py`)

- 负载均衡到多个 SGLang
- Sticky Session (同 session_id 固定到同一 worker)
- 透明收集所有交互轨迹
- 提供 Admin API 导出数据

### Tool Agent (`examples/tool_agent.py`)

带工具调用的黑盒 Agent 示例：
- `calculator`: 计算数学表达式
- `get_weather`: 获取天气
- `search_knowledge`: 搜索知识

**完全使用标准 OpenAI SDK，对 Router 无感知**

### Batch Runner (`examples/batch_run.py`)

批量运行 Agents：
- 并发控制
- 自动分配 session_id
- 统一导出轨迹

## API

### OpenAI Compatible

```bash
curl http://localhost:8080/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "X-Session-ID: agent_001" \
  -d '{
    "model": "default",
    "messages": [{"role": "user", "content": "Hello"}]
  }'
```

### Admin API

```bash
# 获取统计
curl http://localhost:8080/admin/stats

# 导出轨迹
curl -X POST http://localhost:8080/admin/export \
  -d "output_dir=./trajectories"

# 查看指定 session
curl http://localhost:8080/admin/trajectory/agent_001
```

## 轨迹格式

```json
{
  "session_id": "agent_001",
  "metadata": {...},
  "interactions": [
    {
      "turn": 0,
      "timestamp": 1234567890.123,
      "completion_id": "chatcmpl-xxx",
      "model": "default",
      "messages": [...],
      "response_content": "...",
      "tool_calls": [...],
      "usage": {...}
    }
  ],
  "total_turns": 5
}
```

## 停止服务

```bash
./scripts/stop_batch.sh
```
