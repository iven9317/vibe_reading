"""
分层摘要器 - 对超长内容进行多层次摘要
"""
import asyncio
import logging
from typing import Callable, Optional

from ..models import ParsedContent, ContentChunk
from ..utils.llm_client import get_llm_client

logger = logging.getLogger(__name__)


class HierarchicalSummarizer:
    """分层摘要器"""

    # 每批处理的块数
    BATCH_SIZE = 5
    # 合并摘要的阈值（字符数）
    MERGE_THRESHOLD = 8000

    def __init__(self):
        self.llm = get_llm_client()

    async def summarize(
        self,
        content: ParsedContent,
        progress_callback: Optional[Callable[[str, int, int], None]] = None,
    ) -> dict:
        """
        对内容进行分层摘要

        Args:
            content: 解析后的内容（需要已分块）
            progress_callback: 进度回调函数 (step_name, current, total)

        Returns:
            摘要结果字典
        """
        chunks = content.chunks
        if not chunks:
            logger.warning("内容未分块，使用原始文本")
            return {
                "chunk_summaries": [],
                "section_summaries": [],
                "global_summary": content.raw_text[:self.MERGE_THRESHOLD],
            }

        total_steps = len(chunks) + 2  # 块摘要 + 章节合并 + 全局整合

        # 第一层：对每个块进行摘要
        if progress_callback:
            progress_callback("生成块级摘要", 0, total_steps)

        chunk_summaries = await self._summarize_chunks(
            chunks, progress_callback, total_steps
        )

        # 第二层：合并相关块的摘要为章节摘要
        if progress_callback:
            progress_callback("合并章节摘要", len(chunks), total_steps)

        section_summaries = await self._merge_to_sections(chunk_summaries, chunks)

        # 第三层：生成全局摘要
        if progress_callback:
            progress_callback("生成全局摘要", len(chunks) + 1, total_steps)

        global_summary = await self._generate_global_summary(
            section_summaries, content.title
        )

        return {
            "chunk_summaries": chunk_summaries,
            "section_summaries": section_summaries,
            "global_summary": global_summary,
            "title": content.title,
            "metadata": content.metadata,
        }

    async def _summarize_chunks(
        self,
        chunks: list[ContentChunk],
        progress_callback: Optional[Callable],
        total_steps: int,
    ) -> list[dict]:
        """
        对所有块进行摘要

        Args:
            chunks: 内容块列表
            progress_callback: 进度回调
            total_steps: 总步骤数

        Returns:
            块摘要列表
        """
        chunk_summaries = []

        # 分批处理以避免过多并发
        for i in range(0, len(chunks), self.BATCH_SIZE):
            batch = chunks[i:i + self.BATCH_SIZE]
            tasks = []

            for chunk in batch:
                context = f"这是第 {chunk.index + 1}/{len(chunks)} 部分"
                if chunk.start_ref:
                    context += f"，位置：{chunk.start_ref}"

                tasks.append(self._summarize_single_chunk(chunk, context))

            # 并发处理批次
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            for j, result in enumerate(batch_results):
                chunk = batch[j]
                if isinstance(result, Exception):
                    logger.error(f"块 {chunk.index} 摘要失败: {str(result)}")
                    # 使用原文截取作为后备
                    summary = chunk.content[:500] + "..."
                else:
                    summary = result

                chunk_summaries.append({
                    "index": chunk.index,
                    "summary": summary,
                    "start_ref": chunk.start_ref,
                    "end_ref": chunk.end_ref,
                })

                if progress_callback:
                    progress_callback(
                        f"处理第 {chunk.index + 1}/{len(chunks)} 块",
                        chunk.index + 1,
                        total_steps,
                    )

        return chunk_summaries

    async def _summarize_single_chunk(
        self, chunk: ContentChunk, context: str
    ) -> str:
        """
        对单个块进行摘要

        Args:
            chunk: 内容块
            context: 上下文信息

        Returns:
            摘要文本
        """
        return await self.llm.summarize_chunk(chunk.content, context)

    async def _merge_to_sections(
        self, chunk_summaries: list[dict], chunks: list[ContentChunk]
    ) -> list[dict]:
        """
        将块摘要合并为章节摘要

        Args:
            chunk_summaries: 块摘要列表
            chunks: 原始块列表

        Returns:
            章节摘要列表
        """
        if len(chunk_summaries) <= 3:
            # 块数较少，直接合并
            combined = "\n\n".join([cs["summary"] for cs in chunk_summaries])
            return [{
                "section_name": "全文",
                "summary": combined,
                "chunk_range": f"1-{len(chunk_summaries)}",
            }]

        # 将块按一定数量分组为"章节"
        section_size = max(3, len(chunk_summaries) // 5)  # 大约分成5个章节
        sections = []

        for i in range(0, len(chunk_summaries), section_size):
            section_chunks = chunk_summaries[i:i + section_size]
            summaries = [cs["summary"] for cs in section_chunks]

            # 确定章节名称
            start_ref = section_chunks[0].get("start_ref", f"第 {i + 1} 块")
            end_ref = section_chunks[-1].get("start_ref", f"第 {i + len(section_chunks)} 块")
            section_name = f"{start_ref} - {end_ref}" if start_ref != end_ref else start_ref

            # 如果合并后文本过长，进行二次摘要
            combined = "\n\n".join(summaries)
            if len(combined) > self.MERGE_THRESHOLD:
                try:
                    combined = await self.llm.generate_section_summary(
                        summaries, section_name
                    )
                except Exception as e:
                    logger.error(f"章节摘要生成失败: {str(e)}")
                    combined = combined[:self.MERGE_THRESHOLD] + "..."

            sections.append({
                "section_name": section_name,
                "summary": combined,
                "chunk_range": f"{section_chunks[0]['index'] + 1}-{section_chunks[-1]['index'] + 1}",
            })

        return sections

    async def _generate_global_summary(
        self, section_summaries: list[dict], title: str
    ) -> str:
        """
        生成全局摘要

        Args:
            section_summaries: 章节摘要列表
            title: 资料标题

        Returns:
            全局摘要
        """
        combined = "\n\n---\n\n".join([
            f"【{s['section_name']}】\n{s['summary']}"
            for s in section_summaries
        ])

        prompt = f"""请为以下资料「{title}」生成一个全面的摘要。

各章节摘要：
{combined}

要求：
1. 使用简体中文
2. 整合各章节的核心内容
3. 突出资料的主要观点和框架
4. 保持逻辑连贯性
5. 长度控制在 800-1200 字"""

        try:
            return await self.llm.generate(prompt, max_tokens=2000)
        except Exception as e:
            logger.error(f"全局摘要生成失败: {str(e)}")
            # 返回章节摘要的组合作为后备
            return combined[:2000]
