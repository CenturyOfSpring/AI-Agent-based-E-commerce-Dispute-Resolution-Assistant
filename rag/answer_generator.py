
import os
from openai import OpenAI

from rag.retriever import search_knowledge_base


# DeepSeek 模型名称
MODEL_NAME = "deepseek-flash"

# 每次提供给大模型的知识切片数量
TOP_K = 5


# 将检索结果整理成大模型能够阅读的文本
def build_context(results):

    context_parts = []

    # 获取本次检索到的所有切片
    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    # 遍历每条检索结果
    for i in range(len(ids)):

        metadata = metadatas[i]

        # 整理每条规则的来源、页码和正文
        context = (
            f"【资料{i + 1}】\n"
            f"来源文件：{metadata['source']}\n"
            f"来源页码：{metadata['page']}\n"
            f"切片编号：{ids[i]}\n"
            f"规则内容：\n{documents[i]}"
        )

        context_parts.append(context)

    # 将多条规则合并成一段完整文本
    return "\n\n".join(context_parts)


# 利用 RAG 检索结果生成最终答复
def generate_rag_answer(user_query):

    # 第一步：从知识库检索与用户问题相关的规则
    results = search_knowledge_base(
        user_query,
        top_k=TOP_K
    )

    # 检查是否检索到知识
    if not results["ids"][0]:
        raise RuntimeError("知识库没有检索到相关内容")

    # 第二步：整理检索结果
    knowledge_context = build_context(results)

    # 第三步：获取 DeepSeek API Key
    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError("未找到 DEEPSEEK_API_KEY")

    # 第四步：创建 DeepSeek 客户端
    client = OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com"
    )

    # 第五步：构建提示词，明确大模型的分析要求
    messages = [
        {
            "role": "system",
            "content": """
你是一名电商售后纠纷辅助分析助手。

请严格依据提供的平台规则资料回答用户问题。

具体要求：
1. 优先依据检索到的平台规则进行分析。
2. 不得编造规则条款或虚构事实。
3. 引用规则时注明文件名称和对应页码。
4. 区分规则原文、事实分析和推断。
5. 如果检索资料不足以回答问题，应明确指出证据或规则缺口。
6. 不得将辅助分析直接表述为平台的正式裁决。
7. 使用清晰、专业的中文回答。
"""
        },
        {
            "role": "user",
            "content": (
                f"用户问题：\n{user_query}\n\n"
                f"以下是从平台规则知识库中检索到的资料：\n\n"
                f"{knowledge_context}\n\n"
                "请结合以上资料回答用户问题。"
            )
        }
    ]

    # 第六步：调用 DeepSeek，根据检索资料生成答复
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        extra_body={
            "thinking": {
                "type": "disabled"
            }
        }
    )

    # 返回最终答复和检索结果，方便后续展示来源
    return response.choices[0].message.content, results


# 测试入口
if __name__ == "__main__":

    # 模拟用户提出的问题
    user_query = (
        "消费者发现商品存在质量问题，要求退款，"
        "商家拒绝退款，平台应该如何处理？"
    )

    print("用户问题：", user_query)

    # 调用 RAG 生成答复
    final_answer, results = generate_rag_answer(user_query)

    # 展示本次使用的规则来源
    print("\n========== 本次参考的规则 ==========")

    for i, metadata in enumerate(results["metadatas"][0]):

        print(
            f"{i + 1}. "
            f"{metadata['source']} "
            f"第{metadata['page']}页"
        )

    # 展示大模型最终答复
    print("\n========== DeepSeek 最终答复 ==========")
    print(final_answer)
