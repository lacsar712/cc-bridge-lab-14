"""统一时间戳。"""
from __future__ import annotations

from datetime import datetime, timedelta


def 此刻() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def 今日() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def 解析(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")


def 已超时(装载于: str, 超时小时: int) -> bool:
    return datetime.now() - 解析(装载于) > timedelta(hours=超时小时)
