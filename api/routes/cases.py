from fastapi import APIRouter, HTTPException

from api.schemas.chat import ChatRequest, ChatResponse
from agent.agent_loop import run_agent


router = APIRouter(
    prefix="/cases",
    tags=["Cases"]
)


# 接收案件调查任务并调用多 Agent 工作流
@router.post("/{case_id}/investigations", response_model=ChatResponse)
def investigate_case(case_id: str, request: ChatRequest):

    # 检查案件编号是否为空
    if not case_id.strip():
        raise HTTPException(
            status_code=400,
            detail="case_id 不能为空"
        )

    # 检查会话 ID 是否为空
    if not request.thread_id.strip():
        raise HTTPException(
            status_code=400,
            detail="thread_id 不能为空"
        )

    # 检查 URL 中的案件编号与请求体中的案件编号是否一致
    if request.case_id and request.case_id != case_id:
        raise HTTPException(
            status_code=400,
            detail="URL 中的 case_id 与请求数据不一致"
        )

    # 调用原有 Agent 主入口执行多 Agent 案件调查
    answer = run_agent(
        user_input=request.message,
        thread_id=request.thread_id,
        workflow_mode="case_analysis",
        case_id=case_id
    )

    # 将最终研判报告封装成统一响应格式
    return ChatResponse(
        thread_id=request.thread_id,
        answer=answer
    )