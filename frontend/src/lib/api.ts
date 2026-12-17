import type { ChatRequest, ChatResponse } from "../types";


// 统一解析 FastAPI 返回的错误信息
async function errorMessage(response: Response): Promise<string> {

  // 尝试读取后端返回的 JSON 错误信息
  const body = await response.json().catch(() => null);

  // 处理 HTTPException 返回的字符串错误
  if (body && typeof body.detail === "string") {
    return body.detail;
  }

  // 处理 Pydantic 参数校验错误
  if (body && Array.isArray(body.detail)) {
    return body.detail
      .map((item: { msg?: string }) => item.msg ?? "参数校验失败")
      .join("；");
  }

  // 使用 HTTP 状态码生成默认错误信息
  return `请求失败：HTTP ${response.status}`;
}


// 根据工作流模式向后端发送消息
export async function sendChatMessage(
  payload: ChatRequest
): Promise<ChatResponse> {

  let url: string;

  // 案件调查模式必须提供案件编号
  if (payload.workflow_mode === "case_analysis") {
    if (!payload.case_id?.trim()) {
      throw new Error("案件调查模式必须提供 case_id。");
    }

    // 构造多 Agent 案件调查接口地址
    url = `/api/v1/cases/${encodeURIComponent(payload.case_id)}/investigations`;

  } else {

    // 构造普通 ReAct 会话接口地址
    url = `/api/v1/conversations/${encodeURIComponent(payload.thread_id)}/messages`;
  }

  // 将用户消息通过 POST 请求发送给 FastAPI
  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(payload),
  });

  // 检查 HTTP 响应状态并处理请求错误
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }

  // 解析后端返回的 JSON 数据
  const data: unknown = await response.json();

  // 检查响应中是否包含合法的 answer 字段
  if (
    typeof data !== "object" ||
    data === null ||
    !("answer" in data) ||
    typeof data.answer !== "string"
  ) {
    throw new Error("接口响应格式不符合预期：缺少字符串 answer 字段。");
  }

  // 将响应数据转换成前端统一使用的格式
  return {
    thread_id:
      "thread_id" in data && typeof data.thread_id === "string"
        ? data.thread_id
        : payload.thread_id,
    answer: data.answer,
  };
}


// 检查 FastAPI 后端服务是否正常运行
export async function checkApiHealth(): Promise<boolean> {

  try {

    // 向后端健康检查接口发送 GET 请求
    const response = await fetch("/api/v1/health");

    // 根据 HTTP 响应状态判断后端是否正常
    return response.ok;

  } catch {

    // 网络异常或后端不可用时返回 false
    return false;
  }
}