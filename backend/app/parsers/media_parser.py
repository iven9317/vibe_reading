"""
音视频解析器 - 使用 Whisper 进行语音转文字
"""
import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

import whisper
from pydub import AudioSegment

from .base import BaseParser, ParseError, format_timestamp
from ..models import ParsedContent, FileType, SourceType
from ..config import get_settings

logger = logging.getLogger(__name__)


class MediaParser(BaseParser):
    """音视频文件解析器"""

    VIDEO_EXTENSIONS = [".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".wmv"]
    AUDIO_EXTENSIONS = [".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".wma"]

    def __init__(self):
        self.settings = get_settings()
        self._model = None

    @property
    def model(self):
        """延迟加载 Whisper 模型"""
        if self._model is None:
            logger.info(f"加载 Whisper 模型: {self.settings.whisper_model}")
            self._model = whisper.load_model(self.settings.whisper_model)
        return self._model

    def can_parse(self, source: str) -> bool:
        """检查是否能解析该文件"""
        ext = self.get_file_extension(source)
        return ext in self.VIDEO_EXTENSIONS or ext in self.AUDIO_EXTENSIONS

    def get_file_type(self, source: str) -> FileType:
        """获取文件类型"""
        ext = self.get_file_extension(source)
        if ext in self.VIDEO_EXTENSIONS:
            return FileType.VIDEO
        return FileType.AUDIO

    async def parse(self, source: str, **kwargs) -> ParsedContent:
        """
        解析音视频文件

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
        file_type = self.get_file_type(source)
        title = self.get_file_name(source)

        # 检查文件大小
        file_size_mb = file_path.stat().st_size / (1024 * 1024)
        if file_size_mb > self.settings.max_file_size_mb:
            raise ParseError(
                f"文件过大（{file_size_mb:.1f}MB），超过最大限制 {self.settings.max_file_size_mb}MB",
                "请将文件压缩或分割后重新上传"
            )

        # 如果是视频，先提取音频
        audio_path = source
        temp_audio = None

        if file_type == FileType.VIDEO:
            try:
                audio_path, temp_audio = await self._extract_audio(source)
            except Exception as e:
                raise ParseError(
                    f"从视频中提取音频失败：{str(e)}",
                    "请检查视频文件是否完整，或尝试转换为 mp4 格式后重试"
                )

        try:
            # 使用 Whisper 进行转写
            result = await self._transcribe(audio_path)
        except Exception as e:
            raise ParseError(
                f"音频转写失败：{str(e)}",
                "请确保音频质量足够，或尝试转换为 mp3 格式后重试"
            )
        finally:
            # 清理临时文件
            if temp_audio and os.path.exists(temp_audio):
                os.remove(temp_audio)

        # 构建带时间戳的文本
        raw_text = self._build_timestamped_text(result["segments"])
        total_duration = format_timestamp(result.get("duration", 0))

        metadata = {
            "language": result.get("language", "unknown"),
            "duration": result.get("duration", 0),
            "segments": result["segments"],
        }

        return ParsedContent(
            title=title,
            source_type=SourceType.FILE,
            file_type=file_type,
            total_duration=total_duration,
            raw_text=raw_text,
            metadata=metadata,
        )

    async def _extract_audio(self, video_path: str) -> tuple[str, str]:
        """
        从视频中提取音频

        Args:
            video_path: 视频文件路径

        Returns:
            (音频文件路径, 临时文件路径)
        """
        try:
            # 创建临时文件
            temp_dir = tempfile.gettempdir()
            temp_audio = os.path.join(temp_dir, f"audio_{os.getpid()}.wav")

            # 使用 pydub 提取音频
            video = AudioSegment.from_file(video_path)
            video.export(temp_audio, format="wav")

            return temp_audio, temp_audio
        except Exception as e:
            logger.error(f"音频提取失败: {str(e)}")
            raise

    async def _transcribe(self, audio_path: str) -> dict:
        """
        使用 Whisper 进行音频转写

        Args:
            audio_path: 音频文件路径

        Returns:
            转写结果
        """
        try:
            # 使用 Whisper 进行转写
            result = self.model.transcribe(
                audio_path,
                language=None,  # 自动检测语言
                verbose=False,
                task="transcribe",
            )

            # 处理段落信息
            segments = []
            for seg in result.get("segments", []):
                segments.append({
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"].strip(),
                    "start_ref": format_timestamp(seg["start"]),
                    "end_ref": format_timestamp(seg["end"]),
                })

            return {
                "text": result.get("text", ""),
                "language": result.get("language", "unknown"),
                "segments": segments,
                "duration": segments[-1]["end"] if segments else 0,
            }
        except Exception as e:
            logger.error(f"Whisper 转写失败: {str(e)}")
            raise

    def _build_timestamped_text(self, segments: list[dict]) -> str:
        """
        构建带时间戳的文本

        Args:
            segments: 段落列表

        Returns:
            带时间戳的文本
        """
        lines = []
        current_minute = -1

        for seg in segments:
            # 每分钟添加一个时间戳标记
            minute = int(seg["start"] // 60)
            if minute != current_minute:
                current_minute = minute
                timestamp = format_timestamp(minute * 60)
                lines.append(f"\n【{timestamp}】")

            lines.append(seg["text"])

        return " ".join(lines).strip()
