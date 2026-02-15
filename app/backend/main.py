from __future__ import annotations

import uuid
from pathlib import Path
from typing import Dict

import logging
import shutil
import subprocess
import time

from datetime import datetime

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from conf import BASE_DIR
from app.backend.services.douyin_uploader import run_douyin_upload
from app.backend.schemas import UploadRequest, UploadResponse, VideoListResponse, JobStatusResponse, StreamStartRequest

app = FastAPI(title="regart|未及 API", version="1.0.0")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("regart_api")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"] ,
    allow_headers=["*"] ,
)

_jobs: Dict[str, Dict[str, str]] = {}
_streams: Dict[str, Dict[str, str]] = {}
_stream_processes: Dict[str, subprocess.Popen] = {}


def _resolve_folder(folder: str) -> Path:
    folder_path = Path(folder)
    if not folder_path.is_absolute():
        folder_path = Path(BASE_DIR) / folder_path
    return folder_path


@app.get("/api/videos", response_model=VideoListResponse)
def list_videos(folder: str):
    folder_path = _resolve_folder(folder)
    if not folder_path.exists() or not folder_path.is_dir():
        raise HTTPException(status_code=400, detail="文件夹不存在")
    videos = sorted([p.name for p in folder_path.glob("*.mp4")])
    return VideoListResponse(folder=str(folder_path), videos=videos)


@app.post("/api/upload/douyin", response_model=UploadResponse)
def start_upload(request: UploadRequest, background_tasks: BackgroundTasks):
    logger.info(
        "upload request: folder=%s selected_file=%s daily_times=%s handle=%s",
        request.folder,
        request.selected_file,
        request.daily_times,
        request.handle,
    )
    folder_path = _resolve_folder(request.folder)
    if not folder_path.exists() or not folder_path.is_dir():
        logger.warning("folder not found: %s", folder_path)
        raise HTTPException(status_code=400, detail="文件夹不存在")

    if request.selected_file:
        selected_name = Path(request.selected_file).name
        if selected_name != request.selected_file:
            logger.warning("invalid filename: %s", request.selected_file)
            raise HTTPException(status_code=400, detail="文件名不合法")
        selected_path = folder_path / selected_name
        if not selected_path.exists() or selected_path.suffix.lower() != ".mp4":
            logger.warning("selected file not found or not mp4: %s", selected_path)
            raise HTTPException(status_code=400, detail="选中的文件不存在或不是 mp4")
        files = [selected_path]
    else:
        files = list(folder_path.glob("*.mp4"))
        if not files:
            logger.warning("no mp4 files in folder: %s", folder_path)
            raise HTTPException(status_code=400, detail="未找到 mp4 文件")

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "running", "message": "上传中"}

    account_file = Path(BASE_DIR) / "cookies" / "douyin_uploader" / "account.json"
    background_tasks.add_task(
        run_douyin_upload,
        job_id,
        files,
        account_file,
        request.daily_times,
        request.schedule_mode,
        request.handle,
        _jobs,
    )

    logger.info("job created: %s, files=%s", job_id, [p.name for p in files])

    return UploadResponse(job_id=job_id, status="running")


@app.post("/api/upload/douyin/file", response_model=UploadResponse)
def start_upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    handle: bool = Form(False),
    schedule_mode: str = Form("scheduled"),
    schedule_datetime: str = Form(""),
):
    logger.info("upload file request: filename=%s", file.filename)
    if not file.filename.lower().endswith(".mp4"):
        logger.warning("invalid file type: %s", file.filename)
        raise HTTPException(status_code=400, detail="仅支持 mp4 文件")

    upload_dir = Path(BASE_DIR) / "videoFile" / "_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    timestamp = int(time.time())
    safe_name = f"{timestamp}_{Path(file.filename).name}"
    target_path = upload_dir / safe_name

    with target_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "running", "message": "上传中"}

    account_file = Path(BASE_DIR) / "cookies" / "douyin_uploader" / "account.json"
    parsed_datetime: datetime | None = None
    if schedule_mode == "scheduled" and schedule_datetime:
        try:
            parsed_datetime = datetime.fromisoformat(schedule_datetime)
        except ValueError:
            raise HTTPException(status_code=400, detail="定时日期格式错误")

    background_tasks.add_task(
        run_douyin_upload,
        job_id,
        [target_path],
        account_file,
        schedule_mode,
        parsed_datetime,
        handle,
        _jobs,
    )

    logger.info("job created (file): %s, file=%s", job_id, target_path.name)
    return UploadResponse(job_id=job_id, status="running")


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
def get_job_status(job_id: str):
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="任务不存在")
    job = _jobs[job_id]
    return JobStatusResponse(job_id=job_id, status=job["status"], message=job["message"])


@app.post("/api/stream/start")
def start_stream(request: StreamStartRequest):
    if not request.stream_url:
        raise HTTPException(status_code=400, detail="缺少视频流地址")

    if not request.stream_url.lower().startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="仅支持 HTTP/HTTPS 视频流地址")

    stream_id = str(uuid.uuid4())
    output_dir = Path(BASE_DIR) / "videoFile" / "_streams"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_name = request.output_name or f"stream_{int(time.time())}.mp4"
    output_path = output_dir / output_name

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        request.stream_url,
        "-c",
        "copy",
        str(output_path),
    ]

    logger.info("stream start: %s -> %s", request.stream_url, output_path)
    try:
        process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="未找到 ffmpeg，请先安装并配置环境变量")

    _stream_processes[stream_id] = process
    _streams[stream_id] = {
        "status": "running",
        "output": str(output_path),
    }

    return {"stream_id": stream_id, "status": "running", "output": str(output_path)}


@app.post("/api/stream/stop/{stream_id}")
def stop_stream(stream_id: str):
    process = _stream_processes.get(stream_id)
    if not process:
        raise HTTPException(status_code=404, detail="采集任务不存在")
    process.terminate()
    _streams[stream_id] = {"status": "stopped", "output": _streams[stream_id]["output"]}
    _stream_processes.pop(stream_id, None)
    return {"stream_id": stream_id, "status": "stopped"}


@app.get("/api/stream/{stream_id}")
def get_stream_status(stream_id: str):
    if stream_id not in _streams:
        raise HTTPException(status_code=404, detail="采集任务不存在")
    return {"stream_id": stream_id, **_streams[stream_id]}
