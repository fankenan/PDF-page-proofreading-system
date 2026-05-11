import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path

from backend.routers import upload_router, progress_router, download_router
from backend.services.task_manager import task_manager
from backend.config import CLEANUP_HOURS

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("服务启动，开始定期清理过期任务...")
    yield
    await task_manager.cleanup_old_tasks(CLEANUP_HOURS)
    logger.info("服务关闭，已清理过期任务")


app = FastAPI(
    title="PDF扫描智能纠偏系统",
    description="自动检测并修复扫描PDF的常见问题，实时可视化展示修复全过程",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")

app.include_router(upload_router, prefix="/api", tags=["文件上传"])
app.include_router(progress_router, prefix="/api", tags=["进度查询"])
app.include_router(download_router, prefix="/api", tags=["下载"])


@app.get("/")
async def root():
    index_path = FRONTEND_DIR / "index.html"
    return FileResponse(index_path)


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
