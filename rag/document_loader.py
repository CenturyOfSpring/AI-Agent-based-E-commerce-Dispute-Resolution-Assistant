
from pathlib import Path
from pypdf import PdfReader


# 获取项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 获取平台规则 PDF 所在目录
POLICY_DIR = (
    PROJECT_ROOT
    / "knowledge_base"
    / "raw"
    / "policies"
)


# 读取单个 PDF，提取每一页的文字
def extract_pdf_pages(pdf_path):

    reader = PdfReader(str(pdf_path))

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text() or ""

        pages.append({
            "source": str(pdf_path.relative_to(PROJECT_ROOT)),
            "page": page_number,
            "text": text
        })

    return pages


# 批量读取所有平台规则 PDF
def load_all_policy_pdfs():

    pdf_files = sorted(POLICY_DIR.rglob("*.pdf"))

    all_pages = []

    for pdf_path in pdf_files:

        pages = extract_pdf_pages(pdf_path)

        all_pages.extend(pages)

    return all_pages


# 测试入口
if __name__ == "__main__":

    pdf_files = sorted(POLICY_DIR.rglob("*.pdf"))

    if not pdf_files:
        print("没有找到 PDF 文件！")

    else:

        all_pages = load_all_policy_pdfs()

        for pdf_path in pdf_files:

            source = str(pdf_path.relative_to(PROJECT_ROOT))

            file_pages = [
                page for page in all_pages
                if page["source"] == source
            ]

            total_chars = sum(
                len(page["text"])
                for page in file_pages
            )

            sample_text = next(
                (page["text"] for page in file_pages if page["text"].strip()),
                ""
            )

            print("\n文件：", pdf_path.name)
            print("总页数：", len(file_pages))
            print("提取文字数量：", total_chars)
            print("正文预览：", sample_text[:150])
