import os
from pathlib import Path

import chromadb
import jieba
from openai import OpenAI
from rank_bm25 import BM25Okapi


# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ChromaDB 数据库路径
DB_DIR = PROJECT_ROOT / "knowledge_base" / "vector_db"

# Embedding 模型
MODEL_NAME = "BAAI/bge-m3"

# ChromaDB 集合名称
COLLECTION_NAME = "commerce_policy"

# 每次检索返回最相关的知识切片数量
TOP_K = 5

# 每种检索方式召回的候选数量倍数
CANDIDATE_MULTIPLIER = 4

# RRF 排名融合参数
RRF_K = 60

# 将用户问题转换为向量
def get_query_embedding(query, client):

    # 调用 Embedding API，将用户问题转换为数字向量
    response = client.embeddings.create(
        model=MODEL_NAME,
        input=[query],
        encoding_format="float"
    )

    # 返回用户问题对应的向量
    return response.data[0].embedding

# 对中文文本进行分词
def tokenize_text(text):

    # 使用 jieba 将连续中文文本拆分成词语
    tokens = jieba.lcut(text)

    # 去除空白字符，返回有效词语
    return [
        token.strip()
        for token in tokens
        if token.strip()
    ]

# 使用 RRF 融合向量检索和 BM25 检索结果
def reciprocal_rank_fusion(vector_ids, bm25_ids, rrf_k=RRF_K):

    # 保存每条知识切片的融合分数
    fused_scores = {}

    # 累加向量检索的排名贡献
    for rank, chunk_id in enumerate(vector_ids, start=1):

        fused_scores[chunk_id] = (
            fused_scores.get(chunk_id, 0)
            + 1 / (rrf_k + rank)
        )

    # 累加 BM25 检索的排名贡献
    for rank, chunk_id in enumerate(bm25_ids, start=1):

        fused_scores[chunk_id] = (
            fused_scores.get(chunk_id, 0)
            + 1 / (rrf_k + rank)
        )

    # 按照融合分数从高到低排序
    ranked_results = sorted(
        fused_scores.items(),
        key=lambda item: item[1],
        reverse=True
    )

    return ranked_results


# 从 ChromaDB 中执行混合检索
def search_knowledge_base(query, top_k=TOP_K, platform=None):

    # 检查用户问题是否为空
    if not query or not query.strip():
        raise ValueError("检索问题 query 不能为空")

    query = query.strip()

    # 检查返回数量是否合法
    if top_k <= 0:
        raise ValueError("top_k 必须大于 0")

    # 统一平台名称格式
    if platform is not None:
        platform = platform.strip().lower()

        if not platform:
            raise ValueError("platform 不能为空")

    # 获取 SiliconFlow API Key
    api_key = os.getenv("SILICONFLOW_API_KEY")

    if not api_key:
        raise RuntimeError("未找到 SILICONFLOW_API_KEY")

    # 创建 Embedding API 客户端
    embedding_client = OpenAI(
        api_key=api_key,
        base_url="https://api.siliconflow.cn/v1"
    )

    # 连接本地 ChromaDB 数据库
    chroma_client = chromadb.PersistentClient(
        path=str(DB_DIR)
    )

    # 获取知识库集合
    collection = chroma_client.get_collection(
        name=COLLECTION_NAME,
        embedding_function=None
    )

    # 构造平台筛选条件
    where_filter = {"platform": platform} if platform else None

    # 获取符合平台条件的全部知识切片
    if where_filter:
        matched_records = collection.get(
            where=where_filter,
            include=["documents", "metadatas"]
        )
    else:
        matched_records = collection.get(
            include=["documents", "metadatas"]
        )

    # 提取知识切片编号、正文和元数据
    all_ids = matched_records["ids"]
    all_documents = matched_records["documents"]
    all_metadatas = matched_records["metadatas"]

    matched_total = len(all_ids)

    # 检查知识库是否存在符合条件的记录
    if matched_total == 0:
        raise RuntimeError(
            f"平台 {platform} 没有知识记录"
        )

    # 检查知识库正文是否为空
    if not all_documents or not any(all_documents):
        raise RuntimeError("知识库正文为空")

    # 确定每种检索方式的候选数量
    candidate_k = min(
        matched_total,
        top_k * CANDIDATE_MULTIPLIER
    )

    # ==========================================
    # 第一部分：BM25 关键词检索
    # ==========================================

    # 对知识库正文进行中文分词
    tokenized_corpus = [
        tokenize_text(document or "")
        for document in all_documents
    ]

    # 对用户问题进行中文分词
    query_tokens = tokenize_text(query)

    # 创建 BM25 检索模型
    bm25 = BM25Okapi(tokenized_corpus)

    # 计算每条知识切片的 BM25 分数
    bm25_scores = bm25.get_scores(query_tokens)

    # 获取用户问题中的关键词集合
    query_token_set = set(query_tokens)

    # 只保留至少匹配一个查询关键词的文档
    bm25_match_indices = [
        index
        for index, tokens in enumerate(tokenized_corpus)
        if query_token_set.intersection(tokens)
    ]

    # 对真正匹配关键词的文档进行排序
    bm25_rank_indices = sorted(
        bm25_match_indices,
        key=lambda index: (
            bm25_scores[index],
            len(query_token_set.intersection(tokenized_corpus[index]))
        ),
        reverse=True
    )[:candidate_k]

    # 获取 BM25 排名对应的知识切片编号
    bm25_ids = [
        all_ids[index]
        for index in bm25_rank_indices
    ]

    # ==========================================
    # 第二部分：向量语义检索
    # ==========================================

    # 将用户问题转换为向量
    query_embedding = get_query_embedding(
        query,
        embedding_client
    )

    # 构造向量检索参数
    query_params = {
        "query_embeddings": [query_embedding],
        "n_results": candidate_k,
        "include": [
            "documents",
            "metadatas",
            "distances"
        ]
    }

    # 指定平台时，只检索该平台规则
    if where_filter:
        query_params["where"] = where_filter

    # 执行向量相似度检索
    vector_results = collection.query(**query_params)

    # 获取向量检索排名
    vector_ids = vector_results["ids"][0]

    # ==========================================
    # 第三部分：RRF 排名融合
    # ==========================================

    # 融合 BM25 和向量检索结果
    fused_ranked = reciprocal_rank_fusion(
        vector_ids,
        bm25_ids
    )

    # 建立知识切片编号与正文、元数据的对应关系
    document_lookup = {
        chunk_id: {
            "document": document,
            "metadata": metadata
        }
        for chunk_id, document, metadata
        in zip(all_ids, all_documents, all_metadatas)
    }

    # 建立向量检索距离映射
    vector_distances = vector_results["distances"][0]

    distance_lookup = {
        chunk_id: distance
        for chunk_id, distance
        in zip(vector_ids, vector_distances)
    }

    # 选取融合排名最高的 top_k 条结果
    selected_results = fused_ranked[:top_k]

    selected_ids = [
        chunk_id
        for chunk_id, score in selected_results
    ]

    # 整理最终检索结果
    results = {
        "ids": [selected_ids],

        "documents": [[
            document_lookup[chunk_id]["document"]
            for chunk_id in selected_ids
        ]],

        "metadatas": [[
            document_lookup[chunk_id]["metadata"]
            for chunk_id in selected_ids
        ]],

        "distances": [[
            distance_lookup.get(chunk_id)
            for chunk_id in selected_ids
        ]],

        "rrf_scores": [[
            score
            for chunk_id, score in selected_results
        ]],

        # 保留两种检索的候选编号，方便验证融合过程
        "bm25_candidate_ids": bm25_ids,
        "vector_candidate_ids": vector_ids
    }

    # 返回混合检索结果
    return results


# 测试入口
if __name__ == "__main__":

    # 模拟用户提出的问题
    user_query = "消费者发现商品存在质量问题，要求退款，商家拒绝退款，平台应该如何处理？"

    # 本次测试只检索抖音电商规则
    test_platform = "douyin"

    print("用户问题：", user_query)
    print("筛选平台：", test_platform)

    # 执行指定平台的知识检索
    results = search_knowledge_base(
        user_query,
        platform=test_platform
    )

    print("\n========== RAG 知识检索结果 ==========")

    # 遍历检索返回的知识切片
    for i in range(len(results["ids"][0])):

        print(f"\n========== 第 {i + 1} 条结果 ==========")

        print("切片编号：", results["ids"][0][i])

        # 获取当前切片的来源信息
        metadata = results["metadatas"][0][i]

        print("来源平台：", metadata.get("platform", "未知"))
        print("来源文件：", metadata["source"])
        print("来源页码：", metadata["page"])

        # 输出向量相似度距离
        print("距离分数：", results["distances"][0][i])

        # 输出检索到的原始规则正文
        print("规则内容：")
        print(results["documents"][0][i])

    print("\n知识检索完成！")
