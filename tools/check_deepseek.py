"""最小工具调用验证，不打印 API Key 或响应中的配置。"""
import asyncio
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / 'source/backend'
os.chdir(BACKEND)
sys.path.insert(0, str(BACKEND))
from app.services.llm import get_llm
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool


@tool
def ping() -> str:
    """Return a connectivity test marker."""
    return 'ok'


async def main():
    try:
        model = get_llm(streaming=False).bind_tools([ping], tool_choice='required')
        reply = await model.ainvoke([HumanMessage(content='Call ping to test tool calling.')])
        verified = any(call.get('name') == 'ping' for call in reply.tool_calls)
        print({'deepseek_tool_call_verified': verified})
    except Exception as exc:
        print({'deepseek_tool_call_verified': False, 'error_type': type(exc).__name__})
        raise SystemExit(1)


if __name__ == '__main__':
    asyncio.run(main())
