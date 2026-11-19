"""LLM 客户端（改造自 HiAgent.py 的教学版 HelloAgentsLLM）。

去掉全部教学打印，补齐三种能力：
- chat / chat_stream：非流式与流式对话
- embed：向量化
- chat_json：结构化 JSON 输出（自动容错：剥代码围栏 + 一次修复重试）

配置全部来自 .env：LLM_MODEL_ID / LLM_API_KEY / LLM_BASE_URL / LLM_TIMEOUT，
embedding 单独走 EMBEDDING_MODEL_ID。
"""

import json
import os
import re
import sys
from typing import Dict, Iterable, List, Optional

from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()


class LLMError(Exception):
    """LLM 调用失败或输出不合预期。"""


class LLMClient:
    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
        embedding_model: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
    ):
        self.model = model or os.getenv("LLM_MODEL_ID")
        self.api_key = api_key or os.getenv("LLM_API_KEY")
        self.base_url = base_url or os.getenv("LLM_BASE_URL")
        self.timeout = timeout or int(os.getenv("LLM_TIMEOUT", 120))
        self.embedding_model = embedding_model or os.getenv("EMBEDDING_MODEL_ID")
        # embedding 可走不同端点（智谱的向量接口在通用 paas 端点，不在 coding 端点）
        self.embedding_base_url = embedding_base_url or os.getenv("EMBEDDING_BASE_URL") or self.base_url
        # EMBEDDING_PROVIDER: local = fastembed 本地模型；openai = 云端 API
        self.embedding_provider = os.getenv("EMBEDDING_PROVIDER", "openai").lower()
        self._embedder = None

        if not all([self.model, self.api_key, self.base_url]):
            raise LLMError(
                "模型配置不完整：请在 .env 中设置 LLM_MODEL_ID / LLM_API_KEY / LLM_BASE_URL"
            )
        if not self.embedding_model:
            raise LLMError("请在 .env 中设置 EMBEDDING_MODEL_ID（向量模型，可与对话模型不同）")
        if self.embedding_provider not in ("local", "openai"):
            raise LLMError("EMBEDDING_PROVIDER 只能是 local 或 openai")

        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=self.timeout)
        self.embed_client = (
            self.client if self.embedding_base_url == self.base_url
            else OpenAI(api_key=self.api_key, base_url=self.embedding_base_url, timeout=self.timeout)
        )

    # ------------------------------------------------------------------ 对话

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0) -> str:
        """非流式调用，返回完整文本。"""
        try:
            response = self.client.chat.completions.create(
                model=self.model, messages=messages, temperature=temperature, stream=False
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            raise LLMError(f"调用 LLM 失败: {e}") from e

    def chat_stream(
        self, messages: List[Dict[str, str]], temperature: float = 0.7
    ) -> Iterable[str]:
        """流式调用，逐段 yield 文本增量。"""
        try:
            response = self.client.chat.completions.create(
                model=self.model, messages=messages, temperature=temperature, stream=True
            )
            for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise LLMError(f"调用 LLM 失败: {e}") from e

    # --------------------------------------------------------------- 向量化

    def _local_embedder(self):
        """本地向量模型（fastembed + bge-small-zh），懒加载，首次会下载模型。"""
        if self._embedder is None:
            from fastembed import TextEmbedding  # 懒导入，未用本地模式不装也行

            try:
                self._embedder = TextEmbedding(self.embedding_model)
            except Exception as e:
                raise LLMError(
                    f"本地向量模型初始化失败: {e}\n"
                    "（首次使用需联网从 HuggingFace 下载模型，国内可设 HF_ENDPOINT=https://hf-mirror.com）"
                ) from e
        return self._embedder

    def embed(self, texts: List[str]) -> List[List[float]]:
        """批量向量化。返回顺序与输入一致。本地模型或云端 API 由 EMBEDDING_PROVIDER 决定。"""
        if not texts:
            return []
        if self.embedding_provider == "local":
            try:
                return [list(v) for v in self._local_embedder().embed(texts)]
            except LLMError:
                raise
            except Exception as e:
                raise LLMError(f"本地 embedding 失败: {e}") from e
        try:
            response = self.embed_client.embeddings.create(model=self.embedding_model, input=texts)
            # 按 index 归位，防止 provider 乱序
            ordered = sorted(response.data, key=lambda d: d.index)
            return [item.embedding for item in ordered]
        except Exception as e:
            raise LLMError(f"调用 embedding 失败: {e}") from e

    # ------------------------------------------------------------ JSON 输出

    def chat_json(self, messages: List[Dict[str, str]], temperature: float = 0) -> dict:
        """要求模型输出 JSON 并解析。解析失败时带错误信息重试一次。"""
        last_error = ""
        for attempt in range(2):
            payload = messages if attempt == 0 else messages + [
                {"role": "user", "content": f"你的输出无法解析为 JSON（{last_error}）。请只输出合法 JSON，不要任何其他文字。"}
            ]
            raw = self.chat(payload, temperature=temperature)
            try:
                return self._parse_json(raw)
            except (json.JSONDecodeError, ValueError) as e:
                last_error = str(e)[:200]
        raise LLMError(f"模型两次输出都无法解析为 JSON: {last_error}")

    @staticmethod
    def _parse_json(raw: str) -> dict:
        text = raw.strip()
        # 剥掉 ```json ... ``` 围栏
        fenced = re.search(r"```(?:json)?\s*(.+?)\s*```", text, re.DOTALL)
        if fenced:
            text = fenced.group(1)
        # 截取首个 { 到末个 }，容忍前后缀说明文字
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("输出中没有找到 JSON 对象")
        return json.loads(text[start : end + 1])


if __name__ == "__main__":
    # 冒烟测试：python llm.py
    try:
        client = LLMClient()
    except LLMError as e:
        sys.exit(f"配置错误: {e}")
    print(f"对话模型: {client.model}\n向量模型: {client.embedding_model}")
    print(client.chat([{"role": "user", "content": "只回复两个字：收到"}]))
    print(f"向量维度: {len(client.embed(['测试'])[0])}")
