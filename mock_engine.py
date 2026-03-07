"""
Mock Inference Engine - 模拟 SGLang/vLLM 的推理引擎
提供 /generate 端点，返回随机的 token 和 logprob
"""
from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Any
import random
import uvicorn

app = FastAPI(title="Mock Inference Engine")

class GenerateRequest(BaseModel):
    input_ids: List[int]
    sampling_params: dict
    return_logprob: bool = True
    stream: bool = False

class GenerateResponse(BaseModel):
    meta_info: dict

# Mock tokenizer vocab size
VOCAB_SIZE = 50000

def mock_generate(input_ids: List[int], max_new_tokens: int) -> dict:
    """模拟生成过程，返回随机 token 和 logprob"""
    output_tokens = []
    output_logprobs = []
    
    # 生成 5-20 个随机 token
    num_tokens = random.randint(5, min(20, max_new_tokens))
    
    for _ in range(num_tokens):
        token_id = random.randint(100, VOCAB_SIZE - 1)
        logprob = random.uniform(-3.0, -0.1)  # 合理的 logprob 范围
        output_tokens.append(token_id)
        output_logprobs.append(logprob)
    
    # SGLang 格式的响应
    return {
        "prompt_tokens": len(input_ids),
        "completion_tokens": len(output_tokens),
        "output_token_logprobs": [[lp, tid] for lp, tid in zip(output_logprobs, output_tokens)],
        "finish_reason": {"type": "stop", "message": ""
        }
    }

@app.post("/generate")
async def generate(request: GenerateRequest):
    """模拟 SGLang 的 /generate 端点"""
    max_new_tokens = request.sampling_params.get("max_new_tokens", 512)
    
    meta_info = mock_generate(request.input_ids, max_new_tokens)
    
    return {"meta_info": meta_info}

@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=9000)
