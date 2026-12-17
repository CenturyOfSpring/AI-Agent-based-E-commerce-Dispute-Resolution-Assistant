import json

from tools.business_tools import (
    get_case,
    get_order,
    get_logistics,
    get_chat_history,
    get_product_snapshot,
    get_payment
)

# 使用原 specialist_agents.py 中的公共辅助函数
from agent.specialist_agents import (
    _get_case_id,
    _get_agent_task,
    _check_tool_result,
    _call_specialist_llm
)


# ==================================================
# Investigation Agent
# 负责调查案件事实
# ==================================================

def investigation_agent(state):

    case_id = _get_case_id(state)

    task = _get_agent_task(
        state,
        "investigation"
    )

    # 1. 查询案件
    case_data = _check_tool_result(
        get_case(case_id),
        "get_case"
    )

    order_id = case_data.get("order_id")

    if not order_id:
        raise ValueError("案件信息中缺少订单编号")

    # 2. 查询订单
    order_data = _check_tool_result(
        get_order(order_id),
        "get_order"
    )

    # 3. 查询物流
    logistics_data = _check_tool_result(
        get_logistics(order_id),
        "get_logistics"
    )

    # 4. 查询聊天记录
    chat_data = _check_tool_result(
        get_chat_history(case_id),
        "get_chat_history"
    )

    # 5. 查询商品快照
    product_data = _check_tool_result(
        get_product_snapshot(order_id),
        "get_product_snapshot"
    )

    # 6. 查询支付信息
    payment_data = _check_tool_result(
        get_payment(order_id),
        "get_payment"
    )

    # 整理原始调查数据
    source_data = {
        "case": case_data,
        "order": order_data,
        "logistics": logistics_data,
        "chat_history": chat_data,
        "product": product_data,
        "payment": payment_data
    }

    # 7. 让大模型整理案件事实
    system_prompt = """
你是 CommerceGuard 的 Investigation Agent。

你的职责是调查案件事实，而不是裁决案件。

要求：
1. 只使用提供的业务数据。
2. 区分已确认事实和双方主张。
3. 不得将买卖双方的主张当作已证实事实。
4. 不得编造缺失信息。
5. 指出尚待查明的问题。

只返回合法 JSON。
"""

    user_prompt = f"""
案件编号：{case_id}

调查任务：
{task}

业务查询结果：
{json.dumps(source_data, ensure_ascii=False, default=str)}

请返回：
{{
    "summary": "案件事实概述",
    "confirmed_facts": [],
    "buyer_claims": [],
    "seller_claims": [],
    "open_questions": []
}}
"""

    analysis = _call_specialist_llm(
        system_prompt,
        user_prompt
    )

    # 返回 Investigation Agent 的状态更新
    return {
        "case_context": case_data,
        "investigation_result": {
            "case_id": case_id,
            "source_data": source_data,
            "analysis": analysis
        }
    }