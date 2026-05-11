@echo off
chcp 65001 >nul
echo ================================
echo PDF扫描智能纠偏系统启动脚本
echo ================================
echo.

:: 检查Python环境
echo 检查Python环境...
py --version >nul 2>&1
if errorlevel 1 (
    echo [FAIL] 未找到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo [OK] Python环境正常

:: 检查依赖包安装
echo 检查依赖包...
py -c "import fastapi, uvicorn, fitz, cv2, PIL" 2>nul
if errorlevel 1 (
    echo 正在安装依赖包...
    py -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [FAIL] 依赖包安装失败
        pause
        exit /b 1
    )
)

echo [OK] 依赖包检查完成

:: 创建必要目录
echo 检查项目目录...
if not exist "temp" mkdir temp
if not exist "output" mkdir output

echo [OK] 目录结构准备就绪

:: 启动后端服务
echo.
echo 启动后端服务...
echo 服务将在 http://localhost:8000 运行
echo 按 Ctrl+C 停止服务
echo.

py -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
