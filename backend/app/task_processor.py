"""
任务处理器 - 处理资料解析和学习成果生成的核心逻辑
"""
import asyncio
import logging
import os
from pathlib import Path
from typing import Optional, Callable

from .models import (
    Task, TaskStatus, TaskProgress, TaskResult,
    ParsedContent, SourceType, FileType
)
from .task_store import task_store
from .config import get_settings, EXTENSION_TO_TYPE
from .parsers import PDFParser, DocumentParser, MediaParser, YouTubeParser
from .parsers.base import ParseError
from .processors import ContentChunker, HierarchicalSummarizer
from .generators import SummaryGenerator, MindmapGenerator

logger = logging.getLogger(__name__)


class TaskProcessor:
    """任务处理器"""

    def __init__(self):
        self.settings = get_settings()
        # 初始化解析器
        self.pdf_parser = PDFParser()
        self.document_parser = DocumentParser()
        self.media_parser = MediaParser()
        self.youtube_parser = YouTubeParser()
        # 初始化处理器
        self.chunker = ContentChunker()
        self.summarizer = HierarchicalSummarizer()
        # 初始化生成器
        self.summary_generator = SummaryGenerator()
        self.mindmap_generator = MindmapGenerator()

    async def process_task(self, task_id: str):
        """
        处理任务的主入口

        Args:
            task_id: 任务ID
        """
        task = task_store.get_task(task_id)
        if not task:
            logger.error(f"任务不存在: {task_id}")
            return

        try:
            # 更新状态为处理中
            self._update_progress(task_id, TaskStatus.PROCESSING, "开始处理", 0, 5)

            # 第一步：解析资料
            self._update_progress(task_id, TaskStatus.PARSING, "解析资料中", 1, 5)
            parsed_content = await self._parse_source(task)

            # 第二步：内容分块
            self._update_progress(task_id, TaskStatus.CHUNKING, "分块处理中", 2, 5)
            parsed_content = self.chunker.chunk_content(parsed_content)

            # 第三步：分层摘要
            self._update_progress(task_id, TaskStatus.SUMMARIZING, "生成摘要中", 3, 5)
            summary_data = await self.summarizer.summarize(
                parsed_content,
                progress_callback=lambda step, curr, total: self._update_detail(
                    task_id, f"摘要进度: {step}"
                ),
            )

            # 第四步：生成学习成果
            self._update_progress(task_id, TaskStatus.GENERATING, "生成学习成果中", 4, 5)
            result = await self._generate_outputs(task, parsed_content, summary_data)

            # 完成
            task_store.update_task(
                task_id,
                status=TaskStatus.COMPLETED,
                result=result,
                progress=TaskProgress(
                    current_step="已完成",
                    total_steps=5,
                    current_step_index=5,
                    detail="处理完成",
                ),
            )
            logger.info(f"任务 {task_id} 处理完成")

        except ParseError as e:
            logger.error(f"任务 {task_id} 解析失败: {e.message}")
            task_store.update_task(
                task_id,
                status=TaskStatus.FAILED,
                error=e.message,
                suggestion=e.suggestion,
            )

        except Exception as e:
            logger.error(f"任务 {task_id} 处理失败: {str(e)}", exc_info=True)
            task_store.update_task(
                task_id,
                status=TaskStatus.FAILED,
                error=f"处理过程中发生错误：{str(e)}",
                suggestion="请检查文件格式是否正确，或稍后重试",
            )

    async def _parse_source(self, task: Task) -> ParsedContent:
        """
        解析资料来源

        Args:
            task: 任务对象

        Returns:
            解析后的内容
        """
        if task.source_type == SourceType.YOUTUBE:
            return await self.youtube_parser.parse(task.source_name)

        # 文件类型
        file_path = task.source_name
        ext = Path(file_path).suffix.lower()
        file_type = EXTENSION_TO_TYPE.get(ext)

        if file_type == "pdf":
            return await self.pdf_parser.parse(file_path)
        elif file_type in ["word", "text", "markdown"]:
            return await self.document_parser.parse(file_path)
        elif file_type in ["video", "audio"]:
            return await self.media_parser.parse(file_path)
        else:
            raise ParseError(
                f"不支持的文件格式：{ext}",
                "请上传 PDF、Word、TXT、MD、MP4、MP3 等支持的格式"
            )

    async def _generate_outputs(
        self,
        task: Task,
        content: ParsedContent,
        summary_data: dict,
    ) -> TaskResult:
        """
        生成学习成果文件

        Args:
            task: 任务对象
            content: 解析后的内容
            summary_data: 摘要数据

        Returns:
            任务结果
        """
        output_dir = self.settings.get_output_path()
        task_output_dir = output_dir / task.id
        task_output_dir.mkdir(parents=True, exist_ok=True)

        # 生成学习笔记
        summary_md = await self.summary_generator.generate(
            content.title,
            summary_data,
            source_type=task.source_type.value,
        )
        summary_file = task_output_dir / "summary.md"
        summary_file.write_text(summary_md, encoding="utf-8")

        # 生成思维导图
        mindmap_mmd = await self.mindmap_generator.generate(
            content.title,
            summary_data,
        )
        mindmap_file = task_output_dir / "mindmap.mmd"
        mindmap_file.write_text(mindmap_mmd, encoding="utf-8")

        return TaskResult(
            summary_md=summary_md,
            mindmap_mmd=mindmap_mmd,
            summary_file=str(summary_file),
            mindmap_file=str(mindmap_file),
        )

    def _update_progress(
        self,
        task_id: str,
        status: TaskStatus,
        step_name: str,
        current: int,
        total: int,
    ):
        """更新任务进度"""
        task_store.update_task(
            task_id,
            status=status,
            progress=TaskProgress(
                current_step=step_name,
                total_steps=total,
                current_step_index=current,
            ),
        )

    def _update_detail(self, task_id: str, detail: str):
        """更新任务详情"""
        task = task_store.get_task(task_id)
        if task and task.progress:
            task.progress.detail = detail
            task_store.update_task(task_id, progress=task.progress)


# 全局处理器实例
task_processor = TaskProcessor()
