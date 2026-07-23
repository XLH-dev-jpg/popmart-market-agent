"""潮玩市场情绪 & 定价决策 Agent —— 网页 Demo

本地运行：
    pip install streamlit
    streamlit run app.py
"""
import json
import streamlit as st
from agent import run_agent

st.set_page_config(page_title="潮玩市场决策 Agent", page_icon="🎁", layout="centered")

st.title("🎁 潮玩市场情绪 & 定价决策 Agent")
st.caption("输入一个潮玩 IP，Agent 会自主调用「二级市场价格」与「微博舆情分析」两个工具，综合给出入手建议。")

with st.sidebar:
    st.header("⚙️ 设置")
    model = st.selectbox(
        "模型选型",
        ["openai/qwen-plus", "openai/qwen-turbo"],
        help="评测显示 qwen-plus 准确率 100%，qwen-turbo 84%（会漏调工具并编造价格）",
    )
    st.markdown("---")
    st.markdown(
        "**数据源**\n\n"
        "- 微博评论 2770 条（已过滤无关噪声）\n"
        "- 二级市场价格样例数据\n\n"
        "**评测成绩**\n\n"
        "8 用例 × 4 维度，qwen-plus 通过率 100%"
    )

col1, col2 = st.columns([3, 1])
with col1:
    ip = st.text_input("潮玩 IP 名称", value="Labubu",
                       placeholder="试试 Labubu / 拉布布 / Molly / Dimoo")
with col2:
    st.write("")
    st.write("")
    go = st.button("开始分析", type="primary", use_container_width=True)

if go and ip.strip():
    with st.spinner("Agent 正在调用工具分析中..."):
        try:
            result, trace = run_agent(f"{ip} 现在值得入手吗？", model=model, verbose=False)
        except Exception as e:
            st.error(f"调用失败：{e}")
            st.stop()

    if not result:
        st.warning("未能解析出结构化结果，原始输出如下：")
        st.code(trace.get("raw_output") or "(空)")
        st.stop()

    # ---- Agent 的推理轨迹（这一段最能体现 Agent 特性）----
    with st.expander("🔍 查看 Agent 推理轨迹", expanded=True):
        for name in trace["tools_called"]:
            st.markdown(f"🔧 调用工具 `{name}`")
        for r in trace["tool_results"]:
            st.text(r)

    # ---- 结论卡片 ----
    st.markdown("### 分析结果")
    c1, c2, c3 = st.columns(3)
    c1.metric("平均价格", f"{result.get('avg_price')} 元"
              if result.get("avg_price") is not None else "无数据")
    c2.metric("舆情加权分", result.get("sentiment_score")
              if result.get("sentiment_score") is not None else "无数据")
    c3.metric("建议", result.get("recommendation", "—"))

    st.markdown(f"**💰 价格情况**：{result.get('price_note')}")
    st.markdown(f"**💬 舆情情况**（{result.get('sentiment_label')}）：{result.get('sentiment_note')}")

    rec = result.get("recommendation")
    msg = f"**结论：{rec}** —— {result.get('reason')}"
    (st.success if rec == "入手" else st.warning if rec == "观望"
     else st.error if rec == "不建议" else st.info)(msg)

    with st.expander("查看结构化输出（JSON）"):
        st.json(result)

st.markdown("---")
st.caption("本工具结论基于历史舆情与样例价格数据，仅供参考，不构成投资建议。")
