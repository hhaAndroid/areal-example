# areal-example 测试指南

本文档介绍如何在本地运行 areal-example 的完整测试流程。

## 📋 前置条件

- Python 3.8+
- 已安装依赖：`pip install -r requirements.txt`
- 端口 8000, 8001, 9000-9002 未被占用

## 🚀 快速开始（一键测试）

```bash
# 1. 进入目录
cd areal-example

# 2. 启动所有服务（3 个 engine + rollout + gateway）
./start.sh

# 2. 运行全部测试
python test_request.py
python test_batch_rollout.py
python test_multi_engine.py

# 3. 停止服务
./stop.sh
```

---

## 🔧 详细测试流程

### 步骤 1: 启动服务

```bash
./start.sh
```

**预期输出：**
```
🚀 areal-example 一键启动
========================

🔧 启动 3 个 Mock Engine...
  🟢 engine-0 on port 9000 (PID: 30998)
  🟢 engine-1 on port 9001 (PID: 30999)
  🟢 engine-2 on port 9002 (PID: 31000)

🔧 启动 Rollout Server...
  🟢 Rollout Server on port 8001 (PID: 31007)

🔧 启动 Gateway...
  🟢 Gateway on port 8000 (PID: 31010)

🎉 所有服务已启动!
```

**验证服务状态：**
```bash
curl http://localhost:8000/health    # Gateway
curl http://localhost:8001/health    # Rollout Server
curl http://localhost:9000/health    # Engine 0
curl http://localhost:9001/health    # Engine 1
curl http://localhost:9002/health    # Engine 2
```

---

### 步骤 2: 运行测试脚本

#### 测试 1: 基础请求测试 (`test_request.py`)

**目的**：验证最基本的 Client → Engine 链路

```bash
python test_request.py
```

**预期输出：**
```
🚀 areal-example 测试脚本

============================================================
测试 1: 直接使用 ArealOpenAI Client
============================================================

✅ Response ID: chatcmpl-00000001
✅ Content: <token_30389> <token_9339> ...
✅ Usage: {'prompt_tokens': 6, 'completion_tokens': 13, 'total_tokens': 19}

📊 Token Details:
   Prompt tokens: 6
   Completion tokens: 13

📊 First 5 tokens:
   Position 0: token_id=30389, logprob=-2.1346, prob=0.1183
   Position 1: token_id=9339, logprob=-0.1077, prob=0.8979
   ...

============================================================
测试 2: 完整流程（Gateway -> Rollout Server -> Client -> Mock Engine）
============================================================

[1/3] 创建会话...
✅ Session created: test-task-1

[2/3] 发送 chat completion...
✅ Completion ID: chatcmpl-00000001

[3/3] Token 详情:
   [ 0] token_id=28462, logprob= -2.3328, prob=0.0970
   [ 1] token_id=10167, logprob= -2.7174, prob=0.0660
   ...

============================================================
✅ 所有测试通过!
============================================================
```

**验证要点**：
- ✅ 能获取 `token_id`
- ✅ 能获取 `logprob`
- ✅ 能计算 `prob` (e^logprob)
- ✅ Gateway 会话管理正常

---

#### 测试 2: Batch Rollout 测试 (`test_batch_rollout.py`)

**目的**：模拟 RL 训练的 batch rollout 流程

```bash
python test_batch_rollout.py
```

**预期输出：**
```
🎮 模拟 RL 训练循环

============================================================
📍 Step 1/3
============================================================

[1/3] Data Loading
  📄 Sample prompts:
    [0] Solve this math problem: What is 4 + 5?...

[2/3] Batch Rollout
  📦 Created session: batch-1772873694-2
  📦 Batch size: 8
  🚀 Launching 8 parallel rollouts...
  ✅ Completed: 8/8 in 0.03s

[3/3] Compute Rewards
  🎯 Mean reward: 0.7533
  🎯 Max reward: 0.9938
  🎯 Min reward: 0.1784

[Bonus] Token Statistics
  📝 Total completion tokens: 102
  📝 Avg completion per sample: 12.8

============================================================
⚡ 性能测试：顺序 vs 并发 Rollout
============================================================

[顺序执行]  Time: 0.04s
[并发执行]  Time: 0.02s
🚀 并发加速比: 1.88x
```

**验证要点**：
- ✅ 能并发执行 8 个 rollout
- ✅ 每个 rollout 返回 token 详情
- ✅ 并发比顺序快（加速比 > 1）

---

#### 测试 3: 多 Engine 测试 (`test_multi_engine.py`)

**目的**：验证多 Engine 负载均衡

```bash
python test_multi_engine.py
```

**预期输出：**
```
🧪 Multi-Engine Test Suite

============================================================
⚖️  测试负载均衡（Round-Robin）
============================================================

🔗 RemoteInfEngine initialized with 3 engines:
   ['http://localhost:9000', 'http://localhost:9001', 'http://localhost:9002']

🚀 Sending 6 requests...
   Request 0: chatcmpl-00000001 - 18 tokens
   Request 1: chatcmpl-00000002 - 15 tokens
   ...

✅ All 6 requests completed

============================================================
🔍 测试直接访问每个 Engine
============================================================

🔗 Testing http://localhost:9000
   Health: {'status': 'ok', 'engine': 'engine-0'}
   Engine ID: engine-0

🔗 Testing http://localhost:9001
   Health: {'status': 'ok', 'engine': 'engine-1'}
   Engine ID: engine-1

🔗 Testing http://localhost:9002
   Health: {'status': 'ok', 'engine': 'engine-2'}
   Engine ID: engine-2

============================================================
🚀 并发多 Engine 压力测试
============================================================

🎯 Launching 12 concurrent requests across 3 engines...
✅ Completed in 0.01s
   Total: 12 requests
   Total tokens: 165
```

**验证要点**：
- ✅ 3 个 engine 全部健康
- ✅ 请求被分发到不同 engine
- ✅ 12 个并发请求快速完成

---

## 🛠️ 自定义配置

### 修改 Engine 数量

```bash
# 启动 5 个 engine
NUM_ENGINES=5 ./start.sh

# 启动 1 个 engine（最小配置）
NUM_ENGINES=1 ./start.sh
```

### 修改端口

```bash
# 修改环境变量后启动
export BASE_PORT=9100        # Engine 起始端口
export ROLLOUT_PORT=8101     # Rollout Server 端口
export GATEWAY_PORT=8100     # Gateway 端口

./start.sh
```

---

## 🔍 故障排查

### 问题 1: 端口被占用

**症状：**
```
❌ engine-0 (port 9000) 启动失败
```

**解决：**
```bash
# 查看占用端口的进程
lsof -i :9000

# 杀死占用进程
kill -9 <PID>

# 或使用不同端口
NUM_ENGINES=3 BASE_PORT=9100 ./start.sh
```

### 问题 2: 依赖缺失

**症状：**
```
❌ 缺少依赖，请先运行: pip install -r requirements.txt
```

**解决：**
```bash
pip install fastapi uvicorn aiohttp
```

### 问题 3: 测试连接失败

**症状：**
```
❌ 测试失败: Cannot connect to host localhost:9000
```

**排查步骤：**
```bash
# 1. 检查服务是否运行
./stop.sh && ./start.sh

# 2. 手动测试连通性
curl http://localhost:9000/health
curl http://localhost:8000/health

# 3. 查看日志
tail -f logs/engine-0.log
tail -f logs/gateway.log
```

### 问题 4: 进程残留

**症状：**
旧进程未完全停止，导致端口冲突

**解决：**
```bash
# 强制清理所有相关进程
./stop.sh
pkill -f "mock_engine.py"
pkill -f "rollout_server.py"
pkill -f "gateway.py"
```

---

## 📊 性能基准

在标准笔记本（8核 CPU）上的参考性能：

| 测试项目 | 指标 | 参考值 |
|---------|------|--------|
| 单请求延迟 | Client → Engine | ~10-20ms |
| 完整链路 | Gateway → Engine | ~20-30ms |
| Batch 8 | 并发 rollout | ~30-50ms |
| Batch 12 | 并发 rollout | ~40-60ms |
| 并发加速比 | vs 顺序执行 | 1.5x - 2x |

---

## 🧪 手动测试 API

如果不想运行测试脚本，可以手动 curl：

```bash
# 1. 创建会话
curl -X POST http://localhost:8000/rl/start_session \
  -H "Authorization: Bearer admin-secret-key" \
  -H "Content-Type: application/json" \
  -d '{"task_id": "manual-test"}'

# 返回: {"session_id": "xxx", "api_key": "sess-yyy"}

# 2. 发送请求（使用返回的 api_key）
curl -X POST http://localhost:8000/chat/completions \
  -H "Authorization: Bearer sess-yyy" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "default",
    "messages": [{"role": "user", "content": "Hello"}],
    "max_tokens": 50
  }'
```

---

## 📝 日志说明

所有服务日志保存在 `logs/` 目录：

```bash
logs/
├── engine-0.log      # Mock Engine 0
├── engine-1.log      # Mock Engine 1
├── engine-2.log      # Mock Engine 2
├── rollout_server.log # Rollout Server
└── gateway.log       # Gateway
```

查看实时日志：
```bash
tail -f logs/*.log
```

---

## ✅ 测试清单

完成所有测试后，确认以下功能正常：

- [ ] `./start.sh` 成功启动所有服务
- [ ] `test_request.py` 显示 token 和 logprob
- [ ] `test_batch_rollout.py` 完成 3 个 step
- [ ] `test_multi_engine.py` 显示 3 个 engine 健康
- [ ] `./stop.sh` 成功停止所有服务

---

## 🎯 下一步

测试通过后，你可以：

1. **修改 Mock Engine**：在 `mock_engine.py` 中自定义返回逻辑
2. **添加新测试**：参考现有测试脚本，创建自己的测试用例
3. **连接真实模型**：替换 Mock Engine 为真实推理服务

---

**遇到问题？** 检查日志文件 `logs/*.log` 获取详细错误信息。
