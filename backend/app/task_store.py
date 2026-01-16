"""
任务存储模块 - 简单的内存存储（可扩展为Redis/数据库）
"""
import asyncio
from datetime import datetime
from typing import Dict, Optional
from threading import Lock

from .models import Task, TaskStatus, TaskProgress, TaskResult
from .config import TASK_STATUS_NAMES


class TaskStore:
    """任务存储（线程安全）"""

    def __init__(self):
        self._tasks: Dict[str, Task] = {}
        self._lock = Lock()

    def create_task(self, task: Task) -> Task:
        """创建任务"""
        with self._lock:
            self._tasks[task.id] = task
            return task

    def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务"""
        with self._lock:
            return self._tasks.get(task_id)

    def update_task(
        self,
        task_id: str,
        status: Optional[TaskStatus] = None,
        progress: Optional[TaskProgress] = None,
        result: Optional[TaskResult] = None,
        error: Optional[str] = None,
        suggestion: Optional[str] = None,
    ) -> Optional[Task]:
        """更新任务"""
        with self._lock:
            task = self._tasks.get(task_id)
            if not task:
                return None

            if status is not None:
                task.status = status
                task.status_name = TASK_STATUS_NAMES.get(status.value, status.value)

            if progress is not None:
                task.progress = progress

            if result is not None:
                task.result = result

            if error is not None:
                task.error = error

            if suggestion is not None:
                task.suggestion = suggestion

            task.updated_at = datetime.now()
            return task

    def list_tasks(self, limit: int = 50, offset: int = 0) -> list[Task]:
        """列出任务"""
        with self._lock:
            tasks = list(self._tasks.values())
            # 按创建时间倒序
            tasks.sort(key=lambda t: t.created_at, reverse=True)
            return tasks[offset:offset + limit]

    def count_tasks(self) -> int:
        """获取任务数量"""
        with self._lock:
            return len(self._tasks)

    def delete_task(self, task_id: str) -> bool:
        """删除任务"""
        with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                return True
            return False


# 全局任务存储实例
task_store = TaskStore()
