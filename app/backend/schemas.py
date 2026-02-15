from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class UploadRequest(BaseModel):
    folder: str = Field(..., description="视频文件夹路径（可相对 BASE_DIR）")
    daily_times: List[int] = Field(default_factory=lambda: [16], description="每天定时发布小时列表")
    handle: bool = Field(default=False, description="是否使用可视化操作")
    selected_file: str | None = Field(default=None, description="当前选中的视频文件名")
    schedule_mode: str = Field(default="scheduled", description="发布方式：realtime 或 scheduled")


class UploadResponse(BaseModel):
    job_id: str
    status: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    message: str


class VideoListResponse(BaseModel):
    folder: str
    videos: List[str]


class StreamStartRequest(BaseModel):
    stream_url: str = Field(..., description="视频流地址（如 rtsp/http）")
    output_name: str | None = Field(default=None, description="输出文件名（可选）")
