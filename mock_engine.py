"""
Mock Inference Engine - 模拟 SGLang/vLLM 的推理引擎
提供 /generate 端点，返回随机的 token 和 logprob
支持启动多个实例（不同端口）
"""
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Any
import random
import uvicorn
import argparse


class GenerateRequest(BaseModel):
    input_ids: List[int]
    sampling_params: dict
    return_logprob: bool = True
    stream: bool = False


class GenerateResponse(BaseModel):
    meta_info: dict


# Mock tokenizer vocab size
VOCAB_SIZE = 50000


def mock_generate(input_ids: List[int], max_new_tokens: int, engine_id: str = "") -> dict:
    """模拟生成过程，返回随机 token 和 logprob"""
    output_tokens = []
    output_logprobs = []
    
    # 生成 5-20 个随机 token（不同 engine 生成不同范围，便于区分）
    base_tokens = 5 + (hash(engine_id) % 10) if engine_id else 5
    num_tokens = random.randint(base_tokens, min(base_tokens + 15, max_new_tokens))
    
    for i in range(num_tokens):
        # 基于 engine_id 生成不同的 token 范围，便于区分不同 engine
        offset = hash(engine_id) % 10000 if engine_id else 0
        token_id = random.randint(100 + offset, 100 + offset + VOCAB_SIZE - 1)
        logprob = random.uniform(-3.0, -0.1)  # 合理的 logprob 范围
        output_tokens.append(token_id)
        output_logprobs.append(logprob)
    
    # SGLang 格式的响应
    return {
        "prompt_tokens": len(input_ids),
        "completion_tokens": len(output_tokens),
        "output_token_logprobs": [[lp, tid] for lp, tid in zip(output_logprobs, output_tokens)],
        "finish_reason": {"type": "stop", "message": ""},
        "engine_id": engine_id  # 返回 engine 标识，便于调试
    }


def create_app(name: str = "mock-engine"):
    """创建 FastAPI 应用实例，支持自定义名称"""
    app = FastAPI(title=f"Mock Inference Engine - {name}")
    
    @app.post("/generate")
    async def generate(request: GenerateRequest):
        """模拟 SGLang 的 /generate 端点"""
        max_new_tokens = request.sampling_params.get("max_new_tokens", 512)
        meta_info = mock_generate(request.input_ids, max_new_tokens, name)
        return {"meta_info": meta_info}
    
    @app.get("/health")
    async def health():
        return {"status": "ok", "engine": name}
    
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mock Inference Engine")
    parser.add_argument("--port", type=int, default=9000, help="Port to listen on")
    parser.add_argument("--name", type=str, default="mock-engine-0", help="Engine name/ID")
    args = parser.parse_args()
    
    app = create_app(args.name)
    print(f"🚀 Starting Mock Engine: {args.name} on port {args.port}")
    uvicorn.run(app, host="0.0.0.0", port=args.port)
