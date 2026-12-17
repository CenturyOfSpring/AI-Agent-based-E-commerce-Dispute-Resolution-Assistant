from typing import Literal
from pydantic import BaseModel, Field


# 定义前端提交消息时需要的数据结构
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户输入的消息")
    thread_id: str = Field(..., min_length=1, description="会话唯一标识")
    workflow_mode: Literal["react", "case_analysis"] = Field(default="react", description="Agent 工作流模式")
    case_id: str | None = Field(default=None, description="案件编号")


# 定义后端返回给前端的数据结构
class ChatResponse(BaseModel):
    thread_id: str = Field(..., description="当前会话 ID")
    answer: str = Field(..., description="Agent 最终回答")