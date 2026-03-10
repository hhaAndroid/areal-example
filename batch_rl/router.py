"""
Batch RL Router - 透明收集黑盒 Agent 的轨迹
参考 AReaL 设计，支持多 SGLang 负载均衡
"""
import asyncio
import json
import time
from typing import Dict, List, Optional
from itertools import cycle
from dataclasses import dataclass, field, asdict
from datetime import datetime

import httpx
from fastapi import FastAPI, Request, Header, HTTPException
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn


@dataclass
class Interaction:
    """单次交互记录"""
    timestamp: float
    completion_id: str
    model: str
    messages: List[dict]
    temperature: Optional[float]
    max_tokens: Optional[int]
    
    # Response
    response_content: str
    response_role: str = "assistant"
    finish_reason: str = "stop"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    
    # Tool calls (if any)
    tool_calls: Optional[List[dict]] = field(default=None)


class TrajectoryCollector:
    """
    轨迹收集器 - 透明收集所有 Agent 交互
    每个 session_id 对应一个独立的轨迹
    """
    def __init__(self):
        self.trajectories: Dict[str, List[Interaction]] = {}
        self.session_metadata: Dict[str, dict] = {}
    
    def start_session(self, session_id: str, metadata: Optional[dict] = None):
        """开始一个新的 session"""
        if session_id not in self.trajectories:
            self.trajectories[session_id] = []
            self.session_metadata[session_id] = metadata or {
                "start_time": time.time(),
                "start_time_iso": datetime.now().isoformat(),
            }
    
    def record_interaction(self, session_id: str, interaction: Interaction):
        """记录一次交互"""
        if session_id not in self.trajectories:
            self.start_session(session_id)
        self.trajectories[session_id].append(interaction)
    
    def get_trajectory(self, session_id: str) -> List[Interaction]:
        """获取指定 session 的轨迹"""
        return self.trajectories.get(session_id, [])
    
    def export_session(self, session_id: str, output_path: str):
        """导出单个 session 到文件"""
        if session_id not in self.trajectories:
            return False
        
        data = {
            "session_id": session_id,
            "metadata": self.session_metadata.get(session_id, {}),
            "interactions": [
                {
                    "turn": i,
                    **asdict(inter)
                }
                for i, inter in enumerate(self.trajectories[session_id])
            ],
            "total_turns": len(self.trajectories[session_id]),
        }
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    
    def export_all(self, output_dir: str, format: str = "json") -> List[str]:
        """
        导出所有轨迹
        Returns: 导出的文件路径列表
        """
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        exported_files = []
        for session_id in self.trajectories:
            if format == "json":
                filepath = f"{output_dir}/{session_id}.json"
                self.export_session(session_id, filepath)
                exported_files.append(filepath)
            elif format == "jsonl":
                filepath = f"{output_dir}/{session_id}.jsonl"
                with open(filepath, 'w') as f:
                    for inter in self.trajectories[session_id]:
                        f.write(json.dumps(asdict(inter), ensure_ascii=False) + '\n')
                exported_files.append(filepath)
        
        return exported_files
    
    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "total_sessions": len(self.trajectories),
            "total_interactions": sum(len(v) for v in self.trajectories.values()),
            "sessions": {
                sid: {
                    "interactions": len(inters),
                    "metadata": self.session_metadata.get(sid, {})
                }
                for sid, inters in self.trajectories.items()
            }
        }


class BatchRLRouter:
    """
    Batch RL Router
    - 负载均衡到多个 SGLang
    - Sticky Session (同 session_id 固定到同一 worker)
    - 透明收集所有交互轨迹
    """
    def __init__(self, sglang_urls: List[str]):
        self.worker_urls = sglang_urls
        self.worker_cycle = cycle(sglang_urls)
        
        # session_id -> worker_url
        self.session_routes: Dict[str, str] = {}
        
        # 轨迹收集器
        self.collector = TrajectoryCollector()
        
        print(f"🔧 BatchRLRouter initialized with {len(sglang_urls)} workers:")
        for url in sglang_urls:
            print(f"   - {url}")
    
    def get_worker_for_session(self, session_id: str) -> str:
        """获取 session 对应的 worker，sticky routing"""
        if session_id not in self.session_routes:
            self.session_routes[session_id] = next(self.worker_cycle)
            print(f"🎯 Session '{session_id}' -> {self.session_routes[session_id]}")
        return self.session_routes[session_id]
    
    async def forward_request(
        self, 
        worker_url: str, 
        request_body: dict,
        stream: bool = False
    ) -> httpx.Response:
        """转发请求到 SGLang"""
        async with httpx.AsyncClient(timeout=300.0) as client:
            response = await client.post(
                f"{worker_url}/v1/chat/completions",
                json=request_body
            )
            return response
    
    def _extract_interaction(self, session_id: str, request: dict, response: dict) -> Interaction:
        """从请求和响应中提取交互信息"""
        choice = response.get("choices", [{}])[0]
        message = choice.get("message", {})
        usage = response.get("usage", {})
        
        return Interaction(
            timestamp=time.time(),
            completion_id=response.get("id", ""),
            model=request.get("model", "unknown"),
            messages=request.get("messages", []),
            temperature=request.get("temperature"),
            max_tokens=request.get("max_tokens"),
            response_content=message.get("content", ""),
            response_role=message.get("role", "assistant"),
            finish_reason=choice.get("finish_reason", "stop"),
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
            total_tokens=usage.get("total_tokens", 0),
            tool_calls=message.get("tool_calls"),
        )
    
    async def handle_chat_completion(
        self, 
        request: Request,
        x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
    ) -> JSONResponse:
        """处理 chat.completions 请求"""
        # 获取 session_id
        session_id = x_session_id or "default"
        
        # 解析请求体
        body = await request.json()
        
        # 获取 sticky worker
        worker_url = self.get_worker_for_session(session_id)
        
        # 转发到 SGLang
        try:
            response = await self.forward_request(worker_url, body)
            response_data = response.json()
            
            # === 透明收集轨迹 ===
            interaction = self._extract_interaction(session_id, body, response_data)
            self.collector.record_interaction(session_id, interaction)
            
            return JSONResponse(content=response_data)
            
        except Exception as e:
            print(f"❌ Error forwarding to {worker_url}: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    async def handle_models(self) -> JSONResponse:
        """返回模型列表"""
        return JSONResponse(content={
            "object": "list",
            "data": [
                {"id": "default", "object": "model", "owned_by": "sglang"}
            ]
        })


# 创建 FastAPI 应用
app = FastAPI(title="Batch RL Router")
router: Optional[BatchRLRouter] = None


@app.on_event("startup")
async def startup():
    """启动时初始化 Router"""
    global router
    import os
    
    # 从环境变量读取 SGLang URLs
    urls_str = os.getenv("SGLANG_URLS", "http://localhost:30000")
    urls = [url.strip() for url in urls_str.split(",")]
    
    router = BatchRLRouter(urls)
    print("✅ Batch RL Router started!")


@app.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    x_session_id: Optional[str] = Header(None, alias="X-Session-ID"),
):
    """OpenAI-compatible chat completions endpoint"""
    return await router.handle_chat_completion(request, x_session_id)


@app.get("/v1/models")
async def list_models():
    """OpenAI-compatible models endpoint"""
    return await router.handle_models()


@app.get("/admin/stats")
async def get_stats():
    """获取收集统计信息"""
    return router.collector.get_stats()


@app.post("/admin/export")
async def export_trajectories(
    output_dir: str = "./trajectories",
    format: str = "json",
):
    """导出所有轨迹到文件"""
    files = router.collector.export_all(output_dir, format)
    return {
        "exported_files": files,
        "total_sessions": len(router.collector.trajectories),
    }


@app.get("/admin/trajectory/{session_id}")
async def get_trajectory(session_id: str):
    """获取指定 session 的轨迹"""
    trajectory = router.collector.get_trajectory(session_id)
    if not trajectory:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session_id,
        "interactions": [asdict(t) for t in trajectory]
    }


def main():
    """主入口"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Batch RL Router")
    parser.add_argument(
        "--sglang-urls",
        default="http://localhost:30000",
        help="Comma-separated SGLang server URLs"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8080,
        help="Router port"
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Router host"
    )
    
    args = parser.parse_args()
    
    # 设置环境变量供 startup 使用
    import os
    os.environ["SGLANG_URLS"] = args.sglang_urls
    
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
