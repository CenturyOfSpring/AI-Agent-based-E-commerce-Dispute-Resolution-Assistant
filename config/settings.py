import os


# DeepSeek API 配置
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

DEEPSEEK_BASE_URL = "https://api.deepseek.com"

DEEPSEEK_MODEL = "deepseek-flash"


# Agent 运行配置
MAX_TOOL_ROUNDS = 5


# 大模型思考模式
THINKING_TYPE = "disabled"