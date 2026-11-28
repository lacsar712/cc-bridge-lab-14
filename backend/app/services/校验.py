"""跨层校验：哈希形态、金额、状态机。"""
from __future__ import annotations

import re

from app.services import 桥规 as 规


# 离线样例允许 0x + 字母数字（不必纯十六进制），但仍强制前缀与长度。
_HASH = re.compile(r"^0x[0-9a-zA-Z]{20,}$")


def 检查哈希(值: str, 标签: str = "交易哈希") -> str:
    值 = (值 or "").strip()
    if not 值:
        raise ValueError(f"{标签}不能空")
    if not _HASH.match(值):
        raise ValueError(f"{标签}须以 0x 开头且至少 20 位字母数字")
    return 值


def 检查金额(金额) -> float:
    try:
        v = float(金额)
    except (TypeError, ValueError) as exc:
        raise ValueError("金额必须是数字") from exc
    if v <= 0:
        raise ValueError("金额必须大于 0")
    return v


def 检查见证(摘要: str) -> str:
    摘要 = (摘要 or "").strip()
    最短 = 规.整值("最低证明长度", 32)
    if len(摘要) < 最短:
        raise ValueError(f"见证摘要至少 {最短} 字符")
    return 摘要


允许锁定状态 = {"待证", "已证", "已铸", "超时回退", "驳回"}
允许证明状态 = {"通过", "驳回"}
允许铸入状态 = {"已铸入", "作废"}
允许回退状态 = {"待回退", "已回退", "取消"}


def 断言锁定可证(状态: str) -> None:
    if 状态 != "待证":
        raise ValueError(f"只有待证锁定可核验证明，当前是 {状态}")


def 断言锁定可铸(状态: str) -> None:
    if 状态 != "已证":
        raise ValueError(f"只有已证锁定可铸入，当前是 {状态}")


def 断言锁定可回退(状态: str) -> None:
    if 状态 in ("已铸", "超时回退"):
        raise ValueError(f"状态 {状态} 不可再入回退匣")
