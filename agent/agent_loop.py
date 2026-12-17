
from openai import OpenAI

from prompts.system_prompt import SYSTEM_PROMPT

from config.settings import (
    DEEPSEEK_API_KEY,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    THINKING_TYPE
)

from tools.tool_registry import TOOL_SCHEMAS


# ==================================================
# 1. 大模型调用函数
# ==================================================



def call_llm(messages, enable_tools=True):

    # 检查 DeepSeek API Key 是否存在
    if not DEEPSEEK_API_KEY:
        raise RuntimeError("未检测到 DEEPSEEK_API_KEY")

    # 创建 OpenAI 兼容客户端，连接 DeepSeek
    client = OpenAI(
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_BASE_URL
    )

    # 向大模型发送对话历史
    request_params = {
        "model": DEEPSEEK_MODEL,
        "messages": messages,
        "extra_body": {
            "thinking": {
                "type": THINKING_TYPE
            }
        }
    }

    # 新增：允许调用方控制是否启用工具
    # 原有 ReAct 调用默认开启工具，不影响原有功能
    # Supervisor 只负责任务规划，因此关闭工具调用
    if enable_tools:
        request_params["tools"] = TOOL_SCHEMAS
        request_params["tool_choice"] = "auto"

    # 调用大模型
    response = client.chat.completions.create(
        **request_params
    )

    # 返回大模型生成的消息
    return response.choices[0].message



# ==================================================
# 2. Agent 主入口
# ==================================================



def run_agent(
    user_input,
    thread_id="default",
    workflow_mode="react",
    case_id=None
):

    # 1. 检查输入
    if not user_input or not user_input.strip():
        raise ValueError("用户输入不能为空")

    if not thread_id or not str(thread_id).strip():
        raise ValueError("thread_id 不能为空")

    if workflow_mode not in ["react", "case_analysis"]:
        raise ValueError("不支持的工作流模式")

    if workflow_mode == "case_analysis" and not case_id:
        raise ValueError("案件调查模式必须传入 case_id")

    # 2. 创建工作流
    from agent.agent_graph import build_agent_graph

    agent_graph = build_agent_graph()

    # 3. 设置会话配置
    config = {
        "configurable": {
            "thread_id": str(thread_id).strip()
        }
    }

    # 4. 获取历史状态
    saved_state = agent_graph.get_state(config)

    saved_values = saved_state.values or {}
    saved_messages = saved_values.get("messages", [])

    saved_mode = saved_values.get("workflow_mode")
    saved_case_id = saved_values.get("case_id")

    # 判断是否为同一工作流、同一案件
    same_workflow = (
        saved_mode == workflow_mode
        and (
            workflow_mode != "case_analysis"
            or saved_case_id == case_id
        )
    )

    # 5. 处理对话历史
    if saved_messages and same_workflow:

        messages = list(saved_messages)

        messages.append({
            "role": "user",
            "content": user_input
        })

    else:

        messages = []

        # 普通 ReAct 模式需要系统提示词
        if workflow_mode == "react":
            messages.append({
                "role": "system",
                "content": SYSTEM_PROMPT
            })

        messages.append({
            "role": "user",
            "content": user_input
        })

    # 6. 初始化工作流状态
    initial_state = {
        "messages": messages,
        "step": 0,
        "final_answer": None,
        "workflow_mode": workflow_mode,
        "case_id": case_id
    }

    # 新工作流或新案件，清理旧案件结果
    if not same_workflow:

        initial_state.update({
            "agent_plan": [],
            "case_context": {},
            "investigation_result": {},
            "evidence_result": {},
            "policy_result": {},
            "decision_result": {}
        })

    # 7. 执行 LangGraph
    result = agent_graph.invoke(
        initial_state,
        config=config
    )

    # 8. 获取最终答复
    final_answer = result.get("final_answer")

    if final_answer is None:
        return "任务未能生成最终答复，请检查工作流执行状态。"

    return final_answer
