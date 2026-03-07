# areal-example

一个简化版的 AReaL 推理流程实现，用于学习和验证推理链路。

## 架构

```
用户请求 (OpenAI SDK)
    ↓
gateway.py:8000 (Proxy Gateway)
    ↓ 路由
rollout_server.py:8001 (Rollout Server)
    ↓ 调用
client.py (ArealOpenAI + RemoteInfEngine)
    ↓ HTTP (轮询选择 Engine)
mock_engine.py:9000,9001,9002... (多 Mock 推理引擎)
    ↓ 返回随机 token + logprob
（逆向返回，最终打印 token/logprob）
```

## 多 Engine 支持

本实现支持启动 **N 个 Mock 推理引擎**，RemoteInfEngine 会自动轮询负载均衡：

```python
# 单个 Engine
engine = RemoteInfEngine(base_urls=["http://localhost:9000"])

# 多个 Engine（自动轮询）
engine = RemoteInfEngine(base_urls=[
    "http://localhost:9000",
    "http://localhost:9001",
    "http://localhost:9002",
])
```

## 组件说明

| 文件 | 对应 AReaL | 职责 |
|------|-----------|------|
| `mock_engine.py` | `areal/engine/sglang_remote.py` | Mock 推理引擎，支持多实例 |
| `client.py` | `areal/experimental/openai/client.py` | OpenAI SDK 封装，支持多 Engine 负载均衡 |
| `rollout_server.py` | `areal/experimental/openai/proxy/proxy_rollout_server.py` | OpenAI HTTP 端点，管理会话 |
| `gateway.py` | `areal/experimental/openai/proxy/proxy_gateway.py` | 统一入口，路由到后端 |
| `test_request.py` | - | 单条请求测试 |
| `test_batch_rollout.py` | - | Batch Rollout 测试 |
| `test_multi_engine.py` | - | 多 Engine 负载均衡测试 |

## 运行

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动服务

**方式 1: 单 Engine（简单测试）**

```bash
# 终端 1
python mock_engine.py --port 9000 --name engine-0

# 终端 2
python rollout_server.py

# 终端 3
python gateway.py
```

**方式 2: 多 Engine（推荐）**

```bash
# 启动 3 个 Engine（端口 9000, 9001, 9002）
python start_engines.py -n 3 --check

# 另开终端启动 Rollout Server 和 Gateway
python rollout_server.py
python gateway.py
```

### 3. 运行测试

**基础测试：**
```bash
python test_request.py
```

**Batch Rollout 测试（模拟 RL 训练）：**
```bash
python test_batch_rollout.py
```

**多 Engine 负载均衡测试：**
```bash
# 先确保启动了多个 engine
python start_engines.py -n 3

# 另开终端运行测试
python test_multi_engine.py
```

## 输出示例

### 多 Engine 启动

```bash
$ python start_engines.py -n 3 --check

🚀 Starting 3 Mock Engines...
   Base port: 9000

  ✅ mock-engine-0 started on port 9000 (PID: 12345)
  ✅ mock-engine-1 started on port 9001 (PID: 12346)
  ✅ mock-engine-2 started on port 9002 (PID: 12347)

📊 Engine Addresses:
   http://localhost:9000
   http://localhost:9001
   http://localhost:9002

📋 Health Check Results:
   ✅ mock-engine-0 (port 9000): {'status': 'ok', 'engine': 'mock-engine-0'}
   ✅ mock-engine-1 (port 9001): {'status': 'ok', 'engine': 'mock-engine-1'}
   ✅ mock-engine-2 (port 9002): {'status': 'ok', 'engine': 'mock-engine-2'}
```

### 多 Engine 测试

```bash
$ python test_multi_engine.py

⚖️  测试负载均衡（Round-Robin）

🔗 Connected to 3 engines:
   http://localhost:9000
   http://localhost:9001
   http://localhost:9002

🚀 Sending 6 requests...
   Request 0: chatcmpl-00000001 - 15 tokens
   Request 1: chatcmpl-00000002 - 12 tokens
   Request 2: chatcmpl-00000003 - 18 tokens
   ...

✅ All 6 requests completed
```

## 与 AReaL 的差异

| 特性 | areal-example | 真实 AReaL |
|------|-----------|-----------|
| 推理引擎 | Mock（随机返回） | 真实 SGLang/vLLM |
| Engine 数量 | 支持 N 个（进程隔离） | 支持 N 个（分布式） |
| 负载均衡 | 简单轮询 | 支持多种策略 |
| Tokenizer | 简单映射 | HuggingFace Tokenizer |
| 会话存储 | 内存字典 | Redis/数据库 |
| 故障转移 | ❌ 无 | ✅ 健康检查+自动剔除 |
| 权重更新 | ❌ 无 | ✅ 热更新 |

## 学习要点

1. **分层架构**：Gateway → Rollout → Client → Engine 的分层设计
2. **多 Engine 负载均衡**：轮询算法将请求分发到多个后端
3. **协议转换**：OpenAI API ↔ 内部 ModelRequest ↔ 引擎特定格式
4. **Token 追踪**：通过 InteractionCache 记录完整的 token 和 logprob
5. **并发处理**：asyncio 实现高并发请求处理

## 文件结构

```
areal-example/
├── mock_engine.py          # Mock 推理引擎（支持多实例）
├── start_engines.py        # 启动多个 engine 的脚本
├── client.py               # ArealOpenAI + RemoteInfEngine（支持多 Engine）
├── rollout_server.py       # Proxy Rollout Server
├── gateway.py              # Proxy Gateway
├── test_request.py         # 单条请求测试
├── test_batch_rollout.py   # Batch Rollout 测试
├── test_multi_engine.py    # 多 Engine 测试
├── requirements.txt        # 依赖
├── start.sh / stop.sh      # 启停脚本
└── README.md               # 文档
```
