#!/bin/bash
# Stop all Batch RL servers

echo "🛑 Stopping Batch RL servers..."

# Kill router
pkill -f "batch_rl.router" 2>/dev/null && echo "   ✓ Router stopped" || echo "   - Router not running"

# Kill SGLang servers
pkill -f "sglang.launch_server" 2>/dev/null && echo "   ✓ SGLang servers stopped" || echo "   - SGLang not running"

echo ""
echo "✅ All servers stopped"
