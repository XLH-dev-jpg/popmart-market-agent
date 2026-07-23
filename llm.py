"""统一的大模型调用入口。
换模型只需改下面几行 —— 这就是 JD 里说的「模型选型」能力。
当前配置：阿里云百炼 · 通义千问 qwen-plus（OpenAI 兼容接口）
"""
import os
import litellm
from dotenv import load_dotenv

load_dotenv()                 # 从 .env 读取 API key
litellm.drop_params = True    # 不同模型参数不完全一致时自动忽略，少踩坑

# ===== 当前用：阿里云百炼 · 通义千问 =====
DEFAULT_MODEL = "openai/qwen-plus"                              # 模型名（可换 qwen-turbo / qwen-max）
API_BASE = "https://dashscope.aliyuncs.com/compatible-mode/v1"  # 阿里云百炼 OpenAI 兼容地址
API_KEY = os.environ.get("DASHSCOPE_API_KEY")                   # .env 里填 DASHSCOPE_API_KEY=sk-xxx

# 想换回 DeepSeek？把上面三行改成：
#   DEFAULT_MODEL = "deepseek/deepseek-chat"
#   API_BASE = None
#   API_KEY = os.environ.get("DEEPSEEK_API_KEY")


def call_llm(messages, tools=None, model=DEFAULT_MODEL):
    """给一段对话历史（和可选工具），返回模型这一轮的回复。"""
    resp = litellm.completion(
        model=model,
        messages=messages,
        tools=tools,
        temperature=0,                          # 评测要可复现，先把随机性关掉
        api_base=API_BASE,
        api_key=API_KEY,
        extra_body={"enable_thinking": False},  # qwen 关掉思考模式，工具调用更稳
    )
    return resp.choices[0].message
