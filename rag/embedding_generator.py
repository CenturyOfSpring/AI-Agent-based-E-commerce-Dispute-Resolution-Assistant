
import json
import os
from pathlib import Path

from openai import OpenAI


# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 已保存的知识切片文件
INPUT_FILE = (
    PROJECT_ROOT
    / "knowledge_base"
    / "processed"
    / "policy_chunks.jsonl"
)

# 向量化结果保存路径
OUTPUT_FILE = (
    PROJECT_ROOT
    / "knowledge_base"
    / "processed"
    / "policy_embeddings.jsonl"
)

# Embedding 模型名称
MODEL_NAME = "BAAI/bge-m3"

# 每次请求处理的文本数量
BATCH_SIZE = 16


# 读取 JSONL 知识切片
def load_chunks(input_path):

    chunks = []

    # 逐行读取 JSONL 文件
    with input_path.open("r", encoding="utf-8") as f:

        for line in f:

            if not line.strip():
                continue

            chunks.append(json.loads(line))

    return chunks


# 批量生成文本向量并保存
def generate_embeddings(chunks, client):

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    total = len(chunks)

    # 使用写入模式创建向量文件
    with OUTPUT_FILE.open("w", encoding="utf-8") as f:

        # 按批次处理知识切片
        for start in range(0, total, BATCH_SIZE):

            batch = chunks[start:start + BATCH_SIZE]

            # 提取当前批次的文本内容
            texts = [
                chunk["text"]
                for chunk in batch
            ]

            # 调用 SiliconFlow Embedding API 生成向量
            response = client.embeddings.create(
                model=MODEL_NAME,
                input=texts,
                encoding_format="float"
            )

            # 按照原始文本顺序排列返回的向量
            embeddings = sorted(
                response.data,
                key=lambda item: item.index
            )

            # 检查返回的向量数量是否正确
            if len(embeddings) != len(batch):
                raise RuntimeError("返回的向量数量与输入文本数量不一致")

            # 将向量与原始知识切片合并
            for chunk, embedding_data in zip(batch, embeddings):

                record = dict(chunk)

                # 记录向量模型名称
                record["embedding_model"] = MODEL_NAME

                # 保存当前文本对应的向量
                record["embedding"] = embedding_data.embedding

                # 每条记录单独写入一行 JSONL
                f.write(
                    json.dumps(record, ensure_ascii=False) + "\n"
                )

            # 输出当前处理进度
            completed = min(start + BATCH_SIZE, total)

            print(f"向量化进度：{completed}/{total}")

    return OUTPUT_FILE


# 测试入口
if __name__ == "__main__":

    # 从系统环境变量读取 API Key
    api_key = os.getenv("SILICONFLOW_API_KEY")

    if not api_key:
        raise RuntimeError("未找到 SILICONFLOW_API_KEY，请先配置 API Key")

    # 创建 SiliconFlow 客户端
    client = OpenAI(
        api_key=api_key,
        base_url="https://api.siliconflow.cn/v1"
    )

    # 读取已经保存的知识切片
    chunks = load_chunks(INPUT_FILE)

    print("读取知识切片数量：", len(chunks))

    if not chunks:
        raise RuntimeError("没有读取到知识切片")

    # 执行批量向量化
    saved_path = generate_embeddings(chunks, client)

    # 重新读取向量文件，验证保存结果
    with saved_path.open("r", encoding="utf-8") as f:
        lines = [line for line in f if line.strip()]

    # 检查第一条向量记录
    first_record = json.loads(lines[0])

    print("\n========== 向量化完成 ==========")
    print("保存路径：", saved_path)
    print("原始切片数量：", len(chunks))
    print("实际向量记录数量：", len(lines))
    print("向量维度：", len(first_record["embedding"]))
    print("模型名称：", first_record["embedding_model"])
    print("第一条切片编号：", first_record["chunk_id"])
