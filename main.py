import json
import os
from openai import OpenAI
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
from tools.tool_registry import TOOLS, TOOL_SCHEMAS
from tools.tool_executor import execute_tool
from agent.agent_loop import run_agent
from tools.business_tools import (
    get_case,
    get_order,
    get_logistics,
    get_chat_history,
    get_product_snapshot,
    get_payment,
    get_evidence
)

def main():
    user_input = """
    请调查案件 CASE_001：

    1. 查询案件基本信息、订单信息和物流信息。
    2. 查询买卖双方聊天记录及提交的证据。
    3. 分析双方证据的真实性、完整性和证明力。
    4. 检索抖音电商平台相关售后争议规则。
    5. 结合平台规则分析本案争议焦点、举证责任和处理依据。
    6. 指出关键证据缺口，并提出初步处理建议。

    请生成完整的案件调查报告(极简风）。
    """

    final_answer = run_agent(
    user_input=user_input,
    thread_id="case_test_001",
    workflow_mode="case_analysis",
    case_id="CASE_001"
    )

    print("\n大模型最终答复：")
    print(final_answer)


if __name__ == "__main__":
    main()