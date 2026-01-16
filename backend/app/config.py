"""
配置模块 - 从环境变量加载所有配置项
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """应用配置类"""

    # OpenAI 配置
    openai_api_key: str = ""
    openai_api_base: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # Redis 配置
    redis_url: str = "redis://localhost:6379/0"

    # 文件存储配置
    upload_dir: str = "./uploads"
    output_dir: str = "./outputs"
    max_file_size_mb: int = 500

    # Whisper 配置
    whisper_model: str = "base"

    # 内容处理配置
    chunk_size: int = 4000
    chunk_overlap: int = 200
    llm_timeout: int = 120
    llm_retry_count: int = 3

    # 服务器配置
    backend_port: int = 8000
    frontend_port: int = 3000
    debug: bool = False

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    def get_upload_path(self) -> Path:
        """获取上传目录的绝对路径"""
        path = Path(self.upload_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path.absolute()

    def get_output_path(self) -> Path:
        """获取输出目录的绝对路径"""
        path = Path(self.output_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path.absolute()

    def validate_config(self) -> list[str]:
        """验证配置，返回错误信息列表"""
        errors = []
        if not self.openai_api_key:
            errors.append("未配置 OPENAI_API_KEY，无法进行内容生成")
        return errors


@lru_cache()
def get_settings() -> Settings:
    """获取配置单例"""
    return Settings()


# 支持的文件类型映射
SUPPORTED_FILE_TYPES = {
    # 视频格式
    "video": [".mp4", ".mov", ".mkv", ".avi", ".webm", ".flv", ".wmv"],
    # 音频格式
    "audio": [".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".wma"],
    # 文档格式
    "pdf": [".pdf"],
    "word": [".doc", ".docx"],
    "text": [".txt"],
    "markdown": [".md"],
}

# 反向映射：扩展名 -> 类型
EXTENSION_TO_TYPE = {}
for file_type, extensions in SUPPORTED_FILE_TYPES.items():
    for ext in extensions:
        EXTENSION_TO_TYPE[ext] = file_type

# 任务状态中文名称
TASK_STATUS_NAMES = {
    "pending": "排队中",
    "processing": "处理中",
    "parsing": "解析资料中",
    "chunking": "分块处理中",
    "summarizing": "生成摘要中",
    "generating": "生成学习成果中",
    "completed": "已完成",
    "failed": "失败",
}

# 错误信息模板
ERROR_MESSAGES = {
    "unsupported_format": "不支持的文件格式「{format}」，请上传支持的格式：{supported}",
    "file_too_large": "文件过大（{size}MB），最大支持 {max_size}MB",
    "parse_failed": "文件解析失败：{reason}。建议：{suggestion}",
    "transcribe_failed": "音视频转写失败：{reason}。建议：{suggestion}",
    "youtube_no_transcript": "无法获取 YouTube 视频字幕。建议：请下载视频文件后上传，系统将自动转写",
    "youtube_invalid_url": "无效的 YouTube 链接，请检查链接格式",
    "llm_failed": "AI 处理失败：{reason}。系统将自动重试，如持续失败请稍后再试",
    "timeout": "处理超时，文件可能过大。建议：尝试分割文件后重新上传",
}
