"""
AReaL Client - 模仿 ArealOpenAI + RemoteInfEngine
提供 OpenAI 兼容接口，内部调用 Mock 推理引擎
"""
from typing import List, Optional, Any, AsyncGenerator
import aiohttp
import asyncio
from dataclasses import dataclass
import random
import os

@dataclass
class ModelRequest:
    """内部请求格式"""
    input_ids: List[int]
    temperature: float = 0.7
    max_new_tokens: int = 512

@dataclass  
class ModelResponse:
    """内部响应格式"""
    input_tokens: List[int]
    output_tokens: List[int]
    output_logprobs: List[float]
    stop_reason: str = "stop"


class RemoteInfEngine:
    """
    模仿 AReaL 的 RemoteInfEngine
    负责连接 Mock 推理引擎，支持多 Engine 负载均衡
    """
    def __init__(self, base_urls: list = None):
        """
        支持单个地址或地址列表
        base_urls: ["http://localhost:9000"] 或 ["http://localhost:9000", "http://localhost:9001", ...]
        
        也可以从环境变量 ENGINE_URLS 读取，格式: "http://localhost:9000,http://localhost:9001"
        """
        if base_urls is None:
            # 尝试从环境变量读取
            env_urls = os.getenv("ENGINE_URLS")
            if env_urls:
                base_urls = env_urls.split(",")
            else:
                base_urls = ["http://localhost:9000"]
        elif isinstance(base_urls, str):
            base_urls = [base_urls]
        
        self.addresses = base_urls
        self.server_idx = 0
        print(f"🔗 RemoteInfEngine initialized with {len(self.addresses)} engines: {self.addresses}")
    
    def choose_server(self) -> str:
        """轮询选择服务器"""
        server = self.addresses[self.server_idx]
        self.server_idx = (self.server_idx + 1) % len(self.addresses)
        return server
    
    async def agenerate(self, req: ModelRequest) -> ModelResponse:
        """异步生成，调用 Mock 引擎"""
        server_addr = self.choose_server()
        
        # 构建 SGLang 格式的请求
        payload = {
            "input_ids": req.input_ids,
            "sampling_params": {
                "temperature": req.temperature,
                "max_new_tokens": req.max_new_tokens,
            },
            "return_logprob": True,
            "stream": False,
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{server_addr}/generate",
                json=payload
            ) as resp:
                result = await resp.json()
                meta = result["meta_info"]
                
                # 解析 SGLang 格式的响应
                logprob_token_pairs = meta["output_token_logprobs"]
                output_logprobs = [pair[0] for pair in logprob_token_pairs]
                output_tokens = [pair[1] for pair in logprob_token_pairs]
                
                return ModelResponse(
                    input_tokens=req.input_ids,
                    output_tokens=output_tokens,
                    output_logprobs=output_logprobs,
                    stop_reason=meta["finish_reason"]["type"]
                )


class SimpleTokenizer:
    """极简 Tokenizer，用于演示"""
    def __init__(self):
        self.vocab = {"hello": 1, "world": 2, "how": 3, "are": 4, "you": 5, 
                      "what": 6, "is": 7, "the": 8, "answer": 9, "?": 10,
                      "this": 11, "a": 12, "test": 13, ".": 14, ",": 15}
        self.reverse_vocab = {v: k for k, v in self.vocab.items()}
        self.eos_token_id = 50256
    
    def encode(self, text: str) -> List[int]:
        """简单分词，按空格切分"""
        tokens = []
        for word in text.lower().split():
            tokens.append(self.vocab.get(word, random.randint(100, 500)))
        return tokens
    
    def decode(self, token_ids: List[int]) -> str:
        """简单解码"""
        words = []
        for tid in token_ids:
            if tid in self.reverse_vocab:
                words.append(self.reverse_vocab[tid])
            else:
                words.append(f"<token_{tid}>")
        return " ".join(words)


class InteractionCache:
    """
    模仿 AReaL 的 InteractionCache
    缓存每次交互的 token 级数据
    """
    def __init__(self):
        self.interactions = {}
        self._counter = 0
    
    def add(self, completion_id: str, input_ids: List[int], 
            output_ids: List[int], logprobs: List[float]):
        """记录一次交互"""
        self.interactions[completion_id] = {
            "input_ids": input_ids,
            "output_ids": output_ids,
            "logprobs": logprobs,
        }
    
    def get(self, completion_id: str) -> Optional[dict]:
        return self.interactions.get(completion_id)
    
    def get_token_details(self, completion_id: str) -> dict:
        """获取详细的 token 和 logprob"""
        inter = self.interactions.get(completion_id)
        if not inter:
            return {}
        
        details = []
        for i, (tid, logp) in enumerate(zip(inter["output_ids"], inter["logprobs"])):
            details.append({
                "position": i,
                "token_id": tid,
                "logprob": logp,
                "prob": 2.71828 ** logp  # 转换为概率
            })
        
        return {
            "prompt_tokens": len(inter["input_ids"]),
            "completion_tokens": len(inter["output_ids"]),
            "token_details": details
        }


class ArealOpenAI:
    """
    模仿 AReaL 的 ArealOpenAI 客户端
    提供 OpenAI 兼容接口，内部使用 RemoteInfEngine
    """
    def __init__(self, engine: RemoteInfEngine = None, base_urls: list = None):
        """
        支持直接传入 engine 或传入 base_urls 列表
        base_urls: ["http://localhost:9000", "http://localhost:9001", ...]
        """
        if engine is not None:
            self.engine = engine
        elif base_urls is not None:
            self.engine = RemoteInfEngine(base_urls)
        else:
            self.engine = RemoteInfEngine()
        
        self.tokenizer = SimpleTokenizer()
        self.cache = InteractionCache()
        self._counter = 0
    
    def _generate_id(self) -> str:
        self._counter += 1
        return f"chatcmpl-{self._counter:08d}"
    
    async def chat_completions_create(
        self,
        model: str = "default",
        messages: List[dict] = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
        **kwargs
    ) -> dict:
        """
        模仿 openai.chat.completions.create
        返回 OpenAI 格式的响应，同时缓存 token 级数据
        """
        # 1. 将 messages 转换为 input_ids
        prompt_text = messages[-1]["content"] if messages else ""
        input_ids = self.tokenizer.encode(prompt_text)
        
        # 2. 构建 ModelRequest
        req = ModelRequest(
            input_ids=input_ids,
            temperature=temperature,
            max_new_tokens=max_tokens
        )
        
        # 3. 调用引擎生成
        response = await self.engine.agenerate(req)
        
        # 4. 解码输出
        output_text = self.tokenizer.decode(response.output_tokens)
        
        # 5. 生成 completion ID 并缓存
        completion_id = self._generate_id()
        self.cache.add(
            completion_id=completion_id,
            input_ids=response.input_tokens,
            output_ids=response.output_tokens,
            logprobs=response.output_logprobs
        )
        
        # 6. 构建 OpenAI 格式的响应
        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": int(asyncio.get_event_loop().time()),
            "model": model,
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": output_text
                },
                "finish_reason": response.stop_reason
            }],
            "usage": {
                "prompt_tokens": len(response.input_tokens),
                "completion_tokens": len(response.output_tokens),
                "total_tokens": len(response.input_tokens) + len(response.output_tokens)
            }
        }
    
    def get_token_logprobs(self, completion_id: str) -> dict:
        """获取指定 completion 的 token 和 logprob 详情"""
        return self.cache.get_token_details(completion_id)
