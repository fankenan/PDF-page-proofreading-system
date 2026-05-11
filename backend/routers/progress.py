import asyncio
import json
import logging
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from backend.config import TEMP_DIR
from backend.services.task_manager import task_manager, TaskStatus
from backend.services.pdf_processor import pdf_processor

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/progress/{task_id}")
async def get_progress(task_id: str):
    task = await task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    pdf_path = f"{TEMP_DIR}/{task_id}.pdf"

    async def event_generator():
        if not task.output_path and task.status == TaskStatus.PENDING:
            try:
                async for event_data in pdf_processor.process_pdf(task_id, pdf_path):
                    try:
                        event = json.loads(event_data.strip())
                        yield f"data: {event_data.strip()}\n\n"

                        if event.get('event') == 'complete':
                            break
                        if event.get('event') == 'error':
                            break
                    except json.JSONDecodeError:
                        logger.warning(f"SSE JSON解析失败: {event_data[:100]}")
                        pass
            except Exception as e:
                logger.error(f"Task {task_id}: 处理异常: {e}", exc_info=True)
                yield f"data: {json.dumps({'event': 'error', 'message': str(e)}, ensure_ascii=False)}\n\n"
        else:
            current_task = await task_manager.get_task(task_id)
            if current_task:
                for step in current_task.steps:
                    data = {
                        "event": "progress",
                        "step": step.step,
                        "step_name": step.name,
                        "status": step.status,
                        "progress": step.progress
                    }
                    if step.image_base64:
                        data["image"] = step.image_base64
                    yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

                if current_task.status == TaskStatus.COMPLETED:
                    yield f"data: {json.dumps({'event': 'complete', 'download_url': f'/api/download/{task_id}', 'pages': current_task.total_pages}, ensure_ascii=False)}\n\n"
                elif current_task.status == TaskStatus.FAILED:
                    yield f"data: {json.dumps({'event': 'error', 'message': current_task.error_message or '未知错误'}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/status/{task_id}")
async def get_status(task_id: str):
    task = await task_manager.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    return {
        "task_id": task.task_id,
        "status": task.status.value,
        "filename": task.filename,
        "total_pages": task.total_pages,
        "current_page": task.current_page,
        "current_step": task.current_step,
        "steps": [
            {
                "step": s.step,
                "name": s.name,
                "status": s.status,
                "progress": s.progress
            }
            for s in task.steps
        ]
    }
