from fastapi import APIRouter, HTTPException

from api.schemas.chat import ChatRequest, ChatResponse
from agent.agent_loop import run_agent

# 创建对话相关的路由分组，统一使用 /conversations 路径前缀，并在 API 文档中归类展示。
router = APIRouter(
    prefix="/conversations",
    tags=["Conversations"]
)


# 接收普通对话消息并调用 ReAct Agent
@router.post("/{thread_id}/messages", response_model=ChatResponse)
def send_message(thread_id: str, request: ChatRequest):

    # 检查 URL 中的会话 ID 与请求体中的会话 ID 是否一致
    if request.thread_id != thread_id:
        raise HTTPException(
            status_code=400,
            detail="URL 中的 thread_id 与请求数据不一致"
        )

    # 确保当前接口只处理普通 ReAct 对话
    if request.workflow_mode != "react":
        raise HTTPException(
            status_code=400,
            detail="该接口仅支持 react 模式，请使用案件调查接口"
        )

    # 调用原有 Agent 主入口执行 ReAct 工作流
    answer = run_agent(
        user_input=request.message,
        thread_id=thread_id,
        workflow_mode="react",
        case_id=None
    )

    # 将 Agent 返回结果封装成统一响应格式
    return ChatResponse(
        thread_id=thread_id,
        answer=answer
    )