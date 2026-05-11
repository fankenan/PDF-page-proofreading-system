# PDF扫描智能纠偏系统

本地网页版PDF扫描件自动修复工具，通过AI自动检测并修复扫描件的常见问题，实时可视化展示修复全过程。

## 功能特性

- **多问题覆盖**: 旋转校正、倾斜纠偏、透视校正、光照增强、降噪处理
- **实时可视化**: 每一步处理都能在网页上看到动态过程
- **本地处理**: 所有文件在本地处理，不上传云端，保护隐私
- **简单易用**: 拖拽上传，一键下载修复后的PDF

## 快速开始

### 1. 安装依赖

```bash
cd pdf-scan-fixer
pip install -r requirements.txt
```

### 2. 启动后端服务

```bash
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 打开前端

在浏览器中打开 `frontend/index.html` 文件

## 项目结构

```
pdf-scan-fixer/
├── backend/                  # 后端服务
│   ├── main.py              # FastAPI入口
│   ├── config.py            # 配置文件
│   ├── routers/             # API路由
│   │   ├── upload.py        # 上传接口
│   │   ├── progress.py      # 进度接口(SSE)
│   │   └── download.py      # 下载接口
│   └── services/            # 服务模块
│       ├── task_manager.py  # 任务管理
│       ├── pdf_processor.py # PDF处理
│       └── image_processor.py # 图像处理
├── frontend/                # 前端页面
│   ├── index.html          # 主页面
│   ├── css/style.css       # 样式文件
│   └── js/app.js           # 主逻辑
├── temp/                   # 临时文件目录
├── output/                 # 输出文件目录
├── requirements.txt        # Python依赖
└── README.md               # 使用说明
```

## 技术栈

- **后端**: FastAPI + PyMuPDF + OpenCV + Pillow
- **前端**: HTML5 + CSS3 + Vanilla JavaScript + Canvas
- **实时通信**: Server-Sent Events (SSE)

## API接口

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/upload` | POST | 上传PDF文件 |
| `/api/progress/{task_id}` | GET | 获取处理进度(SSE流) |
| `/api/status/{task_id}` | GET | 获取任务状态 |
| `/api/download/{task_id}` | GET | 下载修复后的PDF |
| `/api/cleanup/{task_id}` | DELETE | 清理任务文件 |

## 许可证

MIT License
