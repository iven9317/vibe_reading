"""
PDF 解析器 - 支持文本提取和页码保留
"""
import logging
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF

from .base import BaseParser, ParseError, format_page_ref
from ..models import ParsedContent, FileType, SourceType, ContentChunk
from ..config import get_settings

logger = logging.getLogger(__name__)


class PDFParser(BaseParser):
    """PDF 文件解析器"""

    SUPPORTED_EXTENSIONS = [".pdf"]
    # 每页文本少于此字符数则认为可能是扫描版
    MIN_TEXT_PER_PAGE = 50

    def can_parse(self, source: str) -> bool:
        """检查是否能解析该文件"""
        ext = self.get_file_extension(source)
        return ext in self.SUPPORTED_EXTENSIONS

    async def parse(self, source: str, **kwargs) -> ParsedContent:
        """
        解析 PDF 文件

        Args:
            source: PDF 文件路径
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

        try:
            doc = fitz.open(str(file_path))
        except Exception as e:
            raise ParseError(
                f"无法打开 PDF 文件：{str(e)}",
                "请确保文件是有效的 PDF 格式，未损坏且未加密"
            )

        title = self.get_file_name(source)
        total_pages = len(doc)
        pages_content = []
        low_text_pages = []

        for page_num in range(total_pages):
            try:
                page = doc[page_num]
                text = page.get_text("text")

                # 检查是否为低文本页面（可能是扫描版）
                if len(text.strip()) < self.MIN_TEXT_PER_PAGE:
                    low_text_pages.append(page_num + 1)
                    # 尝试 OCR（如果安装了相关依赖）
                    ocr_text = self._try_ocr(page)
                    if ocr_text:
                        text = ocr_text

                pages_content.append({
                    "page": page_num + 1,
                    "text": text.strip(),
                    "ref": format_page_ref(page_num + 1)
                })
            except Exception as e:
                logger.warning(f"解析第 {page_num + 1} 页时出错: {str(e)}")
                pages_content.append({
                    "page": page_num + 1,
                    "text": "",
                    "ref": format_page_ref(page_num + 1)
                })

        doc.close()

        # 合并所有页面文本
        raw_text = ""
        for pc in pages_content:
            if pc["text"]:
                raw_text += f"\n\n【{pc['ref']}】\n{pc['text']}"

        raw_text = raw_text.strip()

        if not raw_text:
            raise ParseError(
                "PDF 文件中未能提取到任何文本内容",
                "这可能是一个纯图片的扫描版 PDF，请尝试使用 OCR 工具处理后再上传"
            )

        # 构建元数据
        metadata = {
            "total_pages": total_pages,
            "low_text_pages": low_text_pages,
            "pages_content": pages_content,
        }

        # 如果有大量低文本页面，记录警告
        if len(low_text_pages) > total_pages * 0.3:
            logger.warning(
                f"PDF 中有 {len(low_text_pages)}/{total_pages} 页文本较少，"
                "可能是扫描版"
            )

        return ParsedContent(
            title=title,
            source_type=SourceType.FILE,
            file_type=FileType.PDF,
            total_pages=total_pages,
            raw_text=raw_text,
            metadata=metadata,
        )

    def _try_ocr(self, page) -> Optional[str]:
        """
        尝试对页面进行 OCR

        Args:
            page: PyMuPDF 页面对象

        Returns:
            OCR 提取的文本，失败则返回 None
        """
        try:
            # 尝试使用 PyMuPDF 的内置 OCR（需要 Tesseract）
            # 这里是可选功能，如果没有安装 Tesseract 则跳过
            pix = page.get_pixmap(dpi=150)
            # 这里可以集成其他 OCR 库如 pytesseract
            # 目前返回 None，表示 OCR 未启用
            return None
        except Exception as e:
            logger.debug(f"OCR 处理失败: {str(e)}")
            return None

    def extract_chapters(self, doc) -> list[dict]:
        """
        尝试从 PDF 书签/目录中提取章节结构

        Args:
            doc: PyMuPDF 文档对象

        Returns:
            章节列表
        """
        chapters = []
        try:
            toc = doc.get_toc()
            for item in toc:
                level, title, page = item[:3]
                chapters.append({
                    "level": level,
                    "title": title,
                    "page": page,
                })
        except Exception as e:
            logger.debug(f"无法提取目录: {str(e)}")

        return chapters
