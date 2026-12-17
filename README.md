# CommerceGuard · 电商售后纠纷智能仲裁辅助系统

CommerceGuard 是一个面向电商售后纠纷的 AI Agent 应用，支持业务信息调查、证据分析、平台规则检索和初步研判，提供 React 可视化工作台与 FastAPI 接口。

项目使用模拟业务数据；模型输出为辅助意见，最终责任认定、退款及处罚决定由人工审核，不执行真实退款或处罚。

## 功能

- **ReAct 对话**：基于 Function Calling 选择并执行案件、订单、物流、支付、商品快照、聊天记录、证据和平台规则检索工具。
- **多 Agent 案件调查**：由 Supervisor 规划任务，组织 Investigation、Evidence、Policy、Decision 四个专业角色完成调查和报告汇总。
- **RAG 规则检索**：通过 PDF 文本提取、切片及向量化建设规则库，使用 ChromaDB 向量检索与 BM25 关键词检索，并通过 RRF 融合排序。
- **会话状态管理**：通过 LangGraph State 与 SQLite Checkpointer 保存工作流状态，使用 thread_id 区分会话。
- **前后端分离**：React + TypeScript 工作台通过 FastAPI 的版本化 RESTful 风格接口访问 Agent，支持普通对话和案件调查两种模式。

> 当前普通 ReAct 工作流支持模型自主选择工具；专业 Agent 采用分工明确的节点及预设工具流程。ToT 搜索为独立实验模块，不作为当前主工作流的必要环节。

## 技术栈

| 层级 | 技术 |
| --- | --- |
| 前端 | React、TypeScript、Vite |
| API | Python、FastAPI、Pydantic、Uvicorn |
| Agent | LangGraph、ReAct、Function Calling、Supervisor |
| 大模型 | DeepSeek（OpenAI 兼容 API） |
| RAG | BAAI/bge-m3、SiliconFlow、ChromaDB、jieba、BM25、RRF |
| 状态持久化 | SQLite Checkpointer |

## 系统架构

```mermaid
flowchart TD
    UI["React 工作台"] --> API["FastAPI /api/v1"]
    API --> Entry["run_agent · LangGraph"]
    Entry -->|普通对话| A["ReAct Agent"]
    A -->|需要工具| T["业务工具 / RAG"]
    T --> A
    A -->|无需工具| Result["最终回答"]
    Entry -->|案件调查| S["Supervisor"]
    S --> I["Investigation"]
    I --> E["Evidence"]
    I --> P["Policy"]
    E --> D["Decision"]
    P --> D
    D --> F["报告汇总"]
    F --> Result
    Entry -.状态持久化.-> DB["SQLite Checkpointer"]
    Result --> UI
```

## 项目结构

```text
CommerceGuard/
├── agent/            # Agent 工作流、会话状态与专业角色
├── api/              # FastAPI 应用、路由与请求响应模型
├── config/           # 模型及运行配置
├── data/             # 模拟业务数据
├── frontend/         # React + TypeScript 工作台
├── knowledge_base/   # 本地规则资料与向量索引（运行时准备）
├── prompts/          # Agent 提示词
├── rag/              # 文档处理与混合检索
├── tools/            # 工具注册、执行及业务查询
├── main.py
├── requirements.txt
├── .env.example
└── README.md
```

## 本地运行（Windows CMD）

### 1. 安装依赖

需要 Git、Python 3.12 和 Node.js/npm。克隆仓库后，在项目根目录运行：

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
cd frontend
npm ci
cd ..
```

前端依赖以 package.json 和 package-lock.json 为准。后端依赖以开发环境导出的 requirements.txt 为准。

### 2. 配置 API 密钥

准备自己的 DeepSeek API Key 与 SiliconFlow API Key，在启动后端的 CMD 中设置：

```bat
set "DEEPSEEK_API_KEY=你的DeepSeek密钥"
set "SILICONFLOW_API_KEY=你的SiliconFlow密钥"
```

.env.example 仅展示所需变量；当前 Python 项目从操作系统环境变量读取密钥，不会自动加载 .env。不要将真实密钥提交到 Git。

### 3. 建立本地规则知识库

为避免分发未经许可的规则文件及其派生数据，本仓库默认不包含原始 PDF、知识切片、向量文件或 ChromaDB 索引。请自行取得有权使用的平台规则 PDF，并放入下列目录：

```text
knowledge_base/raw/policies/
├── douyin/
└── tiktok_shop/
```

然后在项目根目录依次执行：

```bat
python -m rag.chunk_store
python -m rag.embedding_generator
python -m rag.vector_store
```

已拥有兼容的本地索引时可跳过重建。缺少索引或 Embedding 密钥时，规则检索与完整案件调查可能无法正常运行。

### 4. 启动后端

在已激活 Python 环境且设置密钥的 CMD 中运行：

```bat
python -m uvicorn api.server:app --host 127.0.0.1 --port 8000
```

- Swagger 文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/api/v1/health

### 5. 启动前端

另开一个 CMD，在项目根目录运行：

```bat
cd frontend
npm run dev
```

访问 Vite 终端显示的 Local 地址（默认 http://127.0.0.1:5173/）。

## API 接口

| 方法 | 路径 | 作用 |
| --- | --- | --- |
| GET | /api/v1/health | 服务健康检查 |
| POST | /api/v1/conversations/{thread_id}/messages | 普通 ReAct 对话 |
| POST | /api/v1/cases/{case_id}/investigations | 多 Agent 案件调查 |

案件调查请求示例（Swagger 文档中可直接测试）：

```json
{
  "message": "请调查案件 CASE_001 的基本事实、证据与争议焦点。",
  "thread_id": "demo_case_001",
  "workflow_mode": "case_analysis",
  "case_id": "CASE_001"
}
```

对应路径为 /api/v1/cases/CASE_001/investigations，返回 thread_id 和 answer。

## 演示场景

在前端选择 CASE_001，启动案件调查模式。系统围绕无线蓝牙耳机的质量争议，整理订单和物流信息、分析买卖双方提交的模拟证据、检索相关平台规则，并生成包含争议焦点和处理建议的报告。

## 当前范围

本项目已完成本地前后端联调，适用于学习及作品集展示；尚未完成公网部署、用户鉴权、生产数据接入及完整的人工审核执行系统。规则版本、证据真实性及具体适用性均需人工复核。

后续可补充专业 Agent 的自主工具选择、运行过程可观测性、评估测试集以及容器化部署。
