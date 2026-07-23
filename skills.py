"""Agent 的 skill（工具）集合 —— 每个函数就是一个 skill。
Phase 2：情绪分析吃真实微博数据（data/weibo_comments.csv），先按 IP 过滤噪声，再按点赞加权。
价格暂用样例（data/prices.csv），等你有真价格数据同样方式替换即可。
"""
import csv
import os

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

# IP 别名表：把用户的各种叫法归一到统一的「标准名」
# 加这层是因为评测发现：用户说「拉布布」时价格查不到（表里存的是 Labubu）
ALIASES = {
    "labubu": ["labubu", "拉布布", "拉布"],
    "molly": ["molly", "茉莉"],
    "dimoo": ["dimoo", "迪莫"],
    "skullpanda": ["skullpanda", "sp"],
}


def _normalize_ip(name: str) -> str:
    """把「拉布布」「LABUBU」等各种写法统一成标准名 labubu。"""
    n = (name or "").strip().lower()
    for canon, alias_list in ALIASES.items():
        if n == canon or n in [a.lower() for a in alias_list]:
            return canon
    return n


def _load_csv(name):
    with open(os.path.join(DATA_DIR, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


# ---------- skill 1：查二级市场价格 ----------
def get_secondary_price(ip_name: str) -> str:
    canon = _normalize_ip(ip_name)
    rows = [r for r in _load_csv("prices.csv")
            if _normalize_ip(r["ip_name"]) == canon]
    if not rows:
        return f"没查到 {ip_name} 的二级市场价格"
    lines = [f'  · {r["product"]}：{r["price"]} 元' for r in rows]
    avg = sum(float(r["price"]) for r in rows) / len(rows)
    return (f"{ip_name} 二级市场参考价（共 {len(rows)} 款）：\n"
            + "\n".join(lines) + f"\n  平均价：{avg:.0f} 元")


# ---------- skill 2：分析真实社媒情绪（过滤噪声 + 点赞加权）----------
def analyze_sentiment(ip_name: str) -> str:
    from snownlp import SnowNLP
    canon = _normalize_ip(ip_name)
    keywords = ALIASES.get(canon, [canon])
    rows = _load_csv("weibo_comments.csv")
    # 只保留真正聊这个 IP 的评论，滤掉别的热搜噪声
    hits = [r for r in rows
            if any(k in r["comment_text"].lower() for k in keywords)]
    if not hits:
        return f"数据里没找到和「{ip_name}」相关的讨论"
    # 太多就取点赞最高的前 500 条：高互动=更有代表性，也更快
    hits = sorted(hits, key=lambda r: int(r["like_count"] or 0), reverse=True)[:500]

    scores, weighted, total_w = [], 0.0, 0.0
    for r in hits:
        s = SnowNLP(r["comment_text"]).sentiments   # 0=极负面, 1=极正面
        w = int(r["like_count"] or 0) + 1           # 点赞越高，这条观点权重越大
        scores.append(s)
        weighted += s * w
        total_w += w
    avg = sum(scores) / len(scores)
    wavg = weighted / total_w
    pos = sum(1 for s in scores if s > 0.6)
    neg = sum(1 for s in scores if s < 0.4)
    mood = "偏正面" if wavg > 0.6 else ("偏负面" if wavg < 0.4 else "中性/分歧较大")
    top = hits[0]
    return (f"{ip_name} 社媒情绪（{len(hits)} 条相关讨论，已滤除无关噪声，按点赞加权）：\n"
            f"  平均情绪分：{avg:.2f}；点赞加权分：{wavg:.2f}（0极负~1极正），整体{mood}\n"
            f"  正面 {pos} 条 / 负面 {neg} 条\n"
            f"  最高赞讨论（{top['like_count']}赞）：{top['comment_text'][:45]}")


TOOLS = [
    {"type": "function", "function": {
        "name": "get_secondary_price",
        "description": "查询某个潮玩 IP 的二级市场参考价格（含各款式和平均价）",
        "parameters": {"type": "object",
                       "properties": {"ip_name": {"type": "string", "description": "潮玩 IP 名，如 Labubu"}},
                       "required": ["ip_name"]}}},
    {"type": "function", "function": {
        "name": "analyze_sentiment",
        "description": "分析某个潮玩 IP 的真实微博讨论情绪（已滤噪、按点赞加权）",
        "parameters": {"type": "object",
                       "properties": {"ip_name": {"type": "string", "description": "潮玩 IP 名，如 Labubu"}},
                       "required": ["ip_name"]}}},
]
TOOL_FUNCS = {"get_secondary_price": get_secondary_price, "analyze_sentiment": analyze_sentiment}
