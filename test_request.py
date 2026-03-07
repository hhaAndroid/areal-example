"""
测试脚本 - 模拟用户通过 OpenAI SDK 发送请求
演示完整的推理流程
"""
import asyncio
import aiohttp
import json

# 配置
GATEWAY_URL = "http://localhost:8000"
ADMIN_API_KEY = "admin-secret-key"


async def test_direct_client():
    """测试 1: 直接使用 ArealOpenAI Client（跳过 Gateway）"""
    print("=" * 60)
    print("测试 1: 直接使用 ArealOpenAI Client")
    print("=" * 60)
    
    from client import ArealOpenAI, RemoteInfEngine
    
    # 创建客户端
    engine = RemoteInfEngine(base_urls=["http://localhost:9000"])
    client = ArealOpenAI(engine=engine)
    
    # 发送请求
    response = await client.chat_completions_create(
        messages=[{"role": "user", "content": "hello world what is the answer"}],
        temperature=0.7,
        max_tokens=100
    )
    
    print(f"\n✅ Response ID: {response['id']}")
    print(f"✅ Content: {response['choices'][0]['message']['content']}")
    print(f"✅ Usage: {response['usage']}")
    
    # 获取 token 和 logprob 详情
    token_details = client.get_token_logprobs(response['id'])
    print(f"\n📊 Token Details:")
    print(f"   Prompt tokens: {token_details['prompt_tokens']}")
    print(f"   Completion tokens: {token_details['completion_tokens']}")
    print(f"\n📊 First 5 tokens:")
    for t in token_details['token_details'][:5]:
        print(f"   Position {t['position']}: token_id={t['token_id']}, "
              f"logprob={t['logprob']:.4f}, prob={t['prob']:.4f}")
    
    return response['id']


async def test_full_pipeline():
    """测试 2: 完整流程（Gateway -> Rollout Server -> Client -> Mock Engine）"""
    print("\n" + "=" * 60)
    print("测试 2: 完整流程（Gateway -> Rollout Server -> Client -> Mock Engine）")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        # Step 1: 通过 Gateway 创建会话
        print("\n[1/3] 创建会话...")
        async with session.post(
            f"{GATEWAY_URL}/rl/start_session",
            headers={"Authorization": f"Bearer {ADMIN_API_KEY}"},
            json={"task_id": "test-task"}
        ) as resp:
            start_result = await resp.json()
            api_key = start_result["api_key"]
            session_id = start_result["session_id"]
            print(f"✅ Session created: {session_id}")
            print(f"✅ API Key: {api_key[:20]}...")
        
        # Step 2: 通过 Gateway 发送 chat completion 请求
        print("\n[2/3] 发送 chat completion...")
        async with session.post(
            f"{GATEWAY_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "default",
                "messages": [{"role": "user", "content": "hello how are you today"}],
                "temperature": 0.7,
                "max_tokens": 50
            }
        ) as resp:
            chat_result = await resp.json()
            completion_id = chat_result["id"]
            print(f"✅ Completion ID: {completion_id}")
            print(f"✅ Response: {chat_result['choices'][0]['message']['content']}")
            print(f"✅ Usage: {chat_result['usage']}")
        
        # Step 3: 展示 token 详情（从 _token_details 字段）
        print("\n[3/3] Token 详情:")
        if "_token_details" in chat_result:
            details = chat_result["_token_details"]
            print(f"   Prompt tokens: {details['prompt_tokens']}")
            print(f"   Completion tokens: {details['completion_tokens']}")
            print(f"\n   All tokens:")
            for t in details['token_details']:
                print(f"   [{t['position']:2d}] token_id={t['token_id']:5d}, "
                      f"logprob={t['logprob']:8.4f}, prob={t['prob']:.4f}")
        
        return completion_id


async def test_multiple_requests():
    """测试 3: 并发多个请求"""
    print("\n" + "=" * 60)
    print("测试 3: 并发多个请求")
    print("=" * 60)
    
    from client import ArealOpenAI, RemoteInfEngine
    
    engine = RemoteInfEngine(base_urls=["http://localhost:9000"])
    
    async def single_request(idx: int):
        client = ArealOpenAI(engine=engine)
        response = await client.chat_completions_create(
            messages=[{"role": "user", "content": f"test message {idx}"}],
            max_tokens=20
        )
        return response['id'], len(client.get_token_logprobs(response['id'])['token_details'])
    
    # 并发 5 个请求
    tasks = [single_request(i) for i in range(5)]
    results = await asyncio.gather(*tasks)
    
    print(f"\n✅ Completed {len(results)} requests:")
    for cid, num_tokens in results:
        print(f"   {cid}: {num_tokens} tokens generated")


async def main():
    print("🚀 areal-example 测试脚本")
    print("请确保已启动所有服务:")
    print("  1. python mock_engine.py    (端口 9000)")
    print("  2. python rollout_server.py (端口 8001)")
    print("  3. python gateway.py        (端口 8000)")
    print()
    
    try:
        # 运行所有测试
        await test_direct_client()
        await test_full_pipeline()
        await test_multiple_requests()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试通过!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
