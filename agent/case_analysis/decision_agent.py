import json

from agent.specialist_agents import (
    _get_case_id,
    _get_agent_task,
    _call_specialist_llm
)


# ==================================================
# Decision Agent
# 负责综合研判
# ==================================================

def decision_agent(state):

    case_id = _get_case_id(state)

    task = _get_agent_task(
        state,
        "decision"
    )

    # 1. 获取前三个 Agent 的工作结果
    investigation_result = state.get(
        "investigation_result"
    )

    evidence_result = state.get(
        "evidence_result"
    )

    policy_result = state.get(
        "policy_result"
    )

    # 2. 检查前序 Agent 是否完成
    if not all([
        investigation_result,
        evidence_result,
        policy_result
    ]):
        raise RuntimeError(
            "Decision Agent 等待前序专业 Agent 完成"
        )

    # 3. 汇总分析上下文
    context = {
        "investigation": investigation_result,
        "evidence": evidence_result,
        "policy": policy_result
    }

    # 4. 调用大模型综合研判
    system_prompt = """
你是 CommerceGuard 的 Decision Agent。

你的职责是综合案件事实、证据审查和平台规则，
形成初步研判及处理建议。

要求：
1. 不得编造案件事实或平台规则。
2. 区分已确认事实和模型推断。
3. 充分考虑证据缺口。
4. 明确说明适用规则及其依据。
5. 对存在争议的问题标注不确定性。
6. 不得将初步研判表述为最终裁决。
7. 最终责任认定和退款决定必须保留人工审核。

只返回合法 JSON。
"""

    user_prompt = f"""
案件编号：{case_id}

综合研判任务：
{task}

前三个 Agent 的工作结果：
{json.dumps(context, ensure_ascii=False, default=str)}

请返回：
{{
    "summary": "综合研判概述",
    "disputed_issues": [],
    "preliminary_assessment": "初步研判",
    "recommendations": [],
    "requires_human_review": true
}}
"""

    analysis = _call_specialist_llm(
        system_prompt,
        user_prompt
    )

    return {
        "decision_result": {
            "case_id": case_id,
            "analysis": analysis
        }
    }