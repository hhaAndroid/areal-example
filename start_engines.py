"""
启动多个 Mock Engine 的便捷脚本
支持启动 N 个 engine，分布在不同端口
"""
import subprocess
import sys
import time
import argparse


def start_engines(num_engines: int = 2, base_port: int = 9000):
    """启动指定数量的 mock engine"""
    processes = []
    
    print(f"🚀 Starting {num_engines} Mock Engines...")
    print(f"   Base port: {base_port}")
    print()
    
    for i in range(num_engines):
        port = base_port + i
        name = f"mock-engine-{i}"
        
        cmd = [
            sys.executable, "mock_engine.py",
            "--port", str(port),
            "--name", name
        ]
        
        # 启动进程
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        processes.append({
            "name": name,
            "port": port,
            "process": proc
        })
        
        print(f"  ✅ {name} started on port {port} (PID: {proc.pid})")
    
    print()
    print("📊 Engine Addresses:")
    for p in processes:
        print(f"   http://localhost:{p['port']}")
    
    print()
    print("⏳ Waiting for engines to be ready...")
    time.sleep(2)
    
    return processes


def health_check(processes: list):
    """检查所有 engine 是否健康"""
    import aiohttp
    import asyncio
    
    async def check_one(port: int):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"http://localhost:{port}/health", timeout=2) as resp:
                    return await resp.json()
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    async def check_all():
        tasks = [check_one(p['port']) for p in processes]
        return await asyncio.gather(*tasks)
    
    results = asyncio.run(check_all())
    
    print("📋 Health Check Results:")
    for p, result in zip(processes, results):
        status = "✅" if result.get('status') == 'ok' else "❌"
        print(f"   {status} {p['name']} (port {p['port']}): {result}")
    
    return all(r.get('status') == 'ok' for r in results)


def stop_engines(processes: list):
    """停止所有 engine"""
    print("\n🛑 Stopping all engines...")
    for p in processes:
        p['process'].terminate()
        p['process'].wait()
        print(f"   ✅ {p['name']} stopped")
    print("All engines stopped.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start multiple Mock Engines")
    parser.add_argument("-n", "--num", type=int, default=2, help="Number of engines to start")
    parser.add_argument("-p", "--port", type=int, default=9000, help="Base port")
    parser.add_argument("--check", action="store_true", help="Run health check after start")
    args = parser.parse_args()
    
    processes = start_engines(args.num, args.port)
    
    if args.check:
        health_check(processes)
    
    print("\n💡 To use these engines in gateway/client:")
    print(f"   export ENGINE_URLS=\"{','.join([f'http://localhost:{p[chr(39)]port[chr(39)]}' for p in processes])}\"")
    print("\nPress Ctrl+C to stop all engines")
    
    try:
        # 等待所有进程
        for p in processes:
            p['process'].wait()
    except KeyboardInterrupt:
        stop_engines(processes)
