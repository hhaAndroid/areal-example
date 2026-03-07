"""
Proxy Gateway - 模仿 AReaL 的 Proxy Gateway
提供统一的 OpenAI API 入口，路由到后端 Rollout Servers
"""
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
import aiohttp
import uvicorn
import os

app = FastAPI(title="Proxy Gateway")

# 配置
ADMIN_API_KEY = os.getenv("ADMIN_API_KEY", "admin-secret-key")
ROLLOUT_SERVERS = ["http://localhost:8001"]  # 后端 Rollout Server 列表

# 路由表: API Key -> Worker
_routes = {}
_round_robin_idx = 0


async def _forward_to_worker(worker_addr: str, path: str, body: bytes, headers: dict) -> dict:
    """转发请求到 Rollout Worker"""
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{worker_addr}/{path}",
            data=body,
            headers={k: v for k, v in headers.items() if k.lower() in ("authorization", "content-type")}
        ) as resp:
            return await resp.json()


def _extract_bearer_token(request: Request) -> str:
    """提取 Bearer token"""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return ""


@app.get("/health")
async def health():
    """健康检查"""
    return {
        "status": "ok",
        "workers": len(ROLLOUT_SERVERS),
        "active_sessions": len(_routes)
    }


@app.post("/rl/start_session")
async def start_session(request: Request):
    """
    创建新会话，分配给后端 Worker
    模仿 AReaL 的 /rl/start_session
    """
    global _round_robin_idx
    
    # 验证 admin key
    token = _extract_bearer_token(request)
    if token != ADMIN_API_KEY:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    # 轮询选择 worker
    worker_idx = _round_robin_idx % len(ROLLOUT_SERVERS)
    _round_robin_idx += 1
    worker_addr = ROLLOUT_SERVERS[worker_idx]
    
    # 转发到 worker 创建 session
    body = await request.body()
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{worker_addr}/rl/start_session",
            data=body,
            headers={"Authorization": f"Bearer {ADMIN_API_KEY}", "Content-Type": "application/json"}
        ) as resp:
            result = await resp.json()
            
            # 记录路由
            session_id = result["session_id"]
            api_key = result["api_key"]
            _routes[api_key] = {
                "worker_addr": worker_addr,
                "session_id": session_id
            }
            
            return result


@app.post("/chat/completions")
async def chat_completions(request: Request):
    """
    OpenAI 兼容的 chat completions
    根据 API Key 路由到对应 Worker
    """
    token = _extract_bearer_token(request)
    if token not in _routes:
        raise HTTPException(status_code=401, detail="Invalid session key")
    
    route = _routes[token]
    worker_addr = route["worker_addr"]
    
    # 转发请求
    body = await request.body()
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{worker_addr}/chat/completions",
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }
        ) as resp:
            result = await resp.json()
            return result


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
