import json

from tools.business_tools import get_evidence

from agent.specialist_agents import (
    _get_case_id,
    _get_agent_task,
    _check_tool_result,
    _call_specialist_llm
)


# ==================================================
# Evidence Agent
# 负责证据审查
# ==================================================

def evidence_agent(state):

    case_id = _get_case_id(state)

    task = _get_agent_task(
        state,
        "evidence"
    )

    investigation_result = state.get(
        "investigation_result"
    )

    if not investigation_result:
        raise RuntimeError(
            "Evidence Agent 必须等待 Investigation Agent 完成"
        )

    # 1. 查询案件证据
    evidence_data = _check_tool_result(
        get_evidence(case_id),
        "get_evidence"
    )

    # 2. 组织证据审查上下文
    context = {
        "investigation_result": investigation_result,
        "evidence_data": evidence_data
    }

    # 3. 调用大模型审查证据
    system_prompt = """
你是 CommerceGuard 的 Evidence Agent。

你的职责是审查案件证据。

重点分析：
1. 证据真实性
2. 证据完整性
3. 证据关联性
4. 证据证明力

要求：
1. 严格区分已核验、待核验和未提交。
2. 不得将待核验证据认定为真实证据。
3. 不得虚构视频、图片或检测报告的内容。
4. 不得仅凭证据描述推断证据真实性。
5. 明确指出证据缺口。

只返回合法 JSON。
"""

    user_prompt = f"""
案件编号：{case_id}

审查任务：
{task}

案件及证据数据：
{json.dumps(context, ensure_ascii=False, default=str)}

请返回：
{{
    "summary": "证据审查概述",
    "evidence_analysis": [],
    "evidence_gaps": [],
    "overall_assessment": "整体证据评价"
}}
"""

    analysis = _call_specialist_llm(
        system_prompt,
        user_prompt
    )

    return {
        "evidence_result": {
            "case_id": case_id,
            "source_data": evidence_data,
            "analysis": analysis
        }
    }