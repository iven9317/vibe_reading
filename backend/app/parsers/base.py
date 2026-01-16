"""
解析器基类
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from ..models import ParsedContent, FileType, SourceType


class BaseParser(ABC):
    """解析器基类"""

    @abstractmethod
    async def parse(self, source: str, **kwargs) -> ParsedContent:
        """
        解析资料

        Args:
            source: 资料来源（文件路径或URL）
            **kwargs: 额外参数

        Returns:
            ParsedContent: 解析后的内容

        Raises:
            ParseError: 解析失败时抛出
        """
        pass

    @abstractmethod
    def can_parse(self, source: str) -> bool:
        """
        检查是否能解析该资料

        Args:
            source: 资料来源

        Returns:
            bool: 是否能解析
        """
        pass

    def get_file_extension(self, file_path: str) -> str:
        """获取文件扩展名（小写）"""
        return Path(file_path).suffix.lower()

    def get_file_name(self, file_path: str) -> str:
        """获取文件名（不含扩展名）"""
        return Path(file_path).stem


class ParseError(Exception):
    """解析错误"""

    def __init__(self, message: str, suggestion: Optional[str] = None):
        """
        Args:
            message: 错误信息
            suggestion: 建议操作
        """
        self.message = message
        self.suggestion = suggestion
        super().__init__(message)


def format_timestamp(seconds: float) -> str:
    """
    将秒数格式化为时间戳字符串

    Args:
        seconds: 秒数

    Returns:
        格式化的时间戳，如 "01:23:45" 或 "23:45"
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    else:
        return f"{minutes:02d}:{secs:02d}"


def format_page_ref(page_num: int) -> str:
    """
    格式化页码引用

    Args:
        page_num: 页码（从1开始）

    Returns:
        格式化的页码引用，如 "p.12"
    """
    return f"p.{page_num}"
