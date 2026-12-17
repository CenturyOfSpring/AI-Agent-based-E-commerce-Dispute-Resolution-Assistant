
import re
import unicodedata

from rag.document_loader import load_all_policy_pdfs


# 文本清洗函数
def clean_text(text):

    # 统一 Unicode 字符形式
    text = unicodedata.normalize("NFKC", text)

    # 替换特殊空格
    text = text.replace("\u00a0", " ")

    # 合并连续的空格和制表符
    text = re.sub(r"[ \t]+", " ", text)

    # 清除换行符后面的多余空格
    text = re.sub(r"\n[ \t]+", "\n", text)

    # 将连续三个及以上换行符压缩为两个
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# 文本切片函数
def split_text_into_chunks(text, chunk_size=800, overlap=100):

    if chunk_size <= 0:
        raise ValueError("chunk_size 必须大于 0")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap 必须大于等于 0 且小于 chunk_size")

    text = text.strip()

    if not text:
        return []

    chunks = []

    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        # 优先在句号处切分，尽量保持句子完整
        if end < len(text):

            split_pos = text.rfind("。", start, end)

            # 如果句号位置太靠前，则尝试在换行符处切分
            if split_pos > start + chunk_size // 2:
                end = split_pos + 1

            else:
                split_pos = text.rfind("\n", start, end)

                if split_pos > start + chunk_size // 2:
                    end = split_pos

        # 获取当前文本片段
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        # 最后一段处理完毕，结束循环
        if end >= len(text):
            break

        # 下一段向前回退 overlap 个字符，保留上下文
        start = max(end - overlap, start + 1)

    return chunks


# 批量处理所有 PDF 页面
def process_pages(pages):

    all_chunks = []

    for page in pages:

        # 获取当前页面的原始文字
        raw_text = page["text"]

        # 清洗文字
        cleaned_text = clean_text(raw_text)

        # 对清洗后的文字进行切片
        chunks = split_text_into_chunks(cleaned_text)

        # 保存每个切片及其来源信息
        for chunk_index, chunk_text in enumerate(chunks, start=1):

            all_chunks.append({
                "chunk_id": (
                    f"{page['source']}"
                    f"::page_{page['page']}"
                    f"::chunk_{chunk_index}"
                ),
                "source": page["source"],
                "page": page["page"],
                "chunk_index": chunk_index,
                "text": chunk_text
            })

    return all_chunks


# 测试入口
if __name__ == "__main__":

    # 读取所有 PDF 页面
    all_pages = load_all_policy_pdfs()

    # 清洗并切片
    all_chunks = process_pages(all_pages)

    print("PDF 页面总数：", len(all_pages))
    print("生成知识切片总数：", len(all_chunks))

    # 统计每份 PDF 的切片数量
    source_counts = {}

    for chunk in all_chunks:

        source = chunk["source"]

        source_counts[source] = source_counts.get(source, 0) + 1

    for source, count in source_counts.items():

        print("\n文件：", source)
        print("生成切片数量：", count)

    # 展示前五个知识切片
    print("\n========== 知识切片预览 ==========")

    for chunk in all_chunks[:5]:

        print("\n切片编号：", chunk["chunk_id"])
        print("来源页码：", chunk["page"])
        print("正文内容：", chunk["text"][:200])
