"""
FastAPI 主应用
"""
import asyncio
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings, EXTENSION_TO_TYPE, SUPPORTED_FILE_TYPES
from .models import (
    Task, TaskStatus, TaskCreate, TaskResponse, TaskListResponse,
    HealthResponse, SourceType, FileType
)
from .task_store import task_store
from .task_processor import task_processor
from .parsers.youtube_parser import YouTubeParser

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# 创建 FastAPI 应用
app = FastAPI(
    title="学习资料解析与学习成果生成工具",
    description="支持多种格式的学习资料解析，自动生成结构化学习笔记和思维导图",
    version="1.0.0",
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings = get_settings()


@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    # 确保目录存在
    settings.get_upload_path()
    settings.get_output_path()
    logger.info("应用启动完成")


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """健康检查接口"""
    config_errors = settings.validate_config()
    return HealthResponse(
        status="健康" if not config_errors else "配置警告",
        message="服务运行中" if not config_errors else "服务运行中，但存在配置问题",
        version="1.0.0",
        config_errors=config_errors,
    )


@app.post("/api/tasks/upload", response_model=TaskResponse)
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """
    上传文件并创建处理任务

    支持的格式：
    - 视频：mp4, mov, mkv, avi, webm
    - 音频：mp3, wav, m4a
    - 文档：pdf, doc, docx, txt, md
    """
    # 检查文件扩展名
    filename = file.filename or "unknown"
    ext = Path(filename).suffix.lower()

    if ext not in EXTENSION_TO_TYPE:
        supported = []
        for exts in SUPPORTED_FILE_TYPES.values():
            supported.extend(exts)
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件格式「{ext}」，支持的格式：{', '.join(supported)}"
        )

    # 检查文件大小
    file_content = await file.read()
    file_size_mb = len(file_content) / (1024 * 1024)

    if file_size_mb > settings.max_file_size_mb:
        raise HTTPException(
            status_code=400,
            detail=f"文件过大（{file_size_mb:.1f}MB），最大支持 {settings.max_file_size_mb}MB"
        )

    # 保存文件
    task_id = str(uuid.uuid4())
    upload_dir = settings.get_upload_path()
    file_path = upload_dir / f"{task_id}_{filename}"

    with open(file_path, "wb") as f:
        f.write(file_content)

    # 创建任务
    file_type = FileType(EXTENSION_TO_TYPE[ext])
    task = Task(
        id=task_id,
        status=TaskStatus.PENDING,
        status_name="排队中",
        source_type=SourceType.FILE,
        source_name=str(file_path),
        file_type=file_type,
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    task_store.create_task(task)

    # 添加后台处理任务
    background_tasks.add_task(process_task_async, task_id)

    logger.info(f"创建文件上传任务: {task_id}, 文件: {filename}")

    return TaskResponse(
        success=True,
        message=f"文件「{filename}」已上传，任务已创建",
        task=task,
    )


@app.post("/api/tasks/youtube", response_model=TaskResponse)
async def create_youtube_task(
    background_tasks: BackgroundTasks,
    youtube_url: str = Form(...),
):
    """
    创建 YouTube 视频处理任务

    Args:
        youtube_url: YouTube 视频链接
    """
    # 验证 URL
    youtube_parser = YouTubeParser()
    video_id = youtube_parser.extract_video_id(youtube_url)

    if not video_id:
        raise HTTPException(
            status_code=400,
            detail="无效的 YouTube 链接，请检查链接格式"
        )

    # 创建任务
    task_id = str(uuid.uuid4())
    task = Task(
        id=task_id,
        status=TaskStatus.PENDING,
        status_name="排队中",
        source_type=SourceType.YOUTUBE,
        source_name=youtube_url,
        file_type=FileType.VIDEO,
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    task_store.create_task(task)

    # 添加后台处理任务
    background_tasks.add_task(process_task_async, task_id)

    logger.info(f"创建 YouTube 任务: {task_id}, URL: {youtube_url}")

    return TaskResponse(
        success=True,
        message=f"YouTube 视频任务已创建",
        task=task,
    )


async def process_task_async(task_id: str):
    """异步处理任务"""
    try:
        await task_processor.process_task(task_id)
    except Exception as e:
        logger.error(f"处理任务 {task_id} 时发生错误: {str(e)}", exc_info=True)
        task_store.update_task(
            task_id,
            status=TaskStatus.FAILED,
            error=f"处理失败：{str(e)}",
            suggestion="请稍后重试，如果问题持续存在，请检查文件格式",
        )


@app.get("/api/tasks", response_model=TaskListResponse)
async def list_tasks(limit: int = 50, offset: int = 0):
    """获取任务列表"""
    tasks = task_store.list_tasks(limit=limit, offset=offset)
    total = task_store.count_tasks()

    return TaskListResponse(
        success=True,
        message="获取成功",
        tasks=tasks,
        total=total,
    )


@app.get("/api/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    """获取任务详情"""
    task = task_store.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    return TaskResponse(
        success=True,
        message="获取成功",
        task=task,
    )


@app.get("/api/tasks/{task_id}/summary")
async def get_task_summary(task_id: str):
    """获取任务的学习笔记内容"""
    task = task_store.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    if not task.result or not task.result.summary_md:
        raise HTTPException(status_code=404, detail="学习笔记不存在")

    return JSONResponse(
        content={
            "success": True,
            "content": task.result.summary_md,
        }
    )


@app.get("/api/tasks/{task_id}/mindmap")
async def get_task_mindmap(task_id: str):
    """获取任务的思维导图内容"""
    task = task_store.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    if not task.result or not task.result.mindmap_mmd:
        raise HTTPException(status_code=404, detail="思维导图不存在")

    return JSONResponse(
        content={
            "success": True,
            "content": task.result.mindmap_mmd,
        }
    )


@app.get("/api/tasks/{task_id}/download/summary")
async def download_summary(task_id: str):
    """下载学习笔记文件"""
    task = task_store.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    if not task.result or not task.result.summary_file:
        raise HTTPException(status_code=404, detail="学习笔记文件不存在")

    file_path = Path(task.result.summary_file)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(
        path=str(file_path),
        filename="学习笔记.md",
        media_type="text/markdown; charset=utf-8",
    )


@app.get("/api/tasks/{task_id}/download/mindmap")
async def download_mindmap(task_id: str):
    """下载思维导图文件"""
    task = task_store.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    if not task.result or not task.result.mindmap_file:
        raise HTTPException(status_code=404, detail="思维导图文件不存在")

    file_path = Path(task.result.mindmap_file)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")

    return FileResponse(
        path=str(file_path),
        filename="思维导图.mmd",
        media_type="text/plain; charset=utf-8",
    )


@app.delete("/api/tasks/{task_id}")
async def delete_task(task_id: str):
    """删除任务"""
    task = task_store.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    # 删除相关文件
    if task.source_type == SourceType.FILE and task.source_name:
        try:
            source_path = Path(task.source_name)
            if source_path.exists():
                source_path.unlink()
        except Exception as e:
            logger.warning(f"删除源文件失败: {str(e)}")

    if task.result:
        for file_attr in ["summary_file", "mindmap_file"]:
            file_path = getattr(task.result, file_attr, None)
            if file_path:
                try:
                    path = Path(file_path)
                    if path.exists():
                        path.unlink()
                except Exception as e:
                    logger.warning(f"删除输出文件失败: {str(e)}")

    task_store.delete_task(task_id)

    return JSONResponse(
        content={
            "success": True,
            "message": "任务已删除",
        }
    )


# 挂载前端静态文件
frontend_path = Path(__file__).parent.parent.parent / "frontend"
if frontend_path.exists():
    app.mount("/", StaticFiles(directory=str(frontend_path), html=True), name="frontend")
