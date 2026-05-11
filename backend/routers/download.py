import os
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from backend.config import TEMP_DIR, OUTPUT_DIR
from backend.services.task_manager import task_manager, TaskStatus

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/download/{task_id}")
async def download_pdf(task_id: str):
    task = await task_manager.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status != TaskStatus.COMPLETED:
        raise HTTPException(status_code=400, detail="任务尚未完成")

    if not task.output_path or not os.path.exists(task.output_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    base_name = os.path.splitext(task.filename)[0]
    download_name = f"{base_name}_修复版.pdf"

    return FileResponse(
        task.output_path,
        media_type="application/pdf",
        filename=download_name
    )


@router.delete("/cleanup/{task_id}")
async def cleanup_task(task_id: str):
    task = await task_manager.get_task(task_id)

    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    temp_pdf = f"{TEMP_DIR}/{task_id}.pdf"
    if os.path.exists(temp_pdf):
        os.remove(temp_pdf)

    if task.output_path and os.path.exists(task.output_path):
        os.remove(task.output_path)

    await task_manager.remove_task(task_id)
    logger.info(f"Task {task_id}: 清理完成")

    return {"message": "清理完成"}
