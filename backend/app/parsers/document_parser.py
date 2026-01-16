"""
文档解析器 - 支持 Word/txt/Markdown 文件
"""
import logging
import re
from pathlib import Path
from typing import Optional

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from .base import BaseParser, ParseError
from ..models import ParsedContent, FileType, SourceType

logger = logging.getLogger(__name__)


class DocumentParser(BaseParser):
    """文档文件解析器"""

    SUPPORTED_EXTENSIONS = {
        ".doc": FileType.WORD,
        ".docx": FileType.WORD,
        ".txt": FileType.TEXT,
        ".md": FileType.MARKDOWN,
    }

    def can_parse(self, source: str) -> bool:
        """检查是否能解析该文件"""
        ext = self.get_file_extension(source)
        return ext in self.SUPPORTED_EXTENSIONS

    async def parse(self, source: str, **kwargs) -> ParsedContent:
        """
        解析文档文件

        Args:
            source: 文件路径
            **kwargs: 额外参数

        Returns:
            ParsedContent: 解析后的内容
        """
        file_path = Path(source)
        if not file_path.exists():
            raise ParseError(
                f"文件不存在：{source}",
                "请检查文件路径是否正确"
            )

        ext = self.get_file_extension(source)
        file_type = self.SUPPORTED_EXTENSIONS.get(ext)
        title = self.get_file_name(source)

        if ext in [".doc", ".docx"]:
            raw_text, metadata = await self._parse_word(file_path)
        elif ext == ".txt":
            raw_text, metadata = await self._parse_text(file_path)
        elif ext == ".md":
            raw_text, metadata = await self._parse_markdown(file_path)
        else:
            raise ParseError(
                f"不支持的文件格式：{ext}",
                "请上传 doc、docx、txt 或 md 格式的文件"
            )

        if not raw_text.strip():
            raise ParseError(
                "文件内容为空",
                "请确保文件中包含有效的文本内容"
            )

        return ParsedContent(
            title=title,
            source_type=SourceType.FILE,
            file_type=file_type,
            raw_text=raw_text,
            metadata=metadata,
        )

    async def _parse_word(self, file_path: Path) -> tuple[str, dict]:
        """
        解析 Word 文件

        Args:
            file_path: 文件路径

        Returns:
            (文本内容, 元数据)
        """
        try:
            doc = Document(str(file_path))
        except PackageNotFoundError:
            raise ParseError(
                "无法打开 Word 文件",
                "请确保文件是有效的 Word 格式（.docx），如果是旧版 .doc 格式，请先转换为 .docx"
            )
        except Exception as e:
            raise ParseError(
                f"解析 Word 文件失败：{str(e)}",
                "请确保文件未损坏且格式正确"
            )

        paragraphs = []
        headings = []

        for para in doc.paragraphs:
            text = para.text.strip()
            if not text:
                continue

            # 检测标题
            if para.style and para.style.name.startswith("Heading"):
                level = self._get_heading_level(para.style.name)
                headings.append({"level": level, "text": text})
                paragraphs.append(f"\n{'#' * level} {text}\n")
            else:
                paragraphs.append(text)

        raw_text = "\n\n".join(paragraphs)
        metadata = {
            "headings": headings,
            "paragraph_count": len(doc.paragraphs),
        }

        return raw_text, metadata

    async def _parse_text(self, file_path: Path) -> tuple[str, dict]:
        """
        解析纯文本文件

        Args:
            file_path: 文件路径

        Returns:
            (文本内容, 元数据)
        """
        encodings = ["utf-8", "gbk", "gb2312", "utf-16", "latin-1"]

        for encoding in encodings:
            try:
                with open(file_path, "r", encoding=encoding) as f:
                    raw_text = f.read()
                metadata = {
                    "encoding": encoding,
                    "char_count": len(raw_text),
                }
                return raw_text, metadata
            except UnicodeDecodeError:
                continue
            except Exception as e:
                raise ParseError(
                    f"读取文件失败：{str(e)}",
                    "请检查文件是否可访问"
                )

        raise ParseError(
            "无法识别文件编码",
            "请将文件转换为 UTF-8 编码后重试"
        )

    async def _parse_markdown(self, file_path: Path) -> tuple[str, dict]:
        """
        解析 Markdown 文件

        Args:
            file_path: 文件路径

        Returns:
            (文本内容, 元数据)
        """
        raw_text, base_metadata = await self._parse_text(file_path)

        # 提取 Markdown 标题结构
        headings = []
        heading_pattern = r"^(#{1,6})\s+(.+)$"

        for line in raw_text.split("\n"):
            match = re.match(heading_pattern, line.strip())
            if match:
                level = len(match.group(1))
                text = match.group(2)
                headings.append({"level": level, "text": text})

        metadata = {
            **base_metadata,
            "headings": headings,
            "is_markdown": True,
        }

        return raw_text, metadata

    def _get_heading_level(self, style_name: str) -> int:
        """
        从 Word 样式名称获取标题级别

        Args:
            style_name: 样式名称

        Returns:
            标题级别 (1-6)
        """
        if "Heading 1" in style_name or style_name == "Heading1":
            return 1
        elif "Heading 2" in style_name or style_name == "Heading2":
            return 2
        elif "Heading 3" in style_name or style_name == "Heading3":
            return 3
        elif "Heading 4" in style_name or style_name == "Heading4":
            return 4
        elif "Heading 5" in style_name or style_name == "Heading5":
            return 5
        elif "Heading 6" in style_name or style_name == "Heading6":
            return 6
        else:
            # 尝试从名称中提取数字
            match = re.search(r"(\d)", style_name)
            if match:
                level = int(match.group(1))
                return min(max(level, 1), 6)
            return 1
