
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict, NotRequired
from langgraph.graph import StateGraph, END, START

# 新增：导入 Supervisor 和四个专业 Agent
from agent.supervisor import supervisor_node

from agent.specialist_agents import (
    investigation_agent,
    evidence_agent,
    policy_agent,
    decision_agent
)

from config.settings import MAX_TOOL_ROUNDS
from agent.agent_loop import call_llm
from tools.tool_executor import execute_tool
from langgraph.checkpoint.sqlite import SqliteSaver


# ==================================================
# 新增：SQLite Checkpoint 持久化配置
# ==================================================

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Checkpoint 数据保存目录
CHECKPOINT_DIR = PROJECT_ROOT / "data"

# SQLite 数据库文件
CHECKPOINT_DB_PATH = CHECKPOINT_DIR / "agent_checkpoints.sqlite3"

# 全局数据库连接和工作流对象，避免重复创建
_checkpointer_connection = None
_checkpointer = None
_agent_graph = None

# ==================================================
# 1. 定义 Agent 工作流的状态结构
# ==================================================


class AgentState(TypedDict):
    # 保存整个对话过程，包括 system、user、assistant 和 tool 消息
    messages: List[Dict[str, Any]]

    # 记录已经执行的大模型调用轮数
    step: int

    # 保存 Agent 最终生成的答复
    final_answer: Optional[str]

    # 新增：记录当前执行模式
    workflow_mode: NotRequired[str]

    # ===== 新增：多 Agent 共享状态 =====
    
    # 新增：保存 Supervisor 分配给各 Agent 的任务清单
    agent_plan: NotRequired[List[Dict[str, Any]]]

    # 保存当前调查的案件编号
    case_id: NotRequired[str]

    # 保存案件的基础业务信息
    case_context: NotRequired[Dict[str, Any]]

    # 保存 Investigation Agent 的调查结果
    investigation_result: NotRequired[Dict[str, Any]]

    # 保存 Evidence Agent 的证据审查结果
    evidence_result: NotRequired[Dict[str, Any]]

    # 保存 Policy Agent 的平台规则检索结果
    policy_result: NotRequired[Dict[str, Any]]

    # 保存 Decision Agent 的综合研判结果
    decision_result: NotRequired[Dict[str, Any]]


# ==================================================
# 2. 定义 Agent 节点
# ==================================================


def agent_node(state: AgentState):

    # 获取当前对话历史
    messages = state["messages"]

    # 调用大模型，让模型决定回答用户还是调用工具
    assistant_message = call_llm(messages)

    # 复制对话历史，避免直接修改原状态
    updated_messages = list(messages)

    # 新增修改：无论是否调用工具，都保存大模型回复
    # 原来只在 tool_calls 存在时保存，现在最终答复也会保存
    updated_messages.append(
        assistant_message.model_dump(exclude_none=True)
    )

    # 将大模型调用轮数加一
    current_step = state["step"] + 1

    # 如果大模型决定调用工具
    if assistant_message.tool_calls:

        return {
            "messages": updated_messages,
            "step": current_step
        }

    # 如果没有工具调用，说明大模型已经生成最终答复
    return {
        "messages": updated_messages,
        "step": current_step,
        "final_answer": assistant_message.content or ""
    }


# ==================================================
# 3. 定义工具执行节点
# ==================================================

def tool_node(state: AgentState):

    # 获取当前对话历史
    messages = list(state["messages"])

    # 获取上一条 assistant 消息中的工具调用请求
    assistant_message = messages[-1]

    # 遍历大模型请求执行的工具
    for tool_call in assistant_message["tool_calls"]:

        # 获取工具名称
        tool_name = tool_call["function"]["name"]

        # 解析大模型传入的 JSON 参数
        arguments = json.loads(
            tool_call["function"]["arguments"]
        )

        # 根据工具名称和参数执行对应工具
        result = execute_tool(tool_name, arguments)

        # 输出工具执行结果，方便调试
        print("工具执行结果：", result)

        # 将工具执行结果添加到对话历史
        messages.append({
            "role": "tool",
            "tool_call_id": tool_call["id"],
            "content": json.dumps(
                result,
                ensure_ascii=False,
                default=str
            )
        })

    return {
        "messages": messages
    }


# ==================================================
# 4. 定义 Agent 节点之后的条件路由
# ==================================================

def route_after_agent(state: AgentState):

    # 如果已经有最终答复，结束工作流
    if state.get("final_answer") is not None:
        return "end"

    # 获取最新一条消息
    last_message = state["messages"][-1]

    # 如果大模型要求调用工具，进入工具执行节点
    if last_message.get("tool_calls"):
        return "tools"

    # 其他情况结束工作流
    return "end"

# ==================================================
# 5. 定义工具执行之后的条件路由
# ==================================================

def route_after_tools(state: AgentState):

    # 检查是否达到最大工具调用轮数
    if state["step"] >= MAX_TOOL_ROUNDS:
        return "end"

    # 未达到上限，返回 Agent 节点继续思考
    return "agent"

# 新增：根据执行模式选择工作流
def route_entry(state: AgentState):

    if state.get("workflow_mode") == "case_analysis":
        return "case_analysis"

    return "react"

# 新增：整理 Decision Agent 的结果，生成最终报告
def case_finalize_node(state: AgentState):

    decision = state.get("decision_result", {})
    analysis = decision.get("analysis", {})

    case_id = state.get("case_id", "未知")

    def format_items(items):

        if not items:
            return "- 暂无"

        if isinstance(items, list):
            return "\n".join(
                f"- {item}" for item in items
            )

        return f"- {items}"

    final_answer = f"""
# 案件初步研判报告：{case_id}

## 综合概述

{analysis.get("summary", "暂无")}

## 争议焦点

{format_items(analysis.get("disputed_issues"))}

## 初步研判

{analysis.get("preliminary_assessment", "暂无")}

## 处理建议

{format_items(analysis.get("recommendations"))}

## 人工审核

最终责任认定及退款决定须保留人工审核环节。
"""

    # 将最终答复写入对话历史
    messages = list(state.get("messages", []))

    messages.append({
        "role": "assistant",
        "content": final_answer
    })

    return {
        "messages": messages,
        "final_answer": final_answer
    }


# ==================================================
# 6. 创建并编译 Agent 工作流
# ==================================================


def build_agent_graph():

    global _checkpointer_connection
    global _checkpointer
    global _agent_graph

    # 如果工作流已经创建，直接复用
    if _agent_graph is not None:
        return _agent_graph

    # 创建数据库目录
    CHECKPOINT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # 建立 SQLite 数据库连接
    _checkpointer_connection = sqlite3.connect(
        str(CHECKPOINT_DB_PATH),
        check_same_thread=False
    )

    # 创建 SQLite Checkpointer
    _checkpointer = SqliteSaver(
        _checkpointer_connection
    )

    # 初始化 Checkpoint 数据表
    _checkpointer.setup()

    # 创建 LangGraph 状态图
    workflow = StateGraph(AgentState)

    # ==========================================
    # 1. 注册原有 ReAct 节点
    # ==========================================

    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tool_node)

    # ==========================================
    # 2. 注册新增多 Agent 节点
    # ==========================================

    workflow.add_node("supervisor", supervisor_node)

    workflow.add_node(
        "investigation",
        investigation_agent
    )

    workflow.add_node(
        "evidence",
        evidence_agent
    )

    workflow.add_node(
        "policy",
        policy_agent
    )

    workflow.add_node(
        "decision",
        decision_agent
    )

    workflow.add_node(
        "case_finalize",
        case_finalize_node
    )

    # ==========================================
    # 3. 设置统一入口
    # ==========================================

    workflow.add_conditional_edges(
        START,
        route_entry,
        {
            "react": "agent",
            "case_analysis": "supervisor"
        }
    )

    # ==========================================
    # 4. 原有 ReAct 工作流
    # ==========================================

    workflow.add_conditional_edges(
        "agent",
        route_after_agent,
        {
            "tools": "tools",
            "end": END
        }
    )

    workflow.add_conditional_edges(
        "tools",
        route_after_tools,
        {
            "agent": "agent",
            "end": END
        }
    )

    # ==========================================
    # 5. 新增多 Agent 协作工作流
    # ==========================================

    # Supervisor 完成任务规划后进入调查
    workflow.add_edge(
        "supervisor",
        "investigation"
    )

    # Investigation 完成后，Evidence 和 Policy 并行执行
    workflow.add_edge(
        "investigation",
        "evidence"
    )

    workflow.add_edge(
        "investigation",
        "policy"
    )

    # 等待 Evidence 和 Policy 都完成后进入 Decision
    workflow.add_edge(
        ["evidence", "policy"],
        "decision"
    )

    # Decision 完成后整理报告
    workflow.add_edge(
        "decision",
        "case_finalize"
    )

    workflow.add_edge(
        "case_finalize",
        END
    )

    # ==========================================
    # 6. 编译工作流
    # ==========================================

    _agent_graph = workflow.compile(
        checkpointer=_checkpointer
    )

    return _agent_graph