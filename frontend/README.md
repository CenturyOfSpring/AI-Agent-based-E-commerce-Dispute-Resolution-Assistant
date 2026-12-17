# CommerceGuard 前端工作台（React + TypeScript + Vite）

## 1. 环境要求
- Node.js 18.18+（建议 Node.js 20 LTS）
- npm
- 已能启动的 CommerceGuard FastAPI 后端

## 2. 安装依赖
在本目录打开终端：

```bash
npm install
```

## 3. 启动后端
在项目根目录（与 `api` 文件夹同级）打开一个终端：

```bash
python -m uvicorn api.server:app --host 127.0.0.1 --port 8000
```

确认 `http://127.0.0.1:8000/health` 可访问。

## 4. 启动前端
在 `frontend` 目录打开另一个终端：

```bash
npm run dev
```

浏览器访问 `http://127.0.0.1:5173`。

## 5. 接口连接方式
`vite.config.ts` 将：
- `POST /api/chat` 代理到 FastAPI `POST /chat`
- `GET /api/health` 代理到 FastAPI `GET /health`

因此本地开发阶段不需要额外配置 CORS。

请求体沿用当前后端约定：

```json
{
  "message": "请调查案件 CASE_001 的基本情况。",
  "thread_id": "CASE_001"
}
```

前端读取 `answer` 和 `thread_id`。后续追问继续使用同一个 `thread_id`，供 LangGraph Checkpointer 恢复会话状态。

## 6. 当前实现范围

已实现：
- React + TypeScript + Vite 工程
- 企业后台布局、导航和响应式样式
- 案件调查聊天工作台
- 调用现有 FastAPI `/chat`
- 多轮会话沿用 `thread_id`
- Markdown / GFM 表格展示
- FastAPI `/health` 状态检测
- Agent 工作流架构示意页

尚未实现：
- 历史案件列表与历史消息读取
- 实时 Agent 节点事件、工具调用轨迹
- 知识库文档上传、切片管理与检索调试 API
- RAG / Agent 评测 API
- 真实业务统计数据与权限管理

界面中标记为“示例数据”“待接入”的内容不是实时业务数据。

## 7. 构建检查
```bash
npm run build
```
构建产物位于 `dist` 目录。
