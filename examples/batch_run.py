#!/usr/bin/env python3
"""
Batch Run - 批量运行黑盒 Agents 并收集轨迹

用法:
    python batch_run.py \
        --num-agents 10 \
        --agent-script examples/tool_agent.py \
        --router-url http://localhost:8080 \
        --output-dir ./trajectories \
        --max-concurrent 4
"""

import asyncio
import argparse
import os
import subprocess
import time
import json
from typing import List, Dict
from pathlib import Path
import httpx


class BatchRunner:
    """批量 Agent 运行器"""
    
    def __init__(
        self,
        router_url: str,
        num_agents: int,
        agent_script: str,
        output_dir: str,
        max_concurrent: int = 4,
    ):
        self.router_url = router_url
        self.num_agents = num_agents
        self.agent_script = agent_script
        self.output_dir = output_dir
        self.max_concurrent = max_concurrent
        
        self.completed_agents = 0
        self.failed_agents = 0
        
        # 创建输出目录
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        print(f"🚀 BatchRunner initialized:")
        print(f"   Router URL: {router_url}")
        print(f"   Num Agents: {num_agents}")
        print(f"   Agent Script: {agent_script}")
        print(f"   Max Concurrent: {max_concurrent}")
        print(f"   Output Dir: {output_dir}")
    
    def run_single_agent(self, agent_id: int) -> bool:
        """运行单个 Agent"""
        session_id = f"agent_{agent_id:04d}"
        
        env = os.environ.copy()
        env.update({
            "OPENAI_BASE_URL": f"{self.router_url}/v1",
            "OPENAI_API_KEY": "dummy",
            "AGENT_SESSION_ID": session_id,
            "AGENT_TASK_ID": str(agent_id),
        })
        
        print(f"[{session_id}] Starting...")
        start_time = time.time()
        
        try:
            result = subprocess.run(
                ["python", self.agent_script],
                env=env,
                capture_output=True,
                text=True,
                timeout=300  # 5分钟超时
            )
            
            elapsed = time.time() - start_time
            
            if result.returncode == 0:
                print(f"[{session_id}] ✅ Completed in {elapsed:.1f}s")
                return True
            else:
                print(f"[{session_id}] ❌ Failed in {elapsed:.1f}s")
                print(f"   stderr: {result.stderr[:200]}")
                return False
                
        except subprocess.TimeoutExpired:
            print(f"[{session_id}] ⏱️ Timeout after 300s")
            return False
        except Exception as e:
            print(f"[{session_id}] 💥 Error: {e}")
            return False
    
    async def run_batch(self) -> Dict:
        """批量运行所有 Agents"""
        print(f"\n{'='*60}")
        print(f"🎬 Starting Batch Run: {self.num_agents} agents")
        print(f"{'='*60}\n")
        
        start_time = time.time()
        
        # 使用信号量控制并发
        semaphore = asyncio.Semaphore(self.max_concurrent)
        
        async def run_with_limit(agent_id: int):
            async with semaphore:
                # 在线程池中运行阻塞的 subprocess
                loop = asyncio.get_event_loop()
                success = await loop.run_in_executor(
                    None, self.run_single_agent, agent_id
                )
                return agent_id, success
        
        # 创建所有任务
        tasks = [run_with_limit(i) for i in range(self.num_agents)]
        
        # 等待所有完成
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 统计结果
        successful = sum(1 for _, success in results if success is True)
        failed = sum(1 for _, success in results if success is False)
        exceptions = sum(1 for r in results if isinstance(r, Exception))
        
        elapsed = time.time() - start_time
        
        print(f"\n{'='*60}")
        print(f"📊 Batch Run Complete!")
        print(f"{'='*60}")
        print(f"   Total: {self.num_agents}")
        print(f"   Successful: {successful}")
        print(f"   Failed: {failed}")
        print(f"   Exceptions: {exceptions}")
        print(f"   Total Time: {elapsed:.1f}s")
        print(f"   Avg Time: {elapsed/self.num_agents:.1f}s per agent")
        
        return {
            "total": self.num_agents,
            "successful": successful,
            "failed": failed,
            "exceptions": exceptions,
            "elapsed_time": elapsed,
        }
    
    async def export_trajectories(self) -> List[str]:
        """从 Router 导出所有轨迹"""
        print(f"\n📦 Exporting trajectories...")
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.router_url}/admin/export",
                params={
                    "output_dir": self.output_dir,
                    "format": "json"
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                files = data.get("exported_files", [])
                print(f"   Exported {len(files)} files to {self.output_dir}")
                return files
            else:
                print(f"   ❌ Export failed: {response.text}")
                return []
    
    async def get_stats(self) -> Dict:
        """获取收集统计"""
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{self.router_url}/admin/stats")
            if response.status_code == 200:
                return response.json()
            return {}


async def main():
    parser = argparse.ArgumentParser(description="Batch Run Agents")
    parser.add_argument(
        "--num-agents",
        type=int,
        default=10,
        help="Number of agents to run"
    )
    parser.add_argument(
        "--agent-script",
        default="examples/tool_agent.py",
        help="Path to agent script"
    )
    parser.add_argument(
        "--router-url",
        default="http://localhost:8080",
        help="Router URL"
    )
    parser.add_argument(
        "--output-dir",
        default="./trajectories",
        help="Output directory for trajectories"
    )
    parser.add_argument(
        "--max-concurrent",
        type=int,
        default=4,
        help="Max concurrent agents"
    )
    parser.add_argument(
        "--skip-export",
        action="store_true",
        help="Skip trajectory export"
    )
    
    args = parser.parse_args()
    
    runner = BatchRunner(
        router_url=args.router_url,
        num_agents=args.num_agents,
        agent_script=args.agent_script,
        output_dir=args.output_dir,
        max_concurrent=args.max_concurrent,
    )
    
    # 运行 batch
    results = await runner.run_batch()
    
    # 获取统计
    stats = await runner.get_stats()
    print(f"\n📈 Collector Stats:")
    print(f"   Total Sessions: {stats.get('total_sessions', 0)}")
    print(f"   Total Interactions: {stats.get('total_interactions', 0)}")
    
    # 导出轨迹
    if not args.skip_export:
        files = await runner.export_trajectories()
        
        if files:
            # 生成汇总报告
            report_path = Path(args.output_dir) / "batch_report.json"
            report = {
                "batch_results": results,
                "collector_stats": stats,
                "exported_files": files,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            with open(report_path, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"   Report saved: {report_path}")


if __name__ == "__main__":
    asyncio.run(main())
