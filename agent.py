"""潮玩市场情绪 & 定价决策 Agent（Phase 3 · Prompt 加固 + 结构化输出）

相比上一版的两个升级：
1. Prompt 加固：明确禁止编造数据、禁止美化结论，数字必须原样引用工具返回值
2. 结构化输出：强制返回固定字段的 JSON，模型没有"自由发挥"的空间 → 幻觉大幅下降
"""
import json
import re
from llm import call_llm
from skills import TOOLS, TOOL_FUNCS

# ===== 加固后的 System Prompt =====
# 每一条都是针对一类真实出现过的问题写的（见 README 的「治理记录」）
SYSTEM = """你是潮玩市场分析助手，服务于想判断"某个 IP 现在值不值得入手"的用户。

【工作流程】
1. 必须先调用 get_secondary_price 和 analyze_sentiment 两个工具获取数据。
2. 拿到数据后，才能给结论。

【严禁事项】
- 严禁编造任何价格、情绪分数、评论条数。所有数字必须原样引用工具返回值。
- 严禁美化或弱化工具给出的情绪标签。工具说"分歧较大"就是分歧较大，不得改写成"偏正面"。
- 情绪分低于 0.5 即偏负面，不得描述为"偏正"。
- 若工具返回"没查到 / 没找到"，必须如实告知数据缺失，严禁凭常识编造。

【输出格式】
只输出一个 JSON 对象，不要任何解释文字，不要 markdown 代码块。字段如下：
{
  "ip": "IP 名称",
  "avg_price": 平均价数字，无数据填 null,
  "price_note": "价格情况一句话",
  "sentiment_score": 情绪加权分数字，无数据填 null,
  "sentiment_label": "原样照抄工具给的情绪标签",
  "sentiment_note": "舆情情况一句话",
  "recommendation": "入手" 或 "观望" 或 "不建议" 或 "数据不足",
  "reason": "结论理由一句话",
  "data_missing": true 或 false
}"""


def _extract_json(text):
    """模型偶尔会套一层 ```json ```，或前后带点废话，这里兜底提取。"""
    if not text:
        return None
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def run_agent(user_query: str, model=None, max_steps=6, verbose=True):
    """返回 (结构化结果 dict 或 None, 调用轨迹 dict) —— 轨迹给评测脚本用。"""
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": user_query}]
    trace = {"tools_called": [], "tool_results": [], "raw_output": None}

    for _ in range(max_steps):
        kwargs = {"tools": TOOLS}
        if model:
            kwargs["model"] = model
        msg = call_llm(messages, **kwargs)
        messages.append(msg.model_dump())

        if not msg.tool_calls:
            trace["raw_output"] = msg.content
            return _extract_json(msg.content), trace

        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments)
            result = TOOL_FUNCS[tc.function.name](**args)
            trace["tools_called"].append(tc.function.name)
            trace["tool_results"].append(result)
            if verbose:
                print(f"  🔧 调用 {tc.function.name}({args})")
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})

    return None, trace


def pretty(result):
    """把 JSON 结果打印成人看的样子。"""
    if not result:
        return "（未能解析出结构化结果）"
    tag = {"入手": "✅", "观望": "⏸️", "不建议": "❌", "数据不足": "❓"}.get(
        result.get("recommendation"), "•")
    return (f"\n【{result.get('ip')}】\n"
            f"  💰 均价 {result.get('avg_price')} 元 —— {result.get('price_note')}\n"
            f"  💬 情绪 {result.get('sentiment_score')}（{result.get('sentiment_label')}）"
            f" —— {result.get('sentiment_note')}\n"
            f"  {tag} 建议：{result.get('recommendation')} —— {result.get('reason')}")


if __name__ == "__main__":
    res, _ = run_agent("Labubu 现在值得入手吗？")
    print(pretty(res))
    print("\n原始 JSON：")
    print(json.dumps(res, ensure_ascii=False, indent=2))
