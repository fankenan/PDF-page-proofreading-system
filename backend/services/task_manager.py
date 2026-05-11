import asyncio
import uuid
import logging
from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class StepInfo:
    step: int
    name: str
    status: str
    progress: str = ""
    image_base64: Optional[str] = None


@dataclass
class Task:
    task_id: str
    status: TaskStatus
    filename: str
    total_pages: int
    current_page: int = 0
    current_step: int = 0
    steps: List[StepInfo] = field(default_factory=list)
    output_path: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)


class TaskManager:
    _instance = None
    _lock = asyncio.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._tasks = {}
        return cls._instance

    async def create_task(self, filename: str, total_pages: int) -> str:
        task_id = str(uuid.uuid4())
        task = Task(
            task_id=task_id,
            status=TaskStatus.PENDING,
            filename=filename,
            total_pages=total_pages
        )
        async with self._lock:
            self._tasks[task_id] = task
        logger.info(f"创建任务 {task_id}: {filename} ({total_pages}页)")
        return task_id

    async def get_task(self, task_id: str) -> Optional[Task]:
        async with self._lock:
            return self._tasks.get(task_id)

    async def update_status(self, task_id: str, status: TaskStatus):
        async with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].status = status

    async def update_step(self, task_id: str, step: int, name: str, status: str,
                          progress: str = "", image_base64: Optional[str] = None):
        async with self._lock:
            if task_id in self._tasks:
                task = self._tasks[task_id]
                task.current_step = step
                if progress and '/' in progress:
                    try:
                        task.current_page = int(progress.split('/')[0])
                    except (ValueError, IndexError):
                        pass

                existing_step = next((s for s in task.steps if s.step == step), None)
                if existing_step:
                    existing_step.status = status
                    existing_step.progress = progress
                    existing_step.image_base64 = image_base64
                else:
                    task.steps.append(StepInfo(
                        step=step,
                        name=name,
                        status=status,
                        progress=progress,
                        image_base64=image_base64
                    ))

    async def set_output_path(self, task_id: str, path: str):
        async with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].output_path = path

    async def set_error(self, task_id: str, error: str):
        async with self._lock:
            if task_id in self._tasks:
                self._tasks[task_id].status = TaskStatus.FAILED
                self._tasks[task_id].error_message = error

    async def remove_task(self, task_id: str):
        async with self._lock:
            if task_id in self._tasks:
                del self._tasks[task_id]
                logger.info(f"清理任务 {task_id}")

    async def cleanup_old_tasks(self, hours: int = 24):
        now = datetime.now()
        async with self._lock:
            to_delete = []
            for task_id, task in self._tasks.items():
                if (now - task.created_at).total_seconds() > hours * 3600:
                    to_delete.append(task_id)
            for task_id in to_delete:
                del self._tasks[task_id]
            if to_delete:
                logger.info(f"清理了 {len(to_delete)} 个过期任务")


task_manager = TaskManager()
