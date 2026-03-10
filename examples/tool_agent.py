#!/usr/bin/env python3
"""
Tool Agent - 带工具调用的黑盒 Agent 示例

这个 Agent 完全使用标准 OpenAI SDK，对 Batch RL Router 无感知。
它通过环境变量获取连接信息，演示了工具调用的完整流程。

使用方法:
    AGENT_SESSION_ID="agent_001" \
    OPENAI_BASE_URL="http://localhost:8080/v1" \
    OPENAI_API_KEY="dummy" \
    python tool_agent.py
"""

import os
import json
import sys
from typing import List, Dict, Any

# 使用标准 OpenAI SDK
try:
    from openai import OpenAI
except ImportError:
    print("❌ Please install openai: pip install openai")
    sys.exit(1)


# ==================== 工具定义 ====================

def calculator(expression: str) -> str:
    """计算器工具 - 安全计算数学表达式"""
    try:
        # 只允许数字和基本运算符
        allowed_chars = set('0123456789+-*/.() ')
        if not all(c in allowed_chars for c in expression):
            return "Error: Invalid characters in expression"
        
        result = eval(expression)
        return str(result)
    except Exception as e:
        return f"Error: {str(e)}"


def get_weather(location: str) -> str:
    """天气工具 - 模拟获取天气"""
    # 模拟数据
    weather_db = {
        "北京": "晴天，25°C",
        "上海": "多云，22°C",
        "深圳": "小雨，28°C",
        "杭州": "阴天，20°C",
    }
    return weather_db.get(location, f"未找到 {location} 的天气信息")


def search_knowledge(query: str) -> str:
    """知识搜索工具 - 模拟知识库查询"""
    knowledge_db = {
        "python": "Python 是一种高级编程语言，以简洁易读著称。",
        "sglang": "SGLang 是一个高效的 LLM 推理引擎。",
        "batch rl": "Batch RL 是批量强化学习，用于离线训练。",
    }
    
    for key, value in knowledge_db.items():
        if key.lower() in query.lower():
            return value
    return f"未找到关于 '{query}' 的知识"


# 工具注册表
TOOLS = {
    "calculator": calculator,
    "get_weather": get_weather,
    "search_knowledge": search_knowledge,
}

# OpenAI 格式的工具定义
TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "计算数学表达式，支持 + - * / 和括号",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "数学表达式，例如 '2 + 2' 或 '(10 - 3) * 5'"
                    }
                },
                "required": ["expression"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "获取指定城市的天气信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "城市名称，例如 '北京'、'上海'"
                    }
                },
                "required": ["location"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "搜索知识库获取信息",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索查询"
                    }
                },
                "required": ["query"]
            }
        }
    }
]


class ToolAgent:
    """带工具调用的 Agent - 完全黑盒"""
    
    def __init__(self):
        # 从环境变量读取配置
        base_url = os.getenv("OPENAI_BASE_URL", "http://localhost:8080/v1")
        api_key = os.getenv("OPENAI_API_KEY", "dummy")
        self.session_id = os.getenv("AGENT_SESSION_ID", "default")
        
        # 创建客户端
        self.client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            default_headers={"X-Session-ID": self.session_id}
        )
        
        print(f"🤖 ToolAgent initialized")
        print(f"   Session ID: {self.session_id}")
        print(f"   Base URL: {base_url}")
    
    def execute_tool(self, tool_call) -> Dict[str, Any]:
        """执行工具调用"""
        function_name = tool_call.function.name
        function_args = json.loads(tool_call.function.arguments)
        
        print(f"   🔧 Executing tool: {function_name}({function_args})")
        
        if function_name in TOOLS:
            try:
                result = TOOLS[function_name](**function_args)
                return {
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": result
                }
            except Exception as e:
                return {
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": function_name,
                    "content": f"Error: {str(e)}"
                }
        else:
            return {
                "tool_call_id": tool_call.id,
                "role": "tool",
                "name": function_name,
                "content": f"Unknown tool: {function_name}"
            }
    
    def run(self, user_query: str, max_turns: int = 5) -> str:
        """
        运行 Agent 处理用户查询
        支持多轮工具调用
        """
        messages = [
            {"role": "system", "content": "你是一个有用的助手，可以使用工具来回答问题。"},
            {"role": "user", "content": user_query}
        ]
        
        print(f"\n📨 User: {user_query}")
        
        for turn in range(max_turns):
            print(f"\n🔄 Turn {turn + 1}")
            
            # 调用 LLM
            response = self.client.chat.completions.create(
                model="default",
                messages=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                temperature=0.7,
                max_tokens=512
            )
            
            assistant_message = response.choices[0].message
            
            # 检查是否有工具调用
            if assistant_message.tool_calls:
                print(f"   💭 Assistant wants to use tools")
                
                # 添加 assistant 的消息
                messages.append({
                    "role": "assistant",
                    "content": assistant_message.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {
                                "name": tc.function.name,
                                "arguments": tc.function.arguments
                            }
                        }
                        for tc in assistant_message.tool_calls
                    ]
                })
                
                # 执行所有工具调用
                for tool_call in assistant_message.tool_calls:
                    tool_result = self.execute_tool(tool_call)
                    messages.append(tool_result)
                    print(f"   📤 Tool result: {tool_result['content'][:100]}...")
            
            else:
                # 没有工具调用，直接返回结果
                final_answer = assistant_message.content
                print(f"\n✅ Final Answer: {final_answer}")
                
                messages.append({
                    "role": "assistant",
                    "content": final_answer
                })
                
                return final_answer
        
        print(f"\n⚠️ Reached max turns ({max_turns})")
        return "Max turns reached"


def main():
    """主函数 - 演示不同场景的工具调用"""
    
    agent = ToolAgent()
    
    # 测试场景
    test_queries = [
        "计算 123 + 456 等于多少？",
        "北京今天天气怎么样？",
        "什么是 Python 语言？",
        "如果我有 100 块钱，买了 3 瓶水每瓶 2 块，还剩多少钱？",
    ]
    
    # 从环境变量获取任务 ID，选择对应的查询
    task_id = int(os.getenv("AGENT_TASK_ID", "0"))
    query = test_queries[task_id % len(test_queries)]
    
    print(f"\n{'='*60}")
    print(f"🚀 Starting Tool Agent (Task {task_id})")
    print(f"{'='*60}")
    
    result = agent.run(query)
    
    print(f"\n{'='*60}")
    print(f"🏁 Agent finished")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
