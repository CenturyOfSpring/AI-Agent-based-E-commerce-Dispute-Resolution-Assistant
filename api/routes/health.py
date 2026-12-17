from fastapi import APIRouter


router = APIRouter(tags=["Health"])


# 检查 FastAPI 后端服务是否正常运行
@router.get("/health")
def health_check():

    # 返回服务运行状态和服务名称
    return {
        "status": "ok",
        "service": "CommerceGuard"
    }