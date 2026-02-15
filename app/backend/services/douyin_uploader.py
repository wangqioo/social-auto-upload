from __future__ import annotations

import asyncio
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import logging

from uploader.douyin_uploader.main import DouYinVideo, douyin_setup
from utils.files_times import generate_schedule_time_next_day, get_title_and_hashtags


def run_douyin_upload(
    job_id: str,
    files: List[Path],
    account_file: Path,
    schedule_mode: str,
    schedule_datetime: Optional[datetime],
    handle: bool,
    jobs_store: Dict[str, Dict[str, str]],
) -> None:
    logger = logging.getLogger("regart_uploader")
    try:
        files = sorted(files)
        file_num = len(files)
        if schedule_mode == "realtime":
            publish_datetimes = [0 for _ in range(file_num)]
        else:
            publish_datetime = schedule_datetime or generate_schedule_time_next_day(1, 1)[0]
            publish_datetimes = [publish_datetime for _ in range(file_num)]

        logger.info("job %s: setup start, files=%s", job_id, [p.name for p in files])
        asyncio.run(douyin_setup(account_file, handle=handle))
        logger.info("job %s: setup done", job_id)

        for index, file in enumerate(files):
            logger.info("job %s: upload start: %s", job_id, file.name)
            title, tags = get_title_and_hashtags(str(file))
            app = DouYinVideo(title, file, tags, publish_datetimes[index], account_file)
            asyncio.run(app.main(), debug=False)
            logger.info("job %s: upload done: %s", job_id, file.name)

        jobs_store[job_id] = {"status": "completed", "message": "上传完成"}
    except Exception as exc:  # noqa: BLE001
        logger.exception("job %s: upload failed", job_id)
        jobs_store[job_id] = {"status": "failed", "message": f"上传失败: {exc}"}
