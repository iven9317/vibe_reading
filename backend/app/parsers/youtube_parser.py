"""
YouTube 解析器 - 获取视频字幕/转写
"""
import logging
import re
from typing import Optional
from urllib.parse import urlparse, parse_qs

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

from .base import BaseParser, ParseError, format_timestamp
from ..models import ParsedContent, FileType, SourceType

logger = logging.getLogger(__name__)


class YouTubeParser(BaseParser):
    """YouTube 视频解析器"""

    YOUTUBE_PATTERNS = [
        r"(?:https?://)?(?:www\.)?youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})",
        r"(?:https?://)?(?:www\.)?youtu\.be/([a-zA-Z0-9_-]{11})",
        r"(?:https?://)?(?:www\.)?youtube\.com/embed/([a-zA-Z0-9_-]{11})",
        r"(?:https?://)?(?:www\.)?youtube\.com/v/([a-zA-Z0-9_-]{11})",
    ]

    # 优先使用的字幕语言顺序
    PREFERRED_LANGUAGES = ["zh-Hans", "zh-CN", "zh", "zh-TW", "en"]

    def can_parse(self, source: str) -> bool:
        """检查是否是 YouTube 链接"""
        return self.extract_video_id(source) is not None

    def extract_video_id(self, url: str) -> Optional[str]:
        """
        从 URL 中提取 YouTube 视频 ID

        Args:
            url: YouTube 链接

        Returns:
            视频 ID，无效则返回 None
        """
        for pattern in self.YOUTUBE_PATTERNS:
            match = re.search(pattern, url)
            if match:
                return match.group(1)

        # 尝试解析 URL 参数
        try:
            parsed = urlparse(url)
            if "youtube.com" in parsed.netloc or "youtu.be" in parsed.netloc:
                params = parse_qs(parsed.query)
                if "v" in params:
                    return params["v"][0]
        except Exception:
            pass

        return None

    async def parse(self, source: str, **kwargs) -> ParsedContent:
        """
        解析 YouTube 视频

        Args:
            source: YouTube 链接
            **kwargs: 额外参数

        Returns:
            ParsedContent: 解析后的内容
        """
        video_id = self.extract_video_id(source)
        if not video_id:
            raise ParseError(
                "无效的 YouTube 链接，无法提取视频 ID",
                "请检查链接格式是否正确，例如：https://www.youtube.com/watch?v=VIDEO_ID"
            )

        try:
            # 获取可用的字幕列表
            transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)

            # 尝试获取字幕
            transcript = None
            used_language = None

            # 首先尝试手动上传的字幕
            for lang in self.PREFERRED_LANGUAGES:
                try:
                    transcript = transcript_list.find_manually_created_transcript([lang])
                    used_language = lang
                    break
                except NoTranscriptFound:
                    continue

            # 如果没有手动字幕，尝试自动生成的字幕
            if transcript is None:
                for lang in self.PREFERRED_LANGUAGES:
                    try:
                        transcript = transcript_list.find_generated_transcript([lang])
                        used_language = lang
                        break
                    except NoTranscriptFound:
                        continue

            # 如果还是没有，尝试获取任何可用的字幕并翻译
            if transcript is None:
                try:
                    # 获取第一个可用的字幕
                    available = list(transcript_list)
                    if available:
                        transcript = available[0]
                        # 尝试翻译为中文
                        try:
                            transcript = transcript.translate("zh-Hans")
                            used_language = "zh-Hans (翻译)"
                        except Exception:
                            used_language = transcript.language
                except Exception:
                    pass

            if transcript is None:
                raise ParseError(
                    "无法获取该视频的字幕",
                    "该视频可能没有字幕或字幕已被禁用。建议：下载视频文件后上传，系统将自动进行语音转写"
                )

            # 获取字幕内容
            transcript_data = transcript.fetch()

        except TranscriptsDisabled:
            raise ParseError(
                "该视频的字幕功能已被禁用",
                "视频作者禁用了字幕功能。建议：下载视频文件后上传，系统将自动进行语音转写"
            )
        except VideoUnavailable:
            raise ParseError(
                "视频不可用",
                "视频可能已被删除、设为私密或受地区限制。请检查视频链接是否正确"
            )
        except NoTranscriptFound:
            raise ParseError(
                "未找到该视频的字幕",
                "该视频没有可用的字幕。建议：下载视频文件后上传，系统将自动进行语音转写"
            )
        except Exception as e:
            logger.error(f"获取 YouTube 字幕失败: {str(e)}")
            raise ParseError(
                f"获取字幕时发生错误：{str(e)}",
                "请稍后重试，或下载视频文件后上传"
            )

        # 构建带时间戳的文本
        raw_text = self._build_timestamped_text(transcript_data)

        # 计算总时长
        if transcript_data:
            last_entry = transcript_data[-1]
            total_seconds = last_entry["start"] + last_entry.get("duration", 0)
            total_duration = format_timestamp(total_seconds)
        else:
            total_duration = "00:00"

        # 获取视频标题（如果可能）
        title = f"YouTube 视频 ({video_id})"

        metadata = {
            "video_id": video_id,
            "url": source,
            "language": used_language,
            "transcript_entries": len(transcript_data),
            "transcript_data": transcript_data,
        }

        return ParsedContent(
            title=title,
            source_type=SourceType.YOUTUBE,
            file_type=FileType.VIDEO,
            total_duration=total_duration,
            raw_text=raw_text,
            metadata=metadata,
        )

    def _build_timestamped_text(self, transcript_data: list[dict]) -> str:
        """
        构建带时间戳的文本

        Args:
            transcript_data: 字幕数据列表

        Returns:
            带时间戳的文本
        """
        lines = []
        current_minute = -1

        for entry in transcript_data:
            start = entry.get("start", 0)
            text = entry.get("text", "").strip()

            if not text:
                continue

            # 每分钟添加一个时间戳标记
            minute = int(start // 60)
            if minute != current_minute:
                current_minute = minute
                timestamp = format_timestamp(minute * 60)
                lines.append(f"\n【{timestamp}】")

            lines.append(text)

        return " ".join(lines).strip()
