
import json
import re

from agent.agent_loop import call_llm

# 导入现有业务工具
from tools.business_tools import (
    get_case,
    get_order,
    get_logistics,
    get_chat_history,
    get_product_snapshot,
    get_payment,
    get_evidence
)

# 导入现有 RAG 工具
from tools.rag_tools import search_policy_rules


# ==================================================
# 通用辅助函数
# ==================================================

# 获取案件编号
def _get_case_id(state):

    case_id = state.get("case_id")

    if not case_id:
        case_id = state.get("case_context", {}).get("case_id")

    # 如果 State 中没有案件编号，则从用户消息中提取
    if not case_id:
        for message in reversed(state.get("messages", [])):
            if message.get("role") == "user":
                match = re.search(
                    r"CASE_[A-Za-z0-9_-]+",
                    message.get("content", ""),
                    re.IGNORECASE
                )

                if match:
                    case_id = match.group(0)
                    break

    if not case_id:
        raise ValueError("无法获取案件编号")

    return case_id


# 获取 Supervisor 分配的任务
def _get_agent_task(state, agent_name):

    for item in state.get("agent_plan", []):

        if item.get("agent") == agent_name:
            return item.get("task", "")

    return "请根据当前案件信息完成专业分析。"


# 检查业务工具返回结果
def _check_tool_result(result, tool_name):

    if not isinstance(result, dict):
        raise TypeError(f"{tool_name} 返回结果格式错误")

    if result.get("error"):
        raise RuntimeError(
            f"{tool_name} 执行失败：{result['error']}"
        )

    return result


# 解析大模型返回的 JSON
def _parse_agent_json(content):

    if not content:
        raise ValueError("专业 Agent 没有返回内容")

    content = content.strip()

    # 兼容 Markdown JSON 代码块
    if content.startswith("```"):
        content = content.split("\n", 1)[-1]

        if content.endswith("```"):
            content = content[:-3]

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("专业 Agent 返回的不是有效 JSON")

    result = json.loads(content[start:end + 1])

    if not isinstance(result, dict):
        raise ValueError("专业 Agent 返回的数据必须是 JSON 对象")

    return result


# 调用大模型完成专业分析
def _call_specialist_llm(system_prompt, user_prompt):

    response = call_llm(
        [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        enable_tools=False
    )

    return _parse_agent_json(response.content)

# ==================================================
# Investigation Agent
# 转发至独立的案件调查模块
# ==================================================

def investigation_agent(state):

    from agent.case_analysis.investigation_agent import (
        investigation_agent as agent_function
    )

    return agent_function(state)


# ==================================================
# Evidence Agent
# 转发至独立的证据审查模块
# ==================================================

def evidence_agent(state):

    from agent.case_analysis.evidence_agent import (
        evidence_agent as agent_function
    )

    return agent_function(state)


# ==================================================
# Policy Agent
# 转发至独立的规则检索模块
# ==================================================

def policy_agent(state):

    from agent.case_analysis.policy_agent import (
        policy_agent as agent_function
    )

    return agent_function(state)


# ==================================================
# Decision Agent
# 转发至独立的综合研判模块
# ==================================================

def decision_agent(state):

    from agent.case_analysis.decision_agent import (
        decision_agent as agent_function
    )

    return agent_function(state)


# ==================================================
# 辅助函数：顺序执行四个专业 Agent
# 用于本阶段测试，暂不替代 LangGraph 调度
# ==================================================

def run_specialist_agents(state):

    # 复制输入 State，避免直接修改调用方原始字典
    current_state = dict(state)

    # 按照依赖顺序执行四个专业 Agent
    agents = [
        investigation_agent,
        evidence_agent,
        policy_agent,
        decision_agent
    ]

    for agent_function in agents:

        # 获取当前 Agent 的状态更新
        update = agent_function(current_state)

        # 合并更新，供下一个 Agent 使用
        current_state.update(update)

    return current_state
