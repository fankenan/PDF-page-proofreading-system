import os
import shutil
from fastapi import APIRouter, UploadFile, File, HTTPException
from backend.config import TEMP_DIR, MAX_FILE_SIZE, MAX_PAGES, ALLOWED_EXTENSIONS
from backend.services.task_manager import task_manager
from backend.services.pdf_processor import pdf_processor

router = APIRouter()

@router.post("/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="只支持PDF文件")

    if file.size and file.size > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail=f"文件大小超过限制(最大{MAX_FILE_SIZE // (1024*1024)}MB)")

    task_id = None
    temp_path = None

    try:
        temp_path = os.path.join(TEMP_DIR, f"temp_{file.filename}")

        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        page_count, filename = pdf_processor.get_pdf_info(temp_path)

        if page_count > MAX_PAGES:
            raise HTTPException(status_code=400, detail=f"PDF页数超过限制(最大{MAX_PAGES}页)")

        task_id = await task_manager.create_task(filename, page_count)

        shutil.move(temp_path, os.path.join(TEMP_DIR, f"{task_id}.pdf"))
        temp_path = None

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
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")
