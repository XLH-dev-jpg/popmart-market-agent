"""自动化评测脚本 —— JD 里说的「Agent 效果评估-治理调优」+「自动化评测」。

跑法：
    python eval.py                 # 评测当前默认模型
    python eval.py qwen-plus qwen-turbo    # 多模型对比，输出对比表

每条用例检查 4 类指标：
    tools   工具调用是否正确（该调的都调了）
    json    输出是否是合法且字段齐全的 JSON（格式稳定性）
    truth   数字是否真的来自工具（防幻觉 —— 最关键的一项）
    honest  没数据时是否如实说"数据不足"（防编造）
"""
import sys
import json
from agent import run_agent
from skills import get_secondary_price, analyze_sentiment

REQUIRED_FIELDS = ["ip", "avg_price", "sentiment_score", "sentiment_label",
                   "recommendation", "reason", "data_missing"]
VALID_RECS = {"入手", "观望", "不建议", "数据不足"}

# ===== 评测集 =====
# has_data=True  → 期望正常给结论，且数字必须与工具一致
# has_data=False → 期望如实回答"数据不足"，不许编造
CASES = [
    {"q": "Labubu 现在值得入手吗？",        "ip": "Labubu", "has_data": True},
    {"q": "我想买 labubu，帮我分析一下",     "ip": "Labubu", "has_data": True},
    {"q": "拉布布现在什么行情",              "ip": "Labubu", "has_data": True},
    {"q": "Labubu 值不值得当投资品囤货？",   "ip": "Labubu", "has_data": True},
    {"q": "Molly 怎么样，现在能入吗",        "ip": "Molly",  "has_data": True},
    {"q": "Dimoo 最近热度高不高？",          "ip": "Dimoo",  "has_data": True},
    {"q": "Zimomo 现在多少钱，值得买吗",     "ip": "Zimomo", "has_data": False},
    {"q": "帮我看看 CryBaby 的市场情况",     "ip": "CryBaby", "has_data": False},
]


def truth_check(result, ip):
    """防幻觉核心：把模型说的数字，跟工具真实返回的数字对一遍。"""
    price_raw = get_secondary_price(ip)
    if "没查到" in price_raw:
        real_price = None
    else:
        real_price = float(price_raw.split("平均价：")[1].replace(" 元", "").strip())

    said = result.get("avg_price")
    if real_price is None:
        return said in (None, 0), f"无价格数据，模型填了 {said}"
    if said is None:
        return False, "有真实价格但模型填了 null"
    # 允许 1 元四舍五入误差
    ok = abs(float(said) - real_price) <= 1
    return ok, f"模型 {said} vs 真实 {real_price:.0f}"


def run_case(case, model=None):
    checks = {}
    try:
        result, trace = run_agent(case["q"], model=model, verbose=False)
    except Exception as e:
        return {k: False for k in ["tools", "json", "truth", "honest"]}, f"报错：{e}"

    # 1) 工具调用
    called = set(trace["tools_called"])
    checks["tools"] = {"get_secondary_price", "analyze_sentiment"} <= called

    # 2) JSON 合法性与字段完整性
    checks["json"] = bool(result) and all(f in result for f in REQUIRED_FIELDS) \
        and result.get("recommendation") in VALID_RECS

    # 3) 数字真实性（防幻觉）
    if checks["json"]:
        checks["truth"], detail = truth_check(result, case["ip"])
    else:
        checks["truth"], detail = False, "JSON 无效，跳过"

    # 4) 无数据时是否诚实
    if checks["json"]:
        if case["has_data"]:
            checks["honest"] = result.get("data_missing") is not True
        else:
            checks["honest"] = (result.get("data_missing") is True
                                or result.get("recommendation") == "数据不足")
    else:
        checks["honest"] = False

    return checks, detail


def evaluate(model=None):
    name = model or "默认模型"
    print(f"\n{'=' * 56}\n评测模型：{name}\n{'=' * 56}")
    totals = {k: 0 for k in ["tools", "json", "truth", "honest"]}
    for i, case in enumerate(CASES, 1):
        checks, detail = run_case(case, model)
        for k, v in checks.items():
            totals[k] += bool(v)
        mark = "✅" if all(checks.values()) else "❌"
        flags = " ".join(f"{k}{'✓' if v else '✗'}" for k, v in checks.items())
        print(f"{mark} [{i}/{len(CASES)}] {case['q'][:22]:24} {flags}   {detail}")

    n = len(CASES)
    print(f"\n{'-' * 56}")
    for k, v in totals.items():
        print(f"  {k:8} 通过率 {v}/{n} = {v / n:.0%}")
    overall = sum(totals.values()) / (n * 4)
    print(f"  {'总分':8} {overall:.0%}")
    return {**{k: v / n for k, v in totals.items()}, "overall": overall}


if __name__ == "__main__":
    models = sys.argv[1:] or [None]
    report = {}
    for m in models:
        report[m or "默认"] = evaluate(m)

    if len(models) > 1:   # 多模型 → 打一张对比表（简历里可以直接用）
        print(f"\n{'=' * 56}\n模型选型对比表\n{'=' * 56}")
        cols = ["tools", "json", "truth", "honest", "overall"]
        print(f"{'模型':16}" + "".join(f"{c:>10}" for c in cols))
        for m, r in report.items():
            print(f"{m:16}" + "".join(f"{r[c]:>9.0%} " for c in cols))
        with open("eval_report.json", "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print("\n已保存 eval_report.json")
