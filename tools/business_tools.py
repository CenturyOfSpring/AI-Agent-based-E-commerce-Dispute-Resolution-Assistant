import json
from pathlib import Path


# 获取项目根目录和数据目录
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"


# JSON 文件读取函数
def load_case(file_path):
    file_path = DATA_DIR / file_path

    with open(file_path, "r", encoding="utf-8") as f:
        case_data = json.load(f)

    return case_data


# 工具1：查询纠纷案件
def get_case(case_id):
    case = load_case("sample_case.json")

    if case["case_id"] == case_id:
        return case

    return {"error": "案件不存在"}


# 工具2：查询订单
def get_order(order_id):
    order = load_case("sample_order.json")

    if order["order_id"] == order_id:
        return order

    return {"error": "订单不存在"}


# 工具3：查询物流
def get_logistics(order_id):
    logistics = load_case("sample_logistics.json")

    if logistics["order_id"] == order_id:
        return logistics

    return {"error": "物流记录不存在"}


# 工具4：查询聊天记录
def get_chat_history(case_id):
    chat_history = load_case("sample_chat_history.json")

    if chat_history["case_id"] == case_id:
        return chat_history

    return {"error": "聊天记录不存在"}


# 工具5：查询商品详情快照
def get_product_snapshot(order_id):
    product = load_case("sample_product_snapshot.json")

    if product["order_id"] == order_id:
        return product

    return {"error": "商品快照不存在"}


# 工具6：查询支付信息
def get_payment(order_id):
    order = load_case("sample_order.json")

    if order["order_id"] == order_id:
        return {
            "order_id": order["order_id"],
            "payment_status": order["payment_status"],
            "order_amount": order["order_amount"]
        }

    return {"error": "支付记录不存在"}


# 工具7：查询证据材料
def get_evidence(case_id):
    evidence = load_case("sample_evidence.json")

    if evidence["case_id"] == case_id:
        return evidence

    return {"error": "证据记录不存在"}