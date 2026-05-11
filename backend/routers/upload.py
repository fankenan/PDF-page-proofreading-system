import os
import uuid
import shutil
import logging
from fastapi import APIRouter, UploadFile, File, HTTPException
from backend.config import TEMP_DIR, MAX_FILE_SIZE, MAX_PAGES, ALLOWED_EXTENSIONS
from backend.services.task_manager import task_manager
from backend.services.pdf_processor import pdf_processor

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="只支持PDF文件")

    if file.size is not None and file.size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail=f"文件大小超过限制(最大{MAX_FILE_SIZE // (1024*1024)}MB)")

    if file.size == 0:
        raise HTTPException(status_code=400, detail="文件为空")

    temp_path = None

    try:
        safe_filename = f"temp_{uuid.uuid4().hex}.pdf"
        temp_path = os.path.join(TEMP_DIR, safe_filename)

        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        page_count, filename = pdf_processor.get_pdf_info(temp_path)

        if page_count == 0:
            os.remove(temp_path)
            raise HTTPException(status_code=400, detail="PDF文件无页面")

        if page_count > MAX_PAGES:
            os.remove(temp_path)
            raise HTTPException(status_code=400, detail=f"PDF页数超过限制(最大{MAX_PAGES}页)")

        task_id = await task_manager.create_task(filename, page_count)

        final_path = os.path.join(TEMP_DIR, f"{task_id}.pdf")
        shutil.move(temp_path, final_path)
        temp_path = None

        logger.info(f"上传完成: {filename} -> task {task_id} ({page_count}页)")

        return {
            "task_id": task_id,
            "total_pages": page_count,
            "filename": filename
        }

    except HTTPException:
        raise
    except Exception as e:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
        logger.error(f"上传处理失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")
