
import json
from pathlib import Path

from rag.document_loader import load_all_policy_pdfs
from rag.text_processor import process_pages


# 获取项目根目录（AgentProject）
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 设置 JSONL 文件的保存目录
OUTPUT_DIR = PROJECT_ROOT / "knowledge_base" / "processed"

# 设置最终生成的 JSONL 文件路径
OUTPUT_FILE = OUTPUT_DIR / "policy_chunks.jsonl"


# 保存知识切片为 JSONL 文件
def save_chunks_jsonl(chunks, output_path):

    # 如果保存目录不存在，则自动创建
    # parents=True：允许同时创建多级父目录
    # exist_ok=True：目录已经存在时不报错
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # 以写入模式打开文件，使用 UTF-8 编码
    # 如果文件不存在则自动创建；如果文件已存在则覆盖原内容
    with output_path.open("w", encoding="utf-8") as f:

        # 遍历所有知识切片，每次处理一条切片记录
        for chunk in chunks:

            # 将当前 Python 字典转换为 JSON 字符串
            # ensure_ascii=False：保留中文，不将中文转换为 Unicode 编码形式
            line = json.dumps(chunk, ensure_ascii=False)

            # 将当前 JSON 字符串写入文件
            # 每条记录后添加一个换行符，使每条记录独占一行
            f.write(line + "\n")

    # 返回最终保存文件的路径，方便后续验证和调用
    return output_path


# 主程序入口：直接运行本文件时才执行下面的测试代码
if __name__ == "__main__":

    # 第一步：读取 knowledge_base/raw/policies/ 下的所有 PDF
    # 提取每一页的文字，并保存为页面数据列表
    all_pages = load_all_policy_pdfs()

    # 第二步：对所有页面进行文本清洗和知识切片
    # 返回包含正文、来源文件、页码等信息的知识切片列表
    all_chunks = process_pages(all_pages)

    # 第三步：将生成的知识切片保存为 JSONL 文件
    # 将切片列表和目标文件路径传入保存函数
    saved_path = save_chunks_jsonl(
        all_chunks,
        OUTPUT_FILE
    )

    # 输出保存结果，确认文件生成成功
    print("知识切片保存成功！")
    print("保存路径：", saved_path)
    print("保存切片数量：", len(all_chunks))

    # 第四步：重新打开刚刚生成的 JSONL 文件，验证实际保存结果
    with open(saved_path, "r", encoding="utf-8") as f:

        # 逐行读取文件内容，并将每一行保存到列表中
        lines = f.readlines()

    # 统计文件实际记录数量，检查是否与原始切片数量一致
    print("文件实际记录数量：", len(lines))

    # 第五步：展示第一条 JSONL 记录，检查数据结构和中文内容
    print("\n========== 第一条记录预览 ==========")
    print(lines[0])
