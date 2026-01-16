"""
内容分块器 - 将长文本分割为可处理的块
"""
import logging
import re
from typing import Optional

from ..models import ParsedContent, ContentChunk
from ..config import get_settings

logger = logging.getLogger(__name__)


class ContentChunker:
    """内容分块器"""

    def __init__(self):
        self.settings = get_settings()
        self.chunk_size = self.settings.chunk_size
        self.chunk_overlap = self.settings.chunk_overlap

    def chunk_content(self, content: ParsedContent) -> ParsedContent:
        """
        对解析后的内容进行分块

        Args:
            content: 解析后的内容

        Returns:
            添加了分块信息的内容
        """
        raw_text = content.raw_text

        # 根据内容类型选择分块策略
        if content.file_type and content.file_type.value == "pdf":
            chunks = self._chunk_by_pages(content)
        elif content.metadata.get("headings"):
            chunks = self._chunk_by_structure(raw_text, content.metadata["headings"])
        else:
            chunks = self._chunk_by_size(raw_text)

        content.chunks = chunks
        logger.info(f"内容已分为 {len(chunks)} 个块")
        return content

    def _chunk_by_pages(self, content: ParsedContent) -> list[ContentChunk]:
        """
        按页码分块（适用于 PDF）

        Args:
            content: 解析后的内容

        Returns:
            内容块列表
        """
        pages_content = content.metadata.get("pages_content", [])
        if not pages_content:
            return self._chunk_by_size(content.raw_text)

        chunks = []
        current_chunk = ""
        current_start_page = 1
        current_end_page = 1

        for page_data in pages_content:
            page_text = page_data.get("text", "")
            page_num = page_data.get("page", 1)

            if not page_text.strip():
                continue

            # 检查是否需要新建块
            if len(current_chunk) + len(page_text) > self.chunk_size:
                if current_chunk:
                    chunks.append(ContentChunk(
                        index=len(chunks),
                        content=current_chunk.strip(),
                        start_ref=f"p.{current_start_page}",
                        end_ref=f"p.{current_end_page}",
                    ))

                current_chunk = page_text
                current_start_page = page_num
                current_end_page = page_num
            else:
                if not current_chunk:
                    current_start_page = page_num
                current_chunk += f"\n\n{page_text}"
                current_end_page = page_num

        # 添加最后一个块
        if current_chunk.strip():
            chunks.append(ContentChunk(
                index=len(chunks),
                content=current_chunk.strip(),
                start_ref=f"p.{current_start_page}",
                end_ref=f"p.{current_end_page}",
            ))

        return chunks

    def _chunk_by_structure(
        self, text: str, headings: list[dict]
    ) -> list[ContentChunk]:
        """
        按文档结构分块（适用于有标题的文档）

        Args:
            text: 原始文本
            headings: 标题列表

        Returns:
            内容块列表
        """
        if not headings:
            return self._chunk_by_size(text)

        chunks = []
        lines = text.split("\n")

        # 找到每个标题的位置
        heading_positions = []
        for i, line in enumerate(lines):
            stripped = line.strip()
            for h in headings:
                if h["text"] in stripped:
                    heading_positions.append({
                        "line": i,
                        "level": h["level"],
                        "title": h["text"],
                    })
                    break

        # 按主要标题（1-2级）分割
        section_starts = []
        for hp in heading_positions:
            if hp["level"] <= 2:
                section_starts.append(hp)

        # 构建分块
        for i, start in enumerate(section_starts):
            start_line = start["line"]
            end_line = section_starts[i + 1]["line"] if i + 1 < len(section_starts) else len(lines)

            section_text = "\n".join(lines[start_line:end_line])
            section_title = start["title"]

            # 如果章节过长，进一步分块
            if len(section_text) > self.chunk_size:
                sub_chunks = self._chunk_by_size(section_text)
                for j, sub_chunk in enumerate(sub_chunks):
                    sub_chunk.start_ref = f"{section_title} (第{j+1}部分)"
                    sub_chunk.index = len(chunks)
                    chunks.append(sub_chunk)
            else:
                chunks.append(ContentChunk(
                    index=len(chunks),
                    content=section_text.strip(),
                    start_ref=section_title,
                ))

        # 如果没有找到合适的分割点，使用基础分块
        if not chunks:
            return self._chunk_by_size(text)

        return chunks

    def _chunk_by_size(self, text: str) -> list[ContentChunk]:
        """
        按大小分块（基础策略）

        Args:
            text: 原始文本

        Returns:
            内容块列表
        """
        chunks = []

        # 尝试在句子边界分割
        sentences = self._split_into_sentences(text)

        current_chunk = ""
        chunk_start_idx = 0

        for i, sentence in enumerate(sentences):
            if len(current_chunk) + len(sentence) > self.chunk_size:
                if current_chunk:
                    chunks.append(ContentChunk(
                        index=len(chunks),
                        content=current_chunk.strip(),
                        start_ref=f"段落 {chunk_start_idx + 1}",
                    ))

                # 保留重叠部分
                overlap_text = current_chunk[-self.chunk_overlap:] if len(current_chunk) > self.chunk_overlap else ""
                current_chunk = overlap_text + sentence
                chunk_start_idx = i
            else:
                current_chunk += sentence

        # 添加最后一个块
        if current_chunk.strip():
            chunks.append(ContentChunk(
                index=len(chunks),
                content=current_chunk.strip(),
                start_ref=f"段落 {chunk_start_idx + 1}",
            ))

        return chunks

    def _split_into_sentences(self, text: str) -> list[str]:
        """
        将文本分割为句子

        Args:
            text: 原始文本

        Returns:
            句子列表
        """
        # 中文和英文句子分割模式
        sentence_endings = r'([。！？.!?][\s\n]*|[\n]{2,})'
        parts = re.split(sentence_endings, text)

        sentences = []
        current = ""

        for part in parts:
            current += part
            if re.match(sentence_endings, part):
                if current.strip():
                    sentences.append(current)
                current = ""

        if current.strip():
            sentences.append(current)

        return sentences

    def _extract_timestamp_ref(self, text: str) -> Optional[str]:
        """
        从文本中提取时间戳引用

        Args:
            text: 文本

        Returns:
            时间戳引用
        """
        match = re.search(r'【(\d{2}:\d{2}(?::\d{2})?)】', text)
        if match:
            return match.group(1)
        return None
