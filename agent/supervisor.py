
import json

from agent.agent_loop import call_llm


# ==================================================
# 1. 定义 Agent 执行顺序
# ==================================================

AGENT_ORDER = [
    "investigation",
    "evidence",
    "policy",
    "decision"
]


# ==================================================
# 2. 解析大模型返回的 JSON
# ==================================================

def parse_supervisor_response(content):

    if not content:
        raise ValueError("Supervisor 没有返回内容")

    content = content.strip()

    # 兼容 Markdown JSON 代码块
    if content.startswith("```"):
        content = content.split("\n", 1)[-1]

        if content.endswith("```"):
            content = content[:-3]

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Supervisor 返回内容不是有效 JSON")

    return json.loads(content[start:end + 1])


# ==================================================
# 3. Supervisor Agent 主函数
# ==================================================

def supervisor_node(state):

    # 获取当前案件信息
    case_id = state.get("case_id", "未知")

    case_context = state.get(
        "case_context", {}
    )

    # 获取用户最新提出的任务
    messages = state.get("messages", [])

    user_request = ""

    for message in reversed(messages):

        if message.get("role") == "user":
            user_request = message.get("content", "")
            break

    if not user_request:
        raise ValueError("Supervisor 未获取到用户任务")

    # 获取已经完成的工作结果
    existing_results = {
        "investigation": bool(
            state.get("investigation_result")
        ),
        "evidence": bool(
            state.get("evidence_result")
        ),
        "policy": bool(
            state.get("policy_result")
        ),
        "decision": bool(
            state.get("decision_result")
        )
    }

    # Supervisor 系统提示词
    system_prompt = """
你是 CommerceGuard 的 Supervisor Agent。

你的职责是理解案件调查任务，并将任务分配给不同的专业 Agent。

现有专业 Agent：

1. investigation：
负责调查案件基本信息、订单、物流和聊天记录。

2. evidence：
负责审查买家和卖家提交的证据，
分析真实性、完整性、关联性和证明力。

3. policy：
负责检索平台规则，分析相关规则及适用条件。

4. decision：
负责综合事实、证据和规则，形成初步研判及处理建议。

任务分配原则：

1. 根据案件情况安排各 Agent 的具体任务。
2. 不得编造案件信息。
3. 已经存在的调查结果应考虑复用。
4. Investigation 应先完成。
5. Evidence 和 Policy 依赖 Investigation 的结果。
6. Decision 必须在 Evidence 和 Policy 完成后执行。
7. Supervisor 只负责分配任务，不直接代替专业 Agent 分析案件。

必须为四个 Agent 分别生成任务。
只返回合法 JSON，不输出 Markdown。
"""

    # 构造任务规划请求
    user_prompt = f"""
案件编号：
{case_id}

用户任务：
{user_request}

案件现有信息：
{json.dumps(case_context, ensure_ascii=False, default=str)}

已有工作结果：
{json.dumps(existing_results, ensure_ascii=False)}

请为四个专业 Agent 分别制定具体任务。

返回格式：

{{
    "agent_plan": [
        {{
            "agent": "investigation",
            "task": "具体调查任务"
        }},
        {{
            "agent": "evidence",
            "task": "具体证据审查任务"
        }},
        {{
            "agent": "policy",
            "task": "具体规则检索任务"
        }},
        {{
            "agent": "decision",
            "task": "具体综合研判任务"
        }}
    ]
}}
"""

    # 新增：调用大模型生成任务分配计划
    # 关闭工具调用，避免 Supervisor 直接执行业务工具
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

    # 解析 Supervisor 返回结果
    result = parse_supervisor_response(
        response.content
    )

    raw_plan = result.get("agent_plan")

    if not isinstance(raw_plan, list):
        raise ValueError("Supervisor 没有生成有效任务清单")

    # 校验 Agent 任务分配
    plan_dict = {}

    for item in raw_plan:

        if not isinstance(item, dict):
            continue

        agent_name = item.get("agent")
        task = item.get("task")

        if agent_name not in AGENT_ORDER:
            continue

        if not isinstance(task, str) or not task.strip():
            continue

        if agent_name in plan_dict:
            raise ValueError(
                f"Agent {agent_name} 被重复分配任务"
            )

        plan_dict[agent_name] = task.strip()

    # 检查四个 Agent 是否都获得任务
    missing_agents = [
        name for name in AGENT_ORDER
        if name not in plan_dict
    ]

    if missing_agents:
        raise ValueError(
            f"以下 Agent 缺少任务：{missing_agents}"
        )

    # 程序统一确定执行顺序和依赖关系
    dependencies = {
        "investigation": [],
        "evidence": ["investigation"],
        "policy": ["investigation"],
        "decision": ["evidence", "policy"]
    }

    agent_plan = [
        {
            "agent": name,
            "task": plan_dict[name],
            "depends_on": dependencies[name]
        }
        for name in AGENT_ORDER
    ]

    # 返回任务计划，交给 LangGraph State 保存
    return {
        "agent_plan": agent_plan
    }
