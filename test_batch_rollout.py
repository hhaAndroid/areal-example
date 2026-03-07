"""
模拟常规 RL 训练流程 - Batch Rollout 测试
演示：发送 batch 个请求，等待所有 rollout 结果完成
"""
import asyncio
import aiohttp
import random
import time
from typing import List, Dict, Any

# 配置
GATEWAY_URL = "http://localhost:8000"
ADMIN_API_KEY = "admin-secret-key"


class MockDataset:
    """模拟数据集，产生 batch 样本"""
    def __init__(self, size: int = 100):
        self.size = size
        self.samples = [
            {
                "id": i,
                "prompt": f"Solve this math problem: What is {i} + {i+1}?",
                "answer": str(2*i + 1)
            }
            for i in range(size)
        ]
    
    def get_batch(self, batch_size: int) -> List[Dict]:
        """随机取一个 batch"""
        return random.sample(self.samples, min(batch_size, len(self.samples)))


async def single_rollout(
    session: aiohttp.ClientSession,
    sample: Dict[str, Any],
    api_key: str
) -> Dict[str, Any]:
    """
    单个样本的 rollout
    返回生成的 response 和 token 详情
    """
    async with session.post(
        f"{GATEWAY_URL}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "default",
            "messages": [{"role": "user", "content": sample["prompt"]}],
            "temperature": 0.7 + random.random() * 0.3,  # 0.7-1.0 随机温度
            "max_tokens": 50
        }
    ) as resp:
        result = await resp.json()
        
        # 构造 rollout 结果
        return {
            "sample_id": sample["id"],
            "prompt": sample["prompt"],
            "answer": sample["answer"],
            "generated": result['choices'][0]['message']['content'],
            "completion_id": result['id'],
            "usage": result['usage'],
            "token_details": result.get('_token_details', {}),
            # 模拟计算 reward（实际应该是验证答案）
            "reward": random.random()  # 模拟奖励 0-1
        }


async def batch_rollout(
    batch: List[Dict[str, Any]],
    admin_key: str = ADMIN_API_KEY
) -> List[Dict[str, Any]]:
    """
    Batch Rollout：并发执行多个 rollout，等待全部完成
    
    模拟常规 RL 训练流程：
    1. 创建共享会话
    2. 并发发送 batch 个 rollout 请求
    3. 等待所有请求完成
    4. 收集结果
    """
    async with aiohttp.ClientSession() as session:
        # Step 1: 创建会话（所有 batch 样本共享一个 session）
        async with session.post(
            f"{GATEWAY_URL}/rl/start_session",
            headers={"Authorization": f"Bearer {admin_key}"},
            json={"task_id": f"batch-{int(time.time())}"}
        ) as resp:
            start_result = await resp.json()
            api_key = start_result["api_key"]
            session_id = start_result["session_id"]
        
        print(f"  📦 Created session: {session_id}")
        print(f"  📦 Batch size: {len(batch)}")
        
        # Step 2: 并发创建所有 rollout 任务
        print(f"  🚀 Launching {len(batch)} parallel rollouts...")
        start_time = time.time()
        
        tasks = [
            single_rollout(session, sample, api_key)
            for sample in batch
        ]
        
        # Step 3: 等待所有 rollout 完成（关键：gather 会等全部完成）
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        elapsed = time.time() - start_time
        
        # 过滤掉异常
        successful = [r for r in results if not isinstance(r, Exception)]
        failed = [r for r in results if isinstance(r, Exception)]
        
        print(f"  ✅ Completed: {len(successful)}/{len(batch)} in {elapsed:.2f}s")
        if failed:
            print(f"  ❌ Failed: {len(failed)}")
        
        return successful


def compute_rewards(results: List[Dict]) -> Dict[str, float]:
    """
    模拟奖励计算
    实际 RL 中这里会检查答案正确性、格式合规性等
    """
    rewards = []
    for r in results:
        # 模拟：随机奖励（实际应该是真实评估）
        reward = random.random()
        rewards.append(reward)
    
    return {
        "mean": sum(rewards) / len(rewards),
        "max": max(rewards),
        "min": min(rewards),
        "rewards": rewards
    }


def analyze_tokens(results: List[Dict]) -> Dict[str, Any]:
    """分析 token 统计信息"""
    total_prompt = sum(r['usage']['prompt_tokens'] for r in results)
    total_completion = sum(r['usage']['completion_tokens'] for r in results)
    
    # 收集所有 token 的 logprob
    all_logprobs = []
    for r in results:
        if 'token_details' in r.get('token_details', {}):
            for t in r['token_details'].get('token_details', []):
                all_logprobs.append(t['logprob'])
    
    return {
        "total_prompt_tokens": total_prompt,
        "total_completion_tokens": total_completion,
        "avg_prompt_per_sample": total_prompt / len(results),
        "avg_completion_per_sample": total_completion / len(results),
        "avg_logprob": sum(all_logprobs) / len(all_logprobs) if all_logprobs else 0,
    }


async def simulate_rl_training_loop():
    """
    模拟 RL 训练循环
    
    典型 RL 流程：
    for step in range(num_steps):
        1. 从 dataloader 取 batch
        2. batch_rollout() 生成轨迹
        3. compute_rewards() 计算奖励
        4. update_policy() 更新策略（本 demo 跳过）
    """
    print("=" * 60)
    print("🎮 模拟 RL 训练循环")
    print("=" * 60)
    
    # 模拟数据集
    dataset = MockDataset(size=100)
    
    # 模拟训练 3 个 step
    num_steps = 3
    batch_size = 8
    
    all_stats = []
    
    for step in range(num_steps):
        print(f"\n{'='*60}")
        print(f"📍 Step {step + 1}/{num_steps}")
        print(f"{'='*60}")
        
        # 1. 取 batch
        batch = dataset.get_batch(batch_size)
        print(f"\n[1/3] Data Loading")
        print(f"  📄 Sample prompts:")
        for i, s in enumerate(batch[:3]):
            print(f"    [{i}] {s['prompt'][:50]}...")
        
        # 2. Batch Rollout（核心）
        print(f"\n[2/3] Batch Rollout")
        results = await batch_rollout(batch)
        
        if not results:
            print("  ❌ No successful rollouts, skipping...")
            continue
        
        # 3. 计算奖励
        print(f"\n[3/3] Compute Rewards")
        reward_stats = compute_rewards(results)
        print(f"  🎯 Mean reward: {reward_stats['mean']:.4f}")
        print(f"  🎯 Max reward: {reward_stats['max']:.4f}")
        print(f"  🎯 Min reward: {reward_stats['min']:.4f}")
        
        # 4. Token 分析
        token_stats = analyze_tokens(results)
        print(f"\n[Bonus] Token Statistics")
        print(f"  📝 Total prompt tokens: {token_stats['total_prompt_tokens']}")
        print(f"  📝 Total completion tokens: {token_stats['total_completion_tokens']}")
        print(f"  📝 Avg completion per sample: {token_stats['avg_completion_per_sample']:.1f}")
        
        all_stats.append({
            "step": step + 1,
            "reward_mean": reward_stats['mean'],
            "completion_tokens": token_stats['total_completion_tokens']
        })
    
    # 训练总结
    print(f"\n{'='*60}")
    print("🏆 训练完成总结")
    print(f"{'='*60}")
    for s in all_stats:
        print(f"  Step {s['step']}: reward={s['reward_mean']:.4f}, tokens={s['completion_tokens']}")
    
    return all_stats


async def test_sync_vs_async_rollout():
    """
    对比：顺序 vs 并发 rollout 的效率
    """
    print("\n" + "=" * 60)
    print("⚡ 性能测试：顺序 vs 并发 Rollout")
    print("=" * 60)
    
    dataset = MockDataset(size=20)
    batch = dataset.get_batch(8)
    
    async with aiohttp.ClientSession() as session:
        # 创建会话
        async with session.post(
            f"{GATEWAY_URL}/rl/start_session",
            headers={"Authorization": f"Bearer {ADMIN_API_KEY}"},
            json={"task_id": "perf-test"}
        ) as resp:
            start_result = await resp.json()
            api_key = start_result["api_key"]
        
        # 1. 顺序执行
        print("\n[顺序执行]")
        start = time.time()
        for sample in batch:
            await single_rollout(session, sample, api_key)
        seq_time = time.time() - start
        print(f"  ⏱️  Time: {seq_time:.2f}s")
        
        # 2. 并发执行
        print("\n[并发执行]")
        start = time.time()
        tasks = [single_rollout(session, s, api_key) for s in batch]
        await asyncio.gather(*tasks)
        async_time = time.time() - start
        print(f"  ⏱️  Time: {async_time:.2f}s")
        
        # 加速比
        speedup = seq_time / async_time
        print(f"\n🚀 并发加速比: {speedup:.2f}x")


async def main():
    print("🚀 areal-example Batch Rollout 测试")
    print("请确保已启动所有服务:")
    print("  1. python mock_engine.py    (端口 9000)")
    print("  2. python rollout_server.py (端口 8001)")
    print("  3. python gateway.py        (端口 8000)")
    print()
    
    try:
        # 主测试：模拟 RL 训练循环
        await simulate_rl_training_loop()
        
        # 额外测试：性能对比
        await test_sync_vs_async_rollout()
        
        print("\n" + "=" * 60)
        print("✅ 所有测试通过!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
