
import json
import re
from typing import Any, Dict, List

from agent.agent_loop import call_llm


# ==================================================
# 1. ToT 搜索参数
# ==================================================

# 每个节点最多生成三个子节点
TOT_BRANCH_WIDTH = 3

# 每一层最多保留两个节点
TOT_BEAM_WIDTH = 2

# 最大搜索深度
TOT_MAX_DEPTH = 3

# 最大上下文长度
MAX_CONTEXT_CHARS = 18000

# 节点评分权重
SCORE_WEIGHTS = {
    "fact_grounding": 0.30,
    "rule_applicability": 0.30,
    "logical_consistency": 0.25,
    "risk_control": 0.15
}


# ==================================================
# 2. 整理案件上下文
# ==================================================

def _format_context(messages: List[Dict[str, Any]]) -> str:

    context_parts = []

    for message in messages:

        role = message.get("role")
        content = message.get("content")

        if not content:
            continue

        if role == "system":
            context_parts.append(
                f"【系统约束】\n{content}"
            )

        elif role == "user":
            context_parts.append(
                f"【用户输入】\n{content}"
            )

        elif role == "tool":
            context_parts.append(
                f"【工具返回】\n{content}"
            )

    context = "\n\n".join(context_parts).strip()

    if not context:
        raise ValueError("ToT 搜索缺少案件上下文")

    if len(context) > MAX_CONTEXT_CHARS:
        context = (
            context[:2000]
            + "\n\n【中间上下文已截断】\n\n"      #截断方式：保留前面的2000字符+最末尾的字符
            + context[-(MAX_CONTEXT_CHARS - 2000):]
        )

    return context


# ==================================================
# 3. 解析大模型 JSON
# ==================================================

def _extract_json(content: str) -> Dict[str, Any]:

    if not content or not content.strip():
        raise ValueError("大模型没有返回有效内容")

    text = content.strip()

    text = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        text,
        flags=re.IGNORECASE | re.DOTALL
    )

    start = text.find("{")
    end = text.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("大模型返回内容中没有 JSON 对象")

    data = json.loads(text[start:end + 1])

    if not isinstance(data, dict):
        raise ValueError("ToT 返回结果必须是 JSON 对象")

    return data


# ==================================================
# 4. ToT 专用大模型调用
#  流程模拟：
#  第一次解析 _extract_json(...) 失败。
#  构造一组修正消息：
#  原来的系统提示词和用户提示词
#  模型的错误回复
#  一条要求只返回合法 JSON 的新指令
#  再调用一次大模型，请求修正格式。
#  第二次也通过 _extract_json(...) 解析
# ==================================================

def _call_json_llm(system_prompt: str, user_prompt: str):

    messages = [
        {
            "role": "system",
            "content": system_prompt
        },
        {
            "role": "user",
            "content": user_prompt
        }
    ]

    # 新增：关闭工具调用，只让模型生成或评价思维节点（只在本次调用大模型时关闭，agent其他调用不关闭）
    response = call_llm(
        messages,
        enable_tools=False
    )

    try:
        return _extract_json(response.content or "")

    except ValueError:

        # 新增：JSON 格式错误时，让模型重新修正一次
        repair_messages = messages + [
            {
                "role": "assistant",
                "content": response.content or ""
            },
            {
                "role": "user",
                "content": "请修正上一次输出，只返回合法 JSON 对象，不要添加解释。"
            }
        ]

        repaired_response = call_llm(
            repair_messages,
            enable_tools=False
        )

        return _extract_json(
            repaired_response.content or ""
        )


# ==================================================
# 5. 生成候选思维节点
# ==================================================

def _generate_candidates(
    context,
    active_nodes,
    depth,
    branch_width
):

    parent_payload = [
        {
            "parent_id": node["node_id"],
            "existing_path": node["path"]
        }
        for node in active_nodes
    ]

    system_prompt = """
你是 CommerceGuard 的 ToT 思维树候选生成器。

针对案件生成彼此有实质区别的分析路径。

要求：
1. 只能使用已知事实和规则。
2. 不得编造证据或规则。
3. 每个候选必须推进分析。
4. 不同候选应探索不同的事实解释、
   证据核验方向或规则适用路径。
5. 不得直接作出平台最终裁决。
6. 只返回合法 JSON，不输出 Markdown。
"""

    user_prompt = f"""
案件上下文：
{context}

当前搜索深度：
{depth}

需要扩展的父节点：
{json.dumps(parent_payload, ensure_ascii=False)}

请针对每个 parent_id 最多生成 {branch_width} 个不同的下一步思路。

严格按照以下结构返回：

{{
  "candidates": [
    {{
      "parent_id": "父节点编号",
      "thought": "下一步分析思路"
    }}
  ]
}}
"""

    data = _call_json_llm(
        system_prompt,
        user_prompt
    )

    raw_candidates = data.get("candidates")

    if not isinstance(raw_candidates, list):
        raise ValueError("候选生成结果缺少 candidates")

    valid_parent_ids = {
        node["node_id"] for node in active_nodes
    }

    parent_counts = {
        parent_id: 0 for parent_id in valid_parent_ids
    }

    seen_thoughts = set()
    candidates = []

    for item in raw_candidates:

        if not isinstance(item, dict):
            continue

        parent_id = item.get("parent_id")
        thought = item.get("thought")

        if parent_id not in valid_parent_ids:
            continue

        if not isinstance(thought, str) or not thought.strip():
            continue

        normalized = (parent_id, thought.strip())

        if normalized in seen_thoughts:
            continue

        if parent_counts[parent_id] >= branch_width:
            continue

        parent_counts[parent_id] += 1
        seen_thoughts.add(normalized)

        candidate_id = (
            f"D{depth}_{parent_id}_{parent_counts[parent_id]}"
        )

        candidates.append({
            "candidate_id": candidate_id,
            "parent_id": parent_id,
            "thought": thought.strip()
        })

    if not candidates:
        raise RuntimeError("没有生成有效候选思路")

    return candidates


# ==================================================
# 6. LLM 评价候选路径
# ==================================================

def _evaluate_candidates(
    context,
    candidates,
    parent_nodes
):

    #记录的是待评估的候选完整分析路径
    evaluation_payload = []

    for candidate in candidates:

        parent = parent_nodes[
            candidate["parent_id"]
        ]

        full_path = (
            parent["path"] + [candidate["thought"]]
        )

        evaluation_payload.append({
            "candidate_id": candidate["candidate_id"],
            "full_path": full_path
        })

    system_prompt = """
你是 CommerceGuard 的 ToT 路径评估器。

只能根据案件上下文评价路径，不得补造事实或规则。

对每条路径进行四项评分，范围均为 0～10：

1. fact_grounding：事实依据是否充分。
2. rule_applicability：规则适用是否合理。
3. logical_consistency：逻辑是否连贯。
4. risk_control：是否识别证据缺口、不确定性和人工审核边界。

分数越高，代表路径越可靠。

同时判断 is_terminal：
如果该路径已经形成充分的分析方向，继续扩展没有明显收益，则为 true。

只返回合法 JSON。
"""

    user_prompt = f"""
案件上下文：
{context}

待评价的完整候选路径：
{json.dumps(evaluation_payload, ensure_ascii=False)}

请评价所有 candidate_id。

返回格式：

{{
  "evaluations": [
    {{
      "candidate_id": "候选编号",
      "scores": {{
        "fact_grounding": 8,
        "rule_applicability": 8,
        "logical_consistency": 9,
        "risk_control": 9
      }},
      "reason": "评分理由",
      "is_terminal": false
    }}
  ]
}}
"""

    data = _call_json_llm(
        system_prompt,
        user_prompt
    )

    #从大模型返回的字典中取出 evaluations 字段（candidate_id）(scores)(is_terminal)
    raw_evaluations = data.get("evaluations")

    if not isinstance(raw_evaluations, list):
        raise ValueError("路径评估结果缺少 evaluations")

    expected_ids = {
        candidate["candidate_id"]
        for candidate in candidates
    }

    evaluations = {}

    for item in raw_evaluations:

        if not isinstance(item, dict):
            continue

        candidate_id = item.get("candidate_id")

        if candidate_id not in expected_ids:
            continue

        scores = item.get("scores")

        if not isinstance(scores, dict):
            raise ValueError(
                f"候选路径 {candidate_id} 缺少 scores"
            )

        validated_scores = {}

        for dimension in SCORE_WEIGHTS:

            value = scores.get(dimension)

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not 0 <= value <= 10
            ):
                raise ValueError(
                    f"{candidate_id} 的 {dimension} 评分无效"
                )

            validated_scores[dimension] = float(value)

        is_terminal = item.get("is_terminal", False)

        if not isinstance(is_terminal, bool):
            raise ValueError(
                f"{candidate_id} 的 is_terminal 必须为布尔值"
            )

        # 新增：程序按照固定权重计算综合评分
        total_score = sum(
            validated_scores[key] * weight
            for key, weight in SCORE_WEIGHTS.items()
        )

        evaluations[candidate_id] = {
            "scores": validated_scores,
            "total_score": round(total_score, 4),
            "reason": str(item.get("reason", "")),
            "is_terminal": is_terminal
        }

    missing_ids = expected_ids - set(evaluations)

    if missing_ids:
        raise ValueError(
            f"评估结果缺少候选节点：{sorted(missing_ids)}"
        )

    return evaluations


# ==================================================
# 7. ToT 核心搜索算法
# ==================================================

def run_tot_search(
    messages: List[Dict[str, Any]],
    branch_width=TOT_BRANCH_WIDTH,
    beam_width=TOT_BEAM_WIDTH,
    max_depth=TOT_MAX_DEPTH
):

    if not messages:
        raise ValueError("ToT 搜索 messages 不能为空")

    if branch_width < 2 or beam_width < 1 or max_depth < 1:
        raise ValueError("ToT 搜索参数不合法")

    context = _format_context(messages)

    # 根节点：尚未展开的案件初始状态
    beam = [
        {
            "node_id": "root",
            "path": [],
            "score": 0.0,
            "evaluation": {},
            "is_terminal": False
        }
    ]

    search_trace = []

    termination_reason = (
        f"达到最大搜索深度 {max_depth}"
    )

    # 按层进行广度优先扩展
    for depth in range(1, max_depth + 1):

        # 已满足终止条件的节点不再扩展
        active_nodes = [
            node for node in beam
            if not node["is_terminal"]
        ]

        if not active_nodes:
            termination_reason = "所有保留路径均满足终止条件"
            break

        parent_nodes = {
            node["node_id"]: node
            for node in active_nodes
        }

        # 第一步：生成候选节点
        candidates = _generate_candidates(
            context,
            active_nodes,
            depth,
            branch_width
        )

        # 第二步：评价候选路径
        evaluations = _evaluate_candidates(
            context,
            candidates,
            parent_nodes
        )

        expanded_nodes = []

        for candidate in candidates:

            parent = parent_nodes[
                candidate["parent_id"]
            ]

            evaluation = evaluations[
                candidate["candidate_id"]
            ]

            node = {
                "node_id": candidate["candidate_id"],
                "parent_id": candidate["parent_id"],
                "path": (
                    parent["path"] + [candidate["thought"]]
                ),
                "score": evaluation["total_score"],
                "evaluation": evaluation,
                "is_terminal": evaluation["is_terminal"]
            }

            expanded_nodes.append(node)

        # 第三步：保留之前已经终止的节点
        terminal_nodes = [
            node for node in beam
            if node["is_terminal"]
        ]

        candidate_pool = (
            expanded_nodes + terminal_nodes
        )

        # 第四步：根据评分排序
        candidate_pool.sort(
            key=lambda node: node["score"],
            reverse=True
        )

        # 第五步：Beam Search 剪枝
        next_beam = candidate_pool[:beam_width]   #保留评分最高的前 beam_width 个节点。

        selected_ids = {
            node["node_id"] for node in next_beam
        }

        # 保存搜索轨迹，记录哪些节点被剪枝
        for node in expanded_nodes:

            search_trace.append({
                "depth": depth,
                "node_id": node["node_id"],
                "parent_id": node["parent_id"],
                "thought": node["path"][-1],
                "score": node["score"],
                "evaluation": node["evaluation"],
                "selected": (
                    node["node_id"] in selected_ids
                )
            })

        beam = next_beam

        if not beam:
            termination_reason = "没有可保留的候选路径"
            break

    if not beam or not beam[0]["path"]:
        raise RuntimeError("ToT 未能形成有效分析路径")

    # 最终选择评分最高的完整路径
    beam.sort(
        key=lambda node: node["score"],
        reverse=True
    )

    best_node = beam[0]

    return {
        "algorithm": "BFS + Beam Search",

        "parameters": {
            "branch_width": branch_width,
            "beam_width": beam_width,
            "max_depth": max_depth
        },

        "best_path": best_node["path"],

        "best_score": best_node["score"],

        "best_evaluation": best_node["evaluation"],

        "alternatives": [
            {
                "path": node["path"],
                "score": node["score"],
                "evaluation": node["evaluation"]
            }
            for node in beam[1:]
        ],

        "search_trace": search_trace,

        "expanded_node_count": len(search_trace),

        "termination_reason": termination_reason
    }
