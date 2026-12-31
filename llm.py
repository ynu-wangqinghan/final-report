# -*- coding: utf-8 -*-
"""大模型调用：DeepSeek 兼容接口（openai 官方 SDK）。

- 密钥只从环境变量 DEEPSEEK_API_KEY 读取，代码中不保存任何密钥；
- MODEL_NAME 默认 deepseek-chat，BASE_URL 默认 https://api.deepseek.com；
- temperature=0.3，timeout=30，失败重试 1 次后由调用方降级到离线模板。
"""
import os
import time

from openai import OpenAI

from core.prompt import SYSTEM_PROMPT

DEFAULT_BASE_URL = "https://api.deepseek.com"
DEFAULT_MODEL = "deepseek-chat"
TEMPERATURE = 0.3
TIMEOUT = 30


def api_key() -> str:
    return os.getenv("DEEPSEEK_API_KEY", "").strip()


def model_name() -> str:
    return os.getenv("MODEL_NAME", "").strip() or DEFAULT_MODEL


def base_url() -> str:
    return os.getenv("BASE_URL", "").strip() or DEFAULT_BASE_URL


def is_offline() -> bool:
    """未配置密钥即离线模式"""
    return not api_key()


def _client() -> OpenAI:
    return OpenAI(api_key=api_key(), base_url=base_url(), timeout=TIMEOUT)


def _create(messages) -> str:
    resp = _client().chat.completions.create(
        model=model_name(),
        messages=messages,
        temperature=TEMPERATURE,
        timeout=TIMEOUT,
    )
    return resp.choices[0].message.content or ""


def chat(user_prompt: str, history=None) -> dict:
    """调用模型，返回结果字典；失败时 ok=False 并给出原因，由调用方降级"""
    if is_offline():
        return {"ok": False, "text": "", "error": "未配置 DEEPSEEK_API_KEY", "offline": True,
                "model": model_name(), "elapsed_ms": 0}

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for item in history or []:
        messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": user_prompt})

    started = time.time()
    last_error = ""
    for attempt in range(2):  # 失败重试 1 次
        try:
            text = _create(messages)
            return {"ok": True, "text": text, "error": "", "offline": False,
                    "model": model_name(), "elapsed_ms": int((time.time() - started) * 1000),
                    "attempt": attempt + 1}
        except Exception as exc:  # noqa: BLE001 网络、鉴权、超时统一降级
            last_error = f"{type(exc).__name__}: {str(exc)[:200]}"
            time.sleep(1)

    return {"ok": False, "text": "", "error": last_error, "offline": False,
            "model": model_name(), "elapsed_ms": int((time.time() - started) * 1000)}
