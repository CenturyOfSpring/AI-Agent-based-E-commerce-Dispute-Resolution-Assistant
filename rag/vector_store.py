import json
from pathlib import Path

import chromadb


# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 已生成的知识向量文件
INPUT_FILE = (
    PROJECT_ROOT
    / "knowledge_base"
    / "processed"
    / "policy_embeddings.jsonl"
)

# ChromaDB 本地数据库保存目录
DB_DIR = (
    PROJECT_ROOT
    / "knowledge_base"
    / "vector_db"
)

# 向量数据库集合名称
COLLECTION_NAME = "commerce_policy"


# 根据知识切片的来源路径识别所属平台
def get_platform_from_source(source):

    # 统一路径分隔符，兼容 Windows 和其他操作系统
    normalized_source = str(source).replace("\\", "/").lower()

    # 将路径拆分为目录和文件名
    path_parts = [
        part for part in normalized_source.split("/")
        if part
    ]

    # 找到 policies 目录
    if "policies" not in path_parts:
        raise ValueError(
            f"无法从来源路径识别平台，路径中缺少 policies 目录：{source}"
        )

    policies_index = path_parts.index("policies")

    # policies 后面的第一级目录就是平台名称
    platform_index = policies_index + 1

    if platform_index >= len(path_parts):
        raise ValueError(f"来源路径中缺少平台目录：{source}")

    return path_parts[platform_index]


# 读取 JSONL 中的知识切片及其向量
def load_embedding_records(input_path):

    records = []

    with input_path.open("r", encoding="utf-8") as f:

        # 逐行读取 JSONL，每一行对应一条知识向量记录
        for line in f:

            if line.strip():
                records.append(json.loads(line))

    return records


# 将知识向量存入 ChromaDB
def store_embeddings(records):

    # 创建数据库保存目录
    DB_DIR.mkdir(parents=True, exist_ok=True)

    # 创建本地持久化数据库客户端
    client = chromadb.PersistentClient(
        path=str(DB_DIR)
    )

    # 创建或获取知识库集合
    # 使用 cosine 作为向量相似度计算方式
    # embedding_function=None 表示使用我们已经生成的向量
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
        embedding_function=None
    )

    # 提取每条知识切片的唯一编号
    ids = [
        record["chunk_id"]
        for record in records
    ]

    # 提取原始规则正文
    documents = [
        record["text"]
        for record in records
    ]

    # 提取已经生成的数字向量
    embeddings = [
        record["embedding"]
        for record in records
    ]

    # 提取来源文件、页码、模型名称和平台等元数据
    # 平台名称从 source 路径自动识别，例如 douyin、tiktok_shop
    metadatas = [
        {
            "source": record["source"],
            "page": record["page"],
            "chunk_index": record["chunk_index"],
            "embedding_model": record["embedding_model"],
            "platform": get_platform_from_source(record["source"])
        }
        for record in records
    ]

    # 将知识切片、向量和元数据写入数据库
    # upsert 可以新增数据，也可以更新相同 ID 的已有数据
    # 因此重新运行本文件时，会为原有记录补充 platform 字段
    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return collection


# 测试入口
if __name__ == "__main__":

    # 读取已经生成的知识向量
    records = load_embedding_records(INPUT_FILE)

    print("读取向量记录数量：", len(records))

    if not records:
        raise RuntimeError("没有读取到知识向量")

    # 检查所有向量的维度是否一致
    dimensions = {
        len(record["embedding"])
        for record in records
    }

    if len(dimensions) != 1:
        raise RuntimeError("知识向量维度不一致")

    print("向量维度：", dimensions.pop())

    # 检查知识切片编号是否重复
    ids = [
        record["chunk_id"]
        for record in records
    ]

    if len(ids) != len(set(ids)):
        raise RuntimeError("存在重复的知识切片编号")

    # 统计各个平台的知识切片数量，方便检查平台识别是否正确
    platform_counts = {}

    for record in records:
        platform = get_platform_from_source(record["source"])
        platform_counts[platform] = platform_counts.get(platform, 0) + 1

    print("各平台切片数量：", platform_counts)

    # 将数据存入 ChromaDB，同时更新平台元数据
    collection = store_embeddings(records)

    # 获取数据库实际记录数量
    stored_count = collection.count()

    print("\n========== ChromaDB 存储结果 ==========")
    print("数据库名称：", COLLECTION_NAME)
    print("数据库保存路径：", DB_DIR)
    print("原始记录数量：", len(records))
    print("实际存储数量：", stored_count)

    # 检查数据库中是否存在记录
    sample = collection.peek(limit=1)

    if sample["ids"]:
        print("首条记录编号：", sample["ids"][0])
        print("首条记录平台：", sample["metadatas"][0].get("platform", "未知"))

    # 检查数据库实际记录数量是否与原始记录数量一致
    if stored_count != len(records):
        raise RuntimeError("数据库记录数量与原始记录数量不一致")

    # 分别检查各个平台的记录是否已经成功写入
    print("\n========== 平台元数据检查 ==========")

    for platform, expected_count in sorted(platform_counts.items()):

        # 根据平台名称筛选数据库中的知识记录
        platform_records = collection.get(
            where={"platform": platform},
            include=["metadatas"]
        )

        # 通过返回的记录编号数量统计实际记录数
        actual_count = len(platform_records["ids"])

        print(
            f"{platform}：预期 {expected_count} 条，"
            f"实际 {actual_count} 条"
        )

        # 检查平台记录数量是否正确
        if actual_count != expected_count:
            raise RuntimeError(
                f"{platform} 平台记录数量不一致"
            )


    print("\nChromaDB 向量数据库存储成功！")
