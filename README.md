# areal-example

> **⚠️ 注意：本项目由 AI 生成（Claude Code），用于学习和演示目的。**

AReaL 推理流程的简化实现，演示 OpenAI 兼容 API 如何通过分层架构路由到多个后端推理引擎，并获取 token 级别的生成数据（token ID + logprob）。

## 🎯 项目目的

这个项目帮助你理解：

1. **AReaL 的推理架构**：Gateway → Rollout Server → Client → Engine 的分层设计
2. **多 Engine 负载均衡**：请求如何在多个推理引擎间分发
3. **OpenAI API 兼容**：如何将内部引擎伪装为标准 OpenAI 服务
4. **Token 级数据追踪**：如何获取生成过程中每个 token 的 ID 和 logprob

## 🏗️ 架构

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

## 🚀 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 一键启动（3 个 engine + rollout + gateway）
./start.sh

# 3. 运行测试
python test_request.py        # 基础请求测试
python test_batch_rollout.py  # Batch Rollout 测试
python test_multi_engine.py   # 多 Engine 负载均衡测试

# 4. 停止服务
./stop.sh
```

详细测试流程请查看 [TESTING.md](TESTING.md)。

## 📦 组件说明

| 文件 | 对应 AReaL | 职责 |
|------|-----------|------|
| `mock_engine.py` | `areal/engine/sglang_remote.py` | Mock 推理引擎，支持多实例 |
| `client.py` | `areal/experimental/openai/client.py` | OpenAI SDK 封装，支持多 Engine 负载均衡 |
| `rollout_server.py` | `areal/experimental/openai/proxy/proxy_rollout_server.py` | OpenAI HTTP 端点，管理会话 |
| `gateway.py` | `areal/experimental/openai/proxy/proxy_gateway.py` | 统一入口，路由到后端 |
| `test_request.py` | - | 单条请求测试 |
| `test_batch_rollout.py` | - | Batch Rollout 测试（模拟 RL 训练） |
| `test_multi_engine.py` | - | 多 Engine 负载均衡测试 |

## ⚙️ 多 Engine 支持

```python
# 单个 Engine
engine = RemoteInfEngine(base_urls=["http://localhost:9000"])

# 多个 Engine（自动轮询负载均衡）
engine = RemoteInfEngine(base_urls=[
    "http://localhost:9000",
    "http://localhost:9001",
    "http://localhost:9002",
])
```

## 🔬 与真实 AReaL 的差异

| 特性 | areal-example | 真实 AReaL |
|------|---------------|-----------|
| 推理引擎 | Mock（随机返回 token） | 真实 SGLang/vLLM |
| Engine 启动 | 本地进程 | 分布式部署 |
| Tokenizer | 简单映射 | HuggingFace Tokenizer |
| 权重更新 | ❌ 无 | ✅ 热更新 |
| 训练功能 | ❌ 无（仅推理） | ✅ 完整 RL 训练 |

## 📚 学习要点

1. **分层架构**：每一层职责分离，便于扩展和维护
2. **协议转换**：OpenAI API ↔ 内部 ModelRequest ↔ 引擎特定格式
3. **负载均衡**：简单轮询将请求分发到多个后端
4. **Token 追踪**：`InteractionCache` 记录完整的生成数据
5. **并发处理**：asyncio 实现高并发请求处理

## 📂 文件结构

```
areal-example/
├── mock_engine.py          # Mock 推理引擎
├── client.py               # ArealOpenAI Client
├── rollout_server.py       # Rollout Server
├── gateway.py              # Gateway
├── test_request.py         # 基础测试
├── test_batch_rollout.py   # Batch 测试
├── test_multi_engine.py    # 多 Engine 测试
├── start.sh / stop.sh      # 启停脚本
├── requirements.txt        # 依赖
├── README.md               # 本文档
└── TESTING.md              # 详细测试指南
```

## 📝 生成声明

**本项目完全由 AI（Claude Code）生成**，代码结构和实现参考了 [AReaL](https://github.com/inclusionAI/AReaL) 项目，但进行了大幅简化以用于学习和演示。

- 生成时间：2025 年 3 月
- 生成工具：Claude Code (Anthropic)
- 用途：学习 AReaL 推理架构

## 🔗 相关链接

- [AReaL 官方仓库](https://github.com/inclusionAI/AReaL)
- [AReaL 文档](https://inclusionai.github.io/AReaL/)

## 📄 License

MIT License - 自由使用和修改
