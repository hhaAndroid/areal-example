# Mini-AReaL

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
    ↓ HTTP
mock_engine.py:9000 (Mock 推理引擎)
    ↓ 返回随机 token + logprob
（逆向返回，最终打印 token/logprob）
```

## 组件说明

| 文件 | 对应 AReaL | 职责 |
|------|-----------|------|
| `mock_engine.py` | SGLang/vLLM | Mock 推理引擎，返回随机 token/logprob |
| `client.py` | `ArealOpenAI` + `RemoteInfEngine` | OpenAI SDK 封装，调用引擎，缓存 token 数据 |
| `rollout_server.py` | `ProxyRolloutServer` | OpenAI HTTP 端点，管理会话 |
| `gateway.py` | `ProxyGateway` | 统一入口，路由到后端 |
| `test_request.py` | - | 测试脚本 |

## 运行

### 1. 安装依赖

```bash
pip install fastapi uvicorn aiohttp
```

### 2. 启动服务（需要 3 个终端）

终端 1 - Mock 推理引擎：
```bash
python mock_engine.py
```

终端 2 - Rollout Server：
```bash
python rollout_server.py
```

终端 3 - Gateway：
```bash
python gateway.py
```

### 3. 运行测试

```bash
python test_request.py
```

## 输出示例

```
🚀 Mini-AReaL 测试脚本

============================================================
测试 1: 直接使用 ArealOpenAI Client
============================================================

✅ Response ID: chatcmpl-00000001
✅ Content: hello world what is the answer
✅ Usage: {'prompt_tokens': 7, 'completion_tokens': 12, 'total_tokens': 19}

📊 Token Details:
   Prompt tokens: 7
   Completion tokens: 12

📊 First 5 tokens:
   Position 0: token_id=15234, logprob=-1.2345, prob=0.2912
   Position 1: token_id=28901, logprob=-0.8765, prob=0.4163
   ...
```

## 与 AReaL 的差异

| 特性 | Mini-AReaL | 真实 AReaL |
|------|-----------|-----------|
| 推理引擎 | Mock（随机返回） | 真实 SGLang/vLLM |
| Tokenizer | 简单映射 | HuggingFace Tokenizer |
| 会话存储 | 内存字典 | Redis/数据库 |
| 多 Worker | 单实例 | 多进程分布式 |
| 训练功能 | ❌ 无 | ✅ 完整 RL 训练 |
| 权重更新 | ❌ 无 | ✅ 热更新 |

## 学习要点

1. **分层架构**：Gateway → Rollout → Client → Engine 的分层设计
2. **协议转换**：OpenAI API ↔ 内部 ModelRequest ↔ 引擎特定格式
3. **Token 追踪**：通过 InteractionCache 记录完整的 token 和 logprob
4. **路由机制**：API Key 路由到不同 Worker
5. **会话管理**：start_session → chat → end_session 生命周期
