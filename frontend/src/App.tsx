import { useEffect, useRef, useState, type FormEvent } from "react";
import type { LucideIcon } from "lucide-react";
import {
  Activity, ArrowDown, ArrowUpRight, BookOpen, Bot, BriefcaseBusiness,
  ChevronDown, CircleHelp, Database, FileSearch, FileText, Gauge,
  LayoutDashboard, Menu, MessageSquare, MoreHorizontal, Network, Plus, Search,
  Send, ShieldCheck, Sparkles, Workflow, X, Zap,
} from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { checkApiHealth, sendChatMessage } from "./lib/api";
import type { ChatMessage, WorkflowMode } from "./types";

type Page = "overview" | "cases" | "workflow" | "knowledge" | "evaluation" | "system";
const nav = [
  { id: "overview", label: "总览仪表盘", icon: LayoutDashboard, group: "工作空间" },
  { id: "cases", label: "案件调查", icon: BriefcaseBusiness, group: "工作空间" },
  { id: "workflow", label: "Agent 工作流", icon: Workflow, group: "AI 能力" },
  { id: "knowledge", label: "知识库管理", icon: Database, group: "AI 能力" },
  { id: "evaluation", label: "评测中心", icon: Gauge, group: "AI 能力" },
  { id: "system", label: "系统监控", icon: Activity, group: "系统" },
] as const;

const welcome: ChatMessage = {
  id: "welcome", role: "assistant",
  content: "你好，我是 **CommerceGuard** 电商售后纠纷调查与研判 Agent。\n\n你可以输入案件编号并描述调查任务，例如：\n\n`请调查案件 CASE_001 的基本情况，并分析买家提交的证据。`\n\n后续追问会沿用当前会话的 `thread_id`。",
  createdAt: new Date(),
};
const uid = () => `${Date.now()}-${Math.random().toString(16).slice(2)}`;

export default function App() {
  const [page, setPage] = useState<Page>("cases");
  const [caseId, setCaseId] = useState("CASE_001");
  const [threadId, setThreadId] = useState("CASE_001");
  const [workflowMode, setWorkflowMode] = useState<WorkflowMode>("case_analysis");
  const [messages, setMessages] = useState<ChatMessage[]>([welcome]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [error, setError] = useState("");
  const [mobileOpen, setMobileOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const handleNavigation = (event: Event) => {
      const nextPage = (event as CustomEvent<Page>).detail;
      if (nextPage) setPage(nextPage);
    };
    window.addEventListener("cg-page", handleNavigation);
    return () => window.removeEventListener("cg-page", handleNavigation);
  }, []);

  useEffect(() => {
    checkApiHealth().then(setApiOnline);
    const timer = window.setInterval(() => checkApiHealth().then(setApiOnline), 30000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, sending]);

  const title = nav.find((item) => item.id === page)?.label ?? "工作台";
  const quickPrompts = workflowMode === "case_analysis"
    ? [
      "请调查案件 CASE_001 的基本情况。",
      "结合刚才的案件信息，买家提交了什么证据？",
      "结合平台规则分析本案的举证责任和处理建议。",
    ]
    : [
      "请介绍一下你的能力和当前可以使用的工具。",
      "请解释一下 ReAct Agent 的执行流程。",
      "请帮我分析一个 Python 编程问题。",
    ];

  function newSession() {
    const id = `CASE_${new Date().toISOString().replace(/[-:TZ.]/g, "").slice(0, 14)}`;
    setCaseId(id);
    setThreadId(id);
    setMessages([{ id: uid(), role: "assistant", content: `已创建会话 **${id}**。请描述需要调查的纠纷。`, createdAt: new Date() }]);
    setError("");
    setPage("cases");
  }

  function switchWorkflowMode(nextMode: WorkflowMode) {
    if (nextMode === workflowMode || sending) return;

    // 每种模式使用独立 thread_id，避免复用另一种模式的对话状态。
    const nextThreadId = `THREAD_${uid()}`;
    setWorkflowMode(nextMode);
    setThreadId(nextThreadId);
    setMessages([{
      id: uid(),
      role: "assistant",
      content: nextMode === "case_analysis"
        ? "已切换到 **多 Agent 案件调查模式**。请输入需要调查的案件任务。"
        : "已切换到 **ReAct 普通对话模式**。请输入你的问题。",
      createdAt: new Date(),
    }]);
    setDraft("");
    setError("");
  }

  async function sendMessage(event?: FormEvent, preset?: string) {
    event?.preventDefault();
    const content = (preset ?? draft).trim();
    if (!content || sending) return;
    if (workflowMode === "case_analysis" && !caseId.trim()) {
      setError("多 Agent 案件调查模式需要填写案件编号。");
      return;
    }
    setMessages((current) => [...current, { id: uid(), role: "user", content, createdAt: new Date() }]);
    setDraft("");
    setError("");
    setSending(true);
    try {
      const result = await sendChatMessage({
        message: content,
        thread_id: threadId,
        workflow_mode: workflowMode,
        case_id: workflowMode === "case_analysis" ? caseId.trim() : undefined,
      });
      setThreadId(result.thread_id);
      setMessages((current) => [...current, {
        id: uid(), role: "assistant", content: result.answer, createdAt: new Date(),
      }]);
    } catch (e) {
      setError(`${e instanceof Error ? e.message : "未知错误"}。请确认 FastAPI 已启动，并检查 /chat 接口。`);
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }

  return <div className="shell">
    {mobileOpen && <button className="scrim" aria-label="关闭导航" onClick={() => setMobileOpen(false)} />}
    <aside className={`sidebar ${mobileOpen ? "open" : ""}`}>
      <div className="brand">
        <div className="brand-icon"><ShieldCheck size={22} /></div>
        <div><b>CommerceGuard</b><small>AI DISPUTE INTELLIGENCE</small></div>
        <button className="mobile-close" onClick={() => setMobileOpen(false)}><X size={18} /></button>
      </div>
      <button className="workspace-switch">
        <span className="workspace-logo">CG</span><span><b>纠纷研判工作区</b><small>个人工作空间</small></span><ChevronDown size={15} />
      </button>
      {["工作空间", "AI 能力", "系统"].map((group) => <div className="nav-group" key={group}>
        <label>{group}</label>
        {nav.filter((item) => item.group === group).map((item) => {
          const Icon = item.icon;
          return <button key={item.id} className={`nav-item ${page === item.id ? "active" : ""}`} onClick={() => { setPage(item.id); setMobileOpen(false); }}>
            <Icon size={18} /><span>{item.label}</span>{item.id === "cases" && <i />}
          </button>;
        })}
      </div>)}
      <div className="sidebar-bottom">
        <div className="sidebar-api"><span className={`dot ${apiOnline ? "green" : apiOnline === false ? "red" : ""}`} />API 服务<strong>{apiOnline === null ? "检测中" : apiOnline ? "已连接" : "未连接"}</strong></div>
        <div className="profile"><span className="profile-avatar">U</span><span><b>项目开发者</b><small>本地开发环境</small></span><MoreHorizontal size={18} /></div>
      </div>
    </aside>

    <main className="main">
      <header className="topbar">
        <div className="top-left">
          <button className="mobile-menu" onClick={() => setMobileOpen(true)}><Menu size={20} /></button>
          <span>CommerceGuard</span><i>/</i><b>{title}</b>
        </div>
        <div className="top-right">
          <span className={`connection ${apiOnline ? "ok" : apiOnline === false ? "bad" : ""}`}><span className="dot" />{apiOnline === null ? "检测服务中" : apiOnline ? "后端服务正常" : "后端未连接"}</span>
          <CircleHelp size={18} />
        </div>
      </header>

      {page === "cases" ? <div className="content workspace-page">
        <div className="page-heading">
          <div><label>CASE INVESTIGATION</label><h1>案件调查工作台</h1><p>与 Agent 多轮协作，调查案件事实、审查证据并形成研判建议。</p></div>
          <button className="primary" onClick={newSession}><Plus size={16} />新建会话</button>
        </div>
        <div className="workspace-grid">
          <section className="panel case-list">
            <div className="panel-title"><div><b>案件会话</b><small>当前工作区</small></div><Search size={16} /></div>
            <div className="case-entry"><span className="case-file"><FileText size={17} /></span><span><b>{caseId}</b><small>商品质量纠纷</small><em>当前会话</em></span><i /></div>
            <div className="empty-cases"><BriefcaseBusiness size={21} /><span>其他案件接入后将在此显示</span></div>
            <div className="thread-id"><small>会话 ID</small><code>{threadId}</code></div>
          </section>

          <section className="panel chat-panel">
            <div className="chat-head">
              <div className="agent-avatar"><Bot size={20} /></div>
              <div><b>CommerceGuard Agent</b><small><i />多轮对话已就绪</small></div>
              <span className="agent-tag"><Sparkles size={13} />Agent 助手</span>
            </div>
            <div className="chat-meta">
              <label>
                案件编号
                <input value={caseId} onChange={(event) => setCaseId(event.target.value)} />
              </label>
              <label>
                平台
                <b>抖音电商</b>
              </label>
              <label className="mode-field">
                运行模式
                <select
                  className="mode-select"
                  value={workflowMode}
                  disabled={sending}
                  onChange={(event) => switchWorkflowMode(event.target.value as WorkflowMode)}
                >
                  <option value="react">ReAct 普通对话</option>
                  <option value="case_analysis">多 Agent 案件调查</option>
                </select>
              </label>
            </div>
            <div className="messages">
              {messages.map((message) => <article key={message.id} className={`message ${message.role}`}>
                {message.role === "assistant" && <span className="message-icon"><Bot size={17} /></span>}
                <div className="message-inner">
                  <div className="message-author">{message.role === "assistant" ? "CommerceGuard" : "我"} <time>{message.createdAt.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}</time></div>
                  <div className="bubble">{message.role === "assistant"
                    ? <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown></div>
                    : <p>{message.content}</p>}</div>
                </div>
                {message.role === "user" && <span className="user-icon">U</span>}
              </article>)}
              {sending && <article className="message assistant"><span className="message-icon"><Bot size={17} /></span><div className="message-inner"><div className="message-author">CommerceGuard <time>正在处理</time></div><div className="bubble typing"><i /><i /><i />Agent 正在执行任务…</div></div></article>}
              <div ref={bottomRef} />
            </div>
            {error && <div className="error"><X size={15} />{error}</div>}
            {messages.length === 1 && <div className="quick-prompts"><small>试试这样提问</small>
              {quickPrompts.map((prompt) =>
                <button key={prompt} onClick={() => sendMessage(undefined, prompt)} disabled={sending}><Sparkles size={12} />{prompt}</button>)}
            </div>}
            <form className="composer" onSubmit={(e) => sendMessage(e)}>
              <textarea ref={inputRef} value={draft} onChange={(e) => setDraft(e.target.value)} rows={2}
                placeholder="输入案件调查任务或继续追问…（Enter 发送，Shift + Enter 换行）"
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); } }} />
              <div><span><Zap size={13} />通过 FastAPI /chat 调用 {workflowMode === "react" ? "ReAct Agent" : "多 Agent 工作流"}</span><button className="send" type="submit" disabled={!draft.trim() || sending}>{sending ? "处理中…" : "发送"}<Send size={14} /></button></div>
            </form>
          </section>

          <aside className="panel case-context">
            <div className="panel-title"><div><b>案件信息</b><small>辅助信息面板</small></div><MoreHorizontal size={17} /></div>
            <section><h3>案件概况 <em>示例数据</em></h3>
              <Fact label="案件编号" value={caseId} /><Fact label="订单编号" value="ORDER_001" /><Fact label="商品名称" value="无线蓝牙耳机" /><Fact label="订单金额" value="¥299.00" /><Fact label="纠纷类型" value="商品质量问题" />
            </section>
            <section><h3>证据状态 <em>示例数据</em></h3>
              <Evidence icon={FileSearch} title="EV_001 · 买家视频" desc="左耳无声问题视频" tag="待核验" />
              <Evidence icon={FileText} title="EV_002 · 卖家检测报告" desc="尚未提交" tag="未提交" />
            </section>
            <section><h3>工作流节点</h3>
              {["Supervisor 任务规划", "Investigation 调查", "Evidence 证据审查", "Policy 规则检索", "Decision 综合研判"].map((s, i) => <div className="mini-step" key={s}><span>{i + 1}</span>{s}<em>待运行</em></div>)}
              <p className="context-note">当前后端尚未返回节点事件，这里仅展示架构，不代表实时执行状态。</p>
            </section>
          </aside>
        </div>
      </div> : page === "overview" ? <Overview onCases={() => setPage("cases")} onNew={newSession} />
        : page === "workflow" ? <WorkflowPage />
          : page === "knowledge" ? <Placeholder icon={Database} title="知识库管理" desc="管理平台规则文档，并查看切片、索引与检索来源。" items={["文档上传与解析", "切片与元数据查看", "BM25 / 向量检索结果", "RRF 融合排名与来源追溯"]} />
            : page === "evaluation" ? <Placeholder icon={Gauge} title="Agent 与 RAG 评测中心" desc="通过可复现的测试集评估检索质量、工具调用表现和任务完成效果。" items={["测试问题集管理", "Recall@K、MRR 等检索指标", "Agent 工具调用成功率", "响应耗时与 Token 消耗"]} />
              : <SystemPage apiOnline={apiOnline} />}
    </main>
  </div>;
}

function Fact({ label, value }: { label: string; value: string }) {
  return <div className="fact"><span>{label}</span><b>{value}</b></div>;
}
function Evidence({ icon: Icon, title, desc, tag }: { icon: LucideIcon; title: string; desc: string; tag: string }) {
  return <div className="evidence"><span><Icon size={15} /></span><div><b>{title}</b><small>{desc}</small></div><em>{tag}</em></div>;
}

function Overview({ onCases, onNew }: { onCases: () => void; onNew: () => void }) {
  return <div className="content">
    <div className="page-heading"><div><label>OVERVIEW</label><h1>总览仪表盘</h1><p>查看纠纷调查工作区与 AI 能力模块。</p></div><button className="primary" onClick={onNew}><Plus size={16} />新建案件会话</button></div>
    <div className="hero"><div><small><Sparkles size={13} /> AI DISPUTE INTELLIGENCE</small><h2>让电商纠纷调查更清晰、更高效。</h2><p>通过 Agent 协作、证据分析与平台规则检索，辅助完成售后争议研判。</p><button onClick={onCases}>进入案件调查 <ArrowUpRight size={15} /></button></div><div className="hero-art"><div><ShieldCheck size={42} /></div><Bot /><Database /><Workflow /></div></div>
    <div className="section-title"><div><h2>工作区概况</h2><p>真实业务统计接口尚未接入，以下展示模块状态。</p></div></div>
    <div className="stats">
      <Stat icon={BriefcaseBusiness} label="案件管理" value="已搭建" note="支持进入案件对话工作台" />
      <Stat icon={Bot} label="Agent 对话" value="已接入" note="调用现有 FastAPI /chat" />
      <Stat icon={Database} label="RAG 知识库" value="待接入" note="需要文档管理与检索 API" />
      <Stat icon={Gauge} label="评测中心" value="待接入" note="需要评测数据与指标 API" />
    </div>
    <div className="section-title"><div><h2>核心能力入口</h2><p>按业务流程进入不同模块。</p></div></div>
    <div className="features">
      <Feature icon={MessageSquare} title="案件调查工作台" desc="多轮对话、案件调查与报告展示。" onClick={onCases} />
      <Feature icon={Workflow} title="Agent 工作流" desc="查看 Supervisor、专业 Agent 与工具协作结构。" onClick={() => window.dispatchEvent(new CustomEvent("cg-page", { detail: "workflow" }))} />
      <Feature icon={BookOpen} title="RAG 知识库" desc="管理平台规则文档与混合检索结果。" onClick={() => window.dispatchEvent(new CustomEvent("cg-page", { detail: "knowledge" }))} />
    </div>
  </div>;
}
function Stat({ icon: Icon, label, value, note }: { icon: LucideIcon; label: string; value: string; note: string }) {
  return <div className="stat"><span><Icon size={18} /></span><small>{label}</small><b>{value}</b><em>{note}</em></div>;
}
function Feature({ icon: Icon, title, desc, onClick }: { icon: LucideIcon; title: string; desc: string; onClick: () => void }) {
  return <button className="feature" onClick={onClick}><span><Icon size={19} /></span><b>{title}</b><p>{desc}</p><em>查看模块 <ArrowUpRight size={13} /></em></button>;
}

function WorkflowPage() {
  const agents = [
    ["Supervisor", "任务规划与依赖编排", "拆解用户目标，生成专业 Agent 任务计划。"],
    ["Investigation Agent", "案件事实调查", "收集订单、物流、支付与双方沟通信息。"],
    ["Evidence Agent", "证据审查", "分析证据真实性、完整性、关联性与证明力。"],
    ["Policy Agent", "平台规则检索", "调用 RAG 检索规则并分析适用条件。"],
    ["Decision Agent", "综合研判", "综合事实、证据和规则形成初步意见。"],
  ];
  return <div className="content">
    <div className="page-heading"><div><label>AGENT ORCHESTRATION</label><h1>Agent 工作流</h1><p>展示当前多 Agent 协作架构；此页面不是实时执行追踪。</p></div><span className="view-tag"><i />架构视图</span></div>
    <div className="workflow-intro"><Network size={21} /><div><b>Supervisor → 专业 Agent 团队 → 综合研判</b><small>专业 Agent 在各自职责范围内规划任务并通过工具完成工作。</small></div></div>
    <div className="flow-canvas">
      <div className="flow-node supervisor"><Bot /><div><b>Supervisor</b><small>任务规划 / Agent 调度</small></div><em>规划器</em></div>
      <div className="flow-arrow"><ArrowDown size={17} /></div>
      <div className="agent-nodes">{agents.slice(1, 4).map((a) => <div className="flow-node" key={a[0]}><Bot /><div><b>{a[0]}</b><small>{a[1]}</small></div></div>)}</div>
      <div className="flow-arrow"><ArrowDown size={17} /><small>结果汇总</small></div>
      <div className="flow-node decision"><Sparkles /><div><b>Decision Agent</b><small>综合事实、证据与规则，形成研判建议</small></div><em>综合研判</em></div>
    </div>
    <div className="section-title"><div><h2>Agent 职责分工</h2><p>每个 Agent 的职责边界。</p></div></div>
    <div className="agent-cards">{agents.map((a, i) => <div className="agent-card" key={a[0]}><small>0{i + 1}</small><b>{a[0]}</b><strong>{a[1]}</strong><p>{a[2]}</p></div>)}</div>
    <div className="notice"><CircleHelp size={17} /><p><b>关于实时执行轨迹：</b>目前 `/chat` 只返回最终 `answer` 和 `thread_id`。要展示真实节点耗时、工具名称及输入输出，需要后端增加 LangGraph stream / execution events 接口。</p></div>
  </div>;
}

function Placeholder({ icon: Icon, title, desc, items }: { icon: LucideIcon; title: string; desc: string; items: string[] }) {
  return <div className="content">
    <div className="page-heading"><div><label>AI CAPABILITIES</label><h1>{title}</h1><p>{desc}</p></div><span className="view-tag muted">规划中</span></div>
    <div className="placeholder"><span><Icon size={27} /></span><h2>模块入口已预留</h2><p>当前优先完成核心案件调查闭环。此模块将在后续阶段连接真实后端能力。</p></div>
    <div className="section-title"><div><h2>计划支持的功能</h2><p>以下是后续接入范围，不代表功能已经实现。</p></div></div>
    <div className="planned">{items.map((item, i) => <div key={item}><small>0{i + 1}</small><b>{item}</b><em>待开发</em></div>)}</div>
  </div>;
}

function SystemPage({ apiOnline }: { apiOnline: boolean | null }) {
  const status = apiOnline === null ? "检测中" : apiOnline ? "正常" : "未连接";
  return <div className="content">
    <div className="page-heading"><div><label>SYSTEM HEALTH</label><h1>系统监控</h1><p>查看前端当前能够检测到的服务状态。</p></div><span className="view-tag">本地环境</span></div>
    <div className="system-grid">
      <SystemCard title="FastAPI 服务" value={apiOnline ? "Connected" : apiOnline === false ? "Disconnected" : "Checking…"} status={status} good={!!apiOnline} desc="通过 GET /health 检查本地后端可用性。" />
      <SystemCard title="前端应用" value="Vite + React" status="正常" good desc="当前运行于本地开发服务器。" />
      <SystemCard title="Agent 执行追踪" value="未暴露事件接口" status="待接入" desc="需要后端提供节点事件与工具调用日志。" />
      <SystemCard title="业务数据库监控" value="未接入" status="待接入" desc="后续增加数据库健康检查和连接池指标。" />
    </div>
  </div>;
}
function SystemCard({ title, value, status, good, desc }: { title: string; value: string; status: string; good?: boolean; desc: string }) {
  return <div className="system-card"><div><b>{title}</b><em className={good ? "good" : ""}>{status}</em></div><strong>{value}</strong><p>{desc}</p></div>;
}
