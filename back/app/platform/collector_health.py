"""通过调度器自身的事件循环报告进度，休市期间也可判断调度是否卡住。"""
import os
from pathlib import Path


def monitor_scheduler(scheduler) -> None:
    """心跳绑定到本次启动的进程，避免把上一次的文件当成当前心跳。"""
    if os.getenv("FIRET_WATCH") != "1":
        return
    directory = Path(__file__).resolve().parents[2] / "var" / "watch"
    directory.mkdir(parents=True, exist_ok=True)
    pulse = directory / f"{os.getpid()}.pulse"
    pulse.touch()
    scheduler.add_job(pulse.touch, "interval", seconds=30, id="collector-heartbeat",
                      max_instances=1, coalesce=True, misfire_grace_time=25)
