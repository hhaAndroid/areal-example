"""
Proxy Rollout Server - 模仿 AReaL 的 Proxy Rollout Server
提供 OpenAI 兼容的 HTTP 端点，内部调用 ArealOpenAI Client
"""
from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional
import uvicorn
import os

from client import ArealOpenAI, RemoteInfEngine

app = FastAPI(title="Proxy Rollout Server")

# 全局状态（简化版，实际用数据库或 Redis）
_sessions = {}
_api_key_to_session = {}
_session_counter = 0

# 从环境读取或生成 admin key
ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "admin-secret-key")


class ChatCompletionRequest(BaseModel):
    model: str = "default"
    messages: List[dict]
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 512


class StartSessionRequest(BaseModel):
    """开始新会话请求"""
    task_id: str = "default-task"


def _extract_bearer_token(request: Request) -> str:
    """从 Authorization header 提取 token"""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


def _require_session_key(request: Request) -> str:
    """验证 session API key"""
    token = _extract_bearer_token(request)
    if token not in _api_key_to_session:
        raise HTTPException(status_code=401, detail="Invalid session key")
    return _api_key_to_session[token]


@app.post("/rl/start_session")
async def start_session(
    request: StartSessionRequest,
    raw_request: Request
):
    """
    开始新会话，返回 session_id 和 api_key
    模仿 AReaL 的 /rl/start_session
    """
    global _session_counter
    
    # 验证 admin key
    token = _extract_bearer_token(raw_request)
    if token != ADMIN_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid admin key")
    
    _session_counter += 1
    session_id = f"{request.task_id}-{_session_counter}"
    api_key = f"sess-{os.urandom(16).hex()}"
    
    # 创建 session
    _sessions[session_id] = {
        "api_key": api_key,
        "completions": []
    }
    _api_key_to_session[api_key] = session_id
    
    return {
        "session_id": session_id,
        "api_key": api_key
    }


@app.post("/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    session_id: str = Depends(_require_session_key)
):
    """
    OpenAI 兼容的 chat completions 端点
    模仿 AReaL 的 /chat/completions
    """
    # 创建 ArealOpenAI 客户端
    client = ArealOpenAI()
    
    # 调用生成
    response = await client.chat_completions_create(
        model=request.model,
        messages=request.messages,
        temperature=request.temperature,
        max_tokens=request.max_tokens
    )
    
    # 记录到 session
    _sessions[session_id]["completions"].append(response["id"])
    
    # 将 token 详情附加到响应（方便验证）
    token_details = client.get_token_logprobs(response["id"])
    response["_token_details"] = token_details  # 内部字段，方便调试
    
    return response


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "sessions": len(_sessions),
        "active_keys": len(_api_key_to_session)
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
