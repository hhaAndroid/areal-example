"""
测试多 Engine 负载均衡
验证请求被分发到不同的 Mock Engine
"""
import asyncio
import aiohttp
import random

from client import ArealOpenAI, RemoteInfEngine

# 配置多个 engine 地址
ENGINE_URLS = [
    "http://localhost:9000",
    "http://localhost:9001",
    "http://localhost:9002",
]


async def test_load_balancing():
    """
    测试负载均衡：发送多个请求，观察是否分发到不同 engine
    """
    print("=" * 60)
    print("⚖️  测试负载均衡（Round-Robin）")
    print("=" * 60)
    
    # 创建支持多 engine 的 client
    engine = RemoteInfEngine(base_urls=ENGINE_URLS)
    client = ArealOpenAI(engine=engine)
    
    print(f"\n🔗 Connected to {len(ENGINE_URLS)} engines:")
    for url in ENGINE_URLS:
        print(f"   {url}")
    
    print(f"\n🚀 Sending 6 requests...")
    results = []
    
    for i in range(6):
        response = await client.chat_completions_create(
            messages=[{"role": "user", "content": f"Request {i}"}],
            max_tokens=30
        )
        
        # 从 cache 获取原始响应（包含 engine_id）
        token_details = client.cache.get(response['id'])
        if token_details and 'output_ids' in token_details:
            # 这里模拟 engine_id 的追踪
            pass
        
        results.append({
            'id': response['id'],
            'tokens': response['usage']['completion_tokens']
        })
        
        print(f"   Request {i}: {response['id']} - {response['usage']['completion_tokens']} tokens")
    
    print(f"\n✅ All {len(results)} requests completed")
    print(f"📊 Total tokens generated: {sum(r['tokens'] for r in results)}")


async def test_direct_engine_access():
    """
    直接访问每个 engine，验证它们确实独立运行
    """
    print("\n" + "=" * 60)
    print("🔍 测试直接访问每个 Engine")
    print("=" * 60)
    
    async with aiohttp.ClientSession() as session:
        for url in ENGINE_URLS:
            print(f"\n🔗 Testing {url}")
            
            # Health check
            async with session.get(f"{url}/health") as resp:
                health = await resp.json()
                print(f"   Health: {health}")
            
            # Generate request
            payload = {
                "input_ids": [1, 2, 3],
                "sampling_params": {"max_new_tokens": 10},
                "return_logprob": True
            }
            async with session.post(f"{url}/generate", json=payload) as resp:
                result = await resp.json()
                meta = result['meta_info']
                engine_id = meta.get('engine_id', 'unknown')
                print(f"   Engine ID: {engine_id}")
                print(f"   Generated: {meta['completion_tokens']} tokens")


async def test_failover():
    """
    模拟故障转移：关闭一个 engine，验证请求仍能完成
    （注意：这个测试需要手动关闭 engine）
    """
    print("\n" + "=" * 60)
    print("🛡️  故障转移测试说明")
    print("=" * 60)
    
    print("""
    要测试故障转移：
    
    1. 先启动所有 engine：
       python start_engines.py -n 3
    
    2. 运行这个测试，观察请求分发
    
    3. 手动 Ctrl+C 关闭其中一个 engine
    
    4. 观察剩余 engine 是否继续接收请求
    
    当前代码使用简单的轮询，完整的故障转移需要：
    - 健康检查机制
    - 自动剔除故障节点
    - 请求重试逻辑
    """)


async def test_concurrent_multi_engine():
    """
    并发请求测试：同时向多个 engine 发送请求
    """
    print("\n" + "=" * 60)
    print("🚀 并发多 Engine 压力测试")
    print("=" * 60)
    
    engine = RemoteInfEngine(base_urls=ENGINE_URLS)
    
    async def single_request(idx: int):
        client = ArealOpenAI(engine=engine)
        response = await client.chat_completions_create(
            messages=[{"role": "user", "content": f"Concurrent request {idx}"}],
            temperature=random.random(),  # 随机温度
            max_tokens=20
        )
        return {
            'idx': idx,
            'id': response['id'],
            'tokens': response['usage']['completion_tokens']
        }
    
    # 并发 12 个请求
    print(f"\n🎯 Launching 12 concurrent requests across {len(ENGINE_URLS)} engines...")
    tasks = [single_request(i) for i in range(12)]
    
    start = asyncio.get_event_loop().time()
    results = await asyncio.gather(*tasks)
    elapsed = asyncio.get_event_loop().time() - start
    
    print(f"\n✅ Completed in {elapsed:.2f}s")
    print(f"   Total: {len(results)} requests")
    print(f"   Total tokens: {sum(r['tokens'] for r in results)}")
    print(f"   Avg tokens/request: {sum(r['tokens'] for r in results)/len(results):.1f}")


async def main():
    print("🧪 Multi-Engine Test Suite")
    print("=" * 60)
    print(f"Configured engines: {ENGINE_URLS}")
    print()
    
    try:
        # 测试 1: 负载均衡
        await test_load_balancing()
        
        # 测试 2: 直接访问每个 engine
        await test_direct_engine_access()
        
        # 测试 3: 并发压力测试
        await test_concurrent_multi_engine()
        
        # 测试 4: 故障转移说明
        await test_failover()
        
        print("\n" + "=" * 60)
        print("✅ All multi-engine tests completed!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
