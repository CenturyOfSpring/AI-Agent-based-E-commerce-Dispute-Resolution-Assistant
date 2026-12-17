export type WorkflowMode = "react" | "case_analysis";

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: Date;
};

export type ChatRequest = {
  message: string;
  thread_id: string;
  workflow_mode: WorkflowMode;
  case_id?: string;
};

export type ChatResponse = {
  thread_id: string;
  answer: string;
};
