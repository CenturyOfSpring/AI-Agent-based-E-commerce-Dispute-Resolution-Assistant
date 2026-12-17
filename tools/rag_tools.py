from rag.retriever import search_knowledge_base


# 默认检索抖音电商规则。
# 当前 Agent 的工具参数只有 query，因此先固定为 douyin；
# 后续如果要让大模型自主选择平台，再同步扩展 tool_registry.py 的参数 Schema。
DEFAULT_PLATFORM = "douyin"


# 工具8：检索指定平台的规则知识库
def search_policy_rules(query, platform=DEFAULT_PLATFORM):

    # 统一平台名称格式，避免大小写或首尾空格造成筛选失败
    platform = platform.strip().lower()

    if not platform:
        raise ValueError("platform 不能为空")

    # 根据用户问题检索指定平台最相关的5条规则
    results = search_knowledge_base(
        query,
        top_k=5,
        platform=platform
    )

    # 提取 ChromaDB 返回的切片编号、正文、元数据和距离分数
    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    # 整理检索结果，形成便于大模型理解的结构化数据
    formatted_results = []

    for i in range(len(ids)):

        metadata = metadatas[i]

        formatted_results.append({
            "chunk_id": ids[i],
            "platform": metadata.get("platform", platform),
            "source": metadata["source"],
            "page": metadata["page"],
            "text": documents[i],
            "distance": distances[i]
        })

    # 返回检索问题、筛选平台及规则正文
    return {
        "query": query,
        "platform": platform,
        "result_count": len(formatted_results),
        "results": formatted_results
    }
