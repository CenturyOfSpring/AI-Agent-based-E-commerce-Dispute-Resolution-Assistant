import json

from tools.rag_tools import search_policy_rules

from agent.specialist_agents import (
    _get_case_id,
    _get_agent_task,
    _check_tool_result,
    _call_specialist_llm
)


# ==================================================
# Policy Agent
# 负责平台规则检索与分析
# ==================================================

def policy_agent(state):

    case_id = _get_case_id(state)

    task = _get_agent_task(
        state,
        "policy"
    )

    investigation_result = state.get(
        "investigation_result"
    )

    if not investigation_result:
        raise RuntimeError(
            "Policy Agent 必须等待 Investigation Agent 完成"
        )

    # 1. 获取案件事实
    case_data = investigation_result["source_data"]["case"]

    # 2. 确定检索平台
    platform = state.get("platform", "douyin")

    # 3. 构造 RAG 检索问题
    query = f"""
{task}

商品：{case_data.get('product_name', '')}
买家主张：{case_data.get('buyer_claim', '')}
卖家主张：{case_data.get('seller_statement', '')}

请重点检索商品质量问题、举证责任及退款处理规则。
"""

    # 4. 调用现有 RAG 工具
    policy_data = _check_tool_result(
        search_policy_rules(
            query=query,
            platform=platform
        ),
        "search_policy_rules"
    )

    if policy_data.get("result_count", 0) == 0:
        raise RuntimeError("没有检索到相关平台规则")

    # 5. 调用大模型分析检索结果
    system_prompt = """
你是 CommerceGuard 的 Policy Agent。

你的职责是分析平台规则。

要求：
1. 只能依据提供的规则正文分析。
2. 必须保留规则来源和条款信息。
3. 不得编造规则条款。
4. 说明规则适用条件。
5. 对存在适用争议的规则明确标注。
6. 不直接作出最终案件裁决。

只返回合法 JSON。
"""

    user_prompt = f"""
案件编号：{case_id}

规则分析任务：
{task}

案件事实：
{json.dumps(case_data, ensure_ascii=False, default=str)}

RAG 检索结果：
{json.dumps(policy_data, ensure_ascii=False, default=str)}

请返回：
{{
    "summary": "规则分析概述",
    "applicable_rules": [],
    "application_analysis": [],
    "uncertainties": []
}}
"""

    analysis = _call_specialist_llm(
        system_prompt,
        user_prompt
    )

    return {
        "policy_result": {
            "case_id": case_id,
            "platform": platform,
            "source_data": policy_data,
            "analysis": analysis
        }
    }