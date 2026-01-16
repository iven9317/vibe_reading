"""
数据模型定义
"""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    PARSING = "parsing"
    CHUNKING = "chunking"
    SUMMARIZING = "summarizing"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class SourceType(str, Enum):
    """资料来源类型"""
    FILE = "file"
    YOUTUBE = "youtube"


class FileType(str, Enum):
    """文件类型"""
    VIDEO = "video"
    AUDIO = "audio"
    PDF = "pdf"
    WORD = "word"
    TEXT = "text"
    MARKDOWN = "markdown"


class ContentChunk(BaseModel):
    """内容块"""
    index: int = Field(..., description="块索引")
    content: str = Field(..., description="块内容")
    start_ref: Optional[str] = Field(None, description="起始引用（页码或时间戳）")
    end_ref: Optional[str] = Field(None, description="结束引用")
    summary: Optional[str] = Field(None, description="块摘要")


class ParsedContent(BaseModel):
    """解析后的内容"""
    title: str = Field(..., description="资料标题")
    source_type: SourceType = Field(..., description="来源类型")
    file_type: Optional[FileType] = Field(None, description="文件类型")
    total_pages: Optional[int] = Field(None, description="总页数（PDF）")
    total_duration: Optional[str] = Field(None, description="总时长（音视频）")
    raw_text: str = Field(..., description="原始文本")
    chunks: list[ContentChunk] = Field(default_factory=list, description="分块内容")
    metadata: dict = Field(default_factory=dict, description="元数据")


class TaskCreate(BaseModel):
    """创建任务请求"""
    youtube_url: Optional[str] = Field(None, description="YouTube 链接")


class TaskProgress(BaseModel):
    """任务进度"""
    current_step: str = Field(..., description="当前步骤")
    total_steps: int = Field(..., description="总步骤数")
    current_step_index: int = Field(..., description="当前步骤索引")
    detail: Optional[str] = Field(None, description="详细信息")


class TaskResult(BaseModel):
    """任务结果"""
    summary_md: Optional[str] = Field(None, description="学习笔记内容")
    mindmap_mmd: Optional[str] = Field(None, description="思维导图内容")
    summary_file: Optional[str] = Field(None, description="学习笔记文件路径")
    mindmap_file: Optional[str] = Field(None, description="思维导图文件路径")


class Task(BaseModel):
    """任务模型"""
    id: str = Field(..., description="任务ID")
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="任务状态")
    status_name: str = Field(default="排队中", description="状态中文名")
    source_type: SourceType = Field(..., description="来源类型")
    source_name: str = Field(..., description="来源名称（文件名或链接）")
    file_type: Optional[FileType] = Field(None, description="文件类型")
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")
    progress: Optional[TaskProgress] = Field(None, description="进度信息")
    result: Optional[TaskResult] = Field(None, description="结果")
    error: Optional[str] = Field(None, description="错误信息")
    suggestion: Optional[str] = Field(None, description="建议操作")

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class TaskResponse(BaseModel):
    """任务响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="消息")
    task: Optional[Task] = Field(None, description="任务信息")


class TaskListResponse(BaseModel):
    """任务列表响应"""
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="消息")
    tasks: list[Task] = Field(default_factory=list, description="任务列表")
    total: int = Field(default=0, description="总数")


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str = Field(..., description="状态")
    message: str = Field(..., description="消息")
    version: str = Field(..., description="版本")
    config_errors: list[str] = Field(default_factory=list, description="配置错误")
