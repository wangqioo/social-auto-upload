# regart|未及

前后端分离框架（Vue 3 + FastAPI），用于读取指定文件夹视频并调用抖音上传流程。

## 目录结构

- app/backend：后端（FastAPI）
- app/frontend：前端（Vue 3 + Vite）

## 后端

- 启动：
  - 安装依赖（参考项目根目录 requirements.txt）
  - 运行：`uvicorn app.backend.main:app --host 0.0.0.0 --port 8000`

## 前端

- 安装依赖：`npm install`
- 启动：`npm run dev`

## 说明

- 前端通过 API 传入“视频文件夹路径”，后端扫描 *.mp4 文件并逐个调用抖音上传逻辑。
- 上传逻辑基于 examples/upload_video_to_douyin.py 的流程。
