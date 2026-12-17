# 导入工具注册表
from .tool_registry import TOOLS


# 工具调度器
def execute_tool(tool_name, arguments):
    if tool_name in TOOLS:
        tool_function = TOOLS[tool_name]
        return tool_function(**arguments)

    else:
        return {"error": "工具不存在"}