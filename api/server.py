from fastapi import FastAPI

from api.routes import health, conversations, cases


# 创建 CommerceGuard FastAPI 应用
app = FastAPI(
    title="CommerceGuard",
    description="电商售后纠纷智能仲裁辅助系统 RESTful API",
    version="1.1.0"
)


# 注册健康检查路由
app.include_router(
    health.router,
    prefix="/api/v1"
)

# 注册普通会话路由
app.include_router(
    conversations.router,
    prefix="/api/v1"
)

# 注册案件调查路由
app.include_router(
    cases.router,
    prefix="/api/v1"
)


# 提供后端根路径访问信息
@app.get("/")
def root():

    # 返回服务运行状态和 API 文档地址
    return {
        "message": "CommerceGuard API is running",
        "docs": "/docs"
    }