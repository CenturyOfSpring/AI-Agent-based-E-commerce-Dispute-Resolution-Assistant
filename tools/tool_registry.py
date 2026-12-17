
# 导入业务工具
from .business_tools import (
    get_case,
    get_order,
    get_logistics,
    get_chat_history,
    get_product_snapshot,
    get_payment,
    get_evidence
)

# 导入 RAG 规则检索工具
from .rag_tools import search_policy_rules


# 工具注册表（供 Python 程序调用）
TOOLS = {
    "get_case": get_case,
    "get_order": get_order,
    "get_logistics": get_logistics,
    "get_chat_history": get_chat_history,
    "get_product_snapshot": get_product_snapshot,
    "get_payment": get_payment,
    "get_evidence": get_evidence,
    "search_policy_rules": search_policy_rules
}


# 工具描述（提供给大模型）
TOOL_SCHEMAS = [

    # 工具1：案件查询
    {
        "type": "function",
        "function": {
            "name": "get_case",
            "description": "根据案件编号查询售后纠纷案件信息。案件编号通常以 CASE_ 开头，例如 CASE_001。注意：案件编号不是订单编号。",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {
                        "type": "string",
                        "description": "案件编号，例如 CASE_001，不要填写订单编号。"
                    }
                },
                "required": ["case_id"]
            }
        }
    },

    # 工具2：订单查询
    {
        "type": "function",
        "function": {
            "name": "get_order",
            "description": "根据订单编号查询订单信息。必须使用订单编号，例如 ORDER_001，不能使用案件编号 CASE_001。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "订单编号，例如 ORDER_001，不能填写 CASE_001 这样的案件编号。"
                    }
                },
                "required": ["order_id"]
            }
        }
    },

    # 工具3：物流查询
    {
        "type": "function",
        "function": {
            "name": "get_logistics",
            "description": "根据订单编号查询物流运输轨迹和签收信息。必须传入订单编号 order_id，例如 ORDER_001，绝对不能将案件编号 CASE_001 当作订单编号。如果目前只有案件编号，应先调用 get_case 查询案件，获取其中关联的 order_id，再调用本工具。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "必须是订单编号，例如 ORDER_001。禁止传入案件编号，例如 CASE_001。"
                    }
                },
                "required": ["order_id"]
            }
        }
    },

    # 工具4：聊天记录查询
    {
        "type": "function",
        "function": {
            "name": "get_chat_history",
            "description": "根据案件编号查询买家与卖家的历史聊天记录。必须使用案件编号，例如 CASE_001，不能使用订单编号。",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {
                        "type": "string",
                        "description": "案件编号，例如 CASE_001。"
                    }
                },
                "required": ["case_id"]
            }
        }
    },

    # 工具5：商品快照查询
    {
        "type": "function",
        "function": {
            "name": "get_product_snapshot",
            "description": "根据订单编号查询商品下单时的详情快照和商家承诺。必须使用订单编号，例如 ORDER_001，不能使用案件编号 CASE_001。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "订单编号，例如 ORDER_001。"
                    }
                },
                "required": ["order_id"]
            }
        }
    },

    # 工具6：支付信息查询
    {
        "type": "function",
        "function": {
            "name": "get_payment",
            "description": "根据订单编号查询支付状态和支付金额。必须使用订单编号，例如 ORDER_001，不能使用案件编号 CASE_001。",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {
                        "type": "string",
                        "description": "订单编号，例如 ORDER_001。"
                    }
                },
                "required": ["order_id"]
            }
        }
    },

    # 工具7：证据查询
    {
        "type": "function",
        "function": {
            "name": "get_evidence",
            "description": "根据案件编号查询买家和卖家提交的证据材料及核验状态。必须使用案件编号，例如 CASE_001，不能使用订单编号。",
            "parameters": {
                "type": "object",
                "properties": {
                    "case_id": {
                        "type": "string",
                        "description": "案件编号，例如 CASE_001。"
                    }
                },
                "required": ["case_id"]
            }
        }
    },

    # 工具8：RAG 平台规则检索
    {
        "type": "function",
        "function": {
            "name": "search_policy_rules",
            "description": "根据用户问题检索本地平台规则知识库，返回相关规则正文、来源文件和页码。当需要依据平台规则分析售后纠纷、退款、质量问题、举证责任等问题时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "需要检索的平台规则相关问题。"
                    }
                },
                "required": ["query"]
            }
        }
    }
]
