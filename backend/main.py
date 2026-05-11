from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from backend.routers import upload_router, progress_router, download_router

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title="PDF扫描智能纠偏系统",
    description="自动检测并修复扫描PDF的常见问题，实时可视化展示修复全过程",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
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
