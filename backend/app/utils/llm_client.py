"""
LLM 客户端 - 统一的大语言模型调用接口
"""
import asyncio
import logging
from functools import lru_cache
from typing import Optional

from openai import AsyncOpenAI, OpenAIError

from ..config import get_settings

logger = logging.getLogger(__name__)


class LLMClient:
    """大语言模型客户端"""

    def __init__(self):
        self.settings = get_settings()
        self.client = AsyncOpenAI(
            api_key=self.settings.openai_api_key,
            base_url=self.settings.openai_api_base,
            timeout=self.settings.llm_timeout,
        )
        self.model = self.settings.openai_model
        self.max_retries = self.settings.llm_retry_count

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        生成文本

        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词
            temperature: 温度参数
            max_tokens: 最大生成token数

        Returns:
            生成的文本

        Raises:
            Exception: 调用失败时抛出异常
        """
        messages = []

        # 默认系统提示词，强制中文输出
        default_system = (
            "你是一个专业的学习助手，负责帮助用户整理和理解学习资料。"
            "你的所有输出必须使用简体中文，不得使用英文或中英混杂。"
            "在整理内容时，要保持准确性，不得编造原资料中不存在的内容。"
        )

        if system_prompt:
            messages.append({
                "role": "system",
                "content": f"{default_system}\n\n{system_prompt}"
            })
        else:
            messages.append({"role": "system", "content": default_system})

        messages.append({"role": "user", "content": prompt})

        last_error = None
        for attempt in range(self.max_retries):
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return response.choices[0].message.content

            except OpenAIError as e:
                last_error = e
                logger.warning(
                    f"LLM 调用失败（第 {attempt + 1} 次）: {str(e)}"
                )
                if attempt < self.max_retries - 1:
                    # 指数退避
                    wait_time = 2 ** (attempt + 1)
                    await asyncio.sleep(wait_time)
                continue

            except Exception as e:
                last_error = e
                logger.error(f"LLM 调用发生未知错误: {str(e)}")
                break

        error_msg = f"AI 处理失败，已重试 {self.max_retries} 次：{str(last_error)}"
        raise Exception(error_msg)

    async def summarize_chunk(self, chunk: str, context: str = "") -> str:
        """
        对单个内容块进行摘要

        Args:
            chunk: 内容块
            context: 上下文信息

        Returns:
            摘要文本
        """
        prompt = f"""请对以下内容进行摘要，提取关键信息和核心观点。

上下文信息：{context if context else "无"}

内容：
{chunk}

要求：
1. 使用简体中文
2. 保留关键概念、重要观点、数据和例子
3. 保持原文的逻辑结构
4. 摘要长度控制在原文的20-30%
5. 不要添加原文中没有的信息"""

        return await self.generate(prompt, max_tokens=2048)

    async def generate_section_summary(
        self, chunk_summaries: list[str], section_info: str = ""
    ) -> str:
        """
        根据多个块摘要生成章节级摘要

        Args:
            chunk_summaries: 块摘要列表
            section_info: 章节信息

        Returns:
            章节摘要
        """
        combined = "\n\n---\n\n".join(chunk_summaries)
        prompt = f"""请将以下多个内容摘要整合为一个连贯的章节摘要。

章节信息：{section_info if section_info else "未知"}

各部分摘要：
{combined}

要求：
1. 使用简体中文
2. 整合相关内容，消除重复
3. 保持逻辑连贯性
4. 突出核心观点和关键信息
5. 不要添加原摘要中没有的信息"""

        return await self.generate(prompt, max_tokens=3000)


@lru_cache()
def get_llm_client() -> LLMClient:
    """获取LLM客户端单例"""
    return LLMClient()
