"""桥索台规则读写。"""
from __future__ import annotations

from app.db import 连接


def 列表() -> list[dict]:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 桥规 ORDER BY 键").fetchall()]
    finally:
        conn.close()


def 读映射() -> dict[str, str]:
    return {r["键"]: r["值"] for r in 列表()}


def 改(键: str, 值: str) -> dict:
    键 = 键.strip()
    值 = 值.strip()
    if not 键:
        raise ValueError("规则键不能空")
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 桥规 WHERE 键=?", (键,)).fetchone()
        if not row:
            raise ValueError(f"没有这条桥规：{键}")
        conn.execute("UPDATE 桥规 SET 值=? WHERE 键=?", (值, 键))
        conn.commit()
        out = conn.execute("SELECT * FROM 桥规 WHERE 键=?", (键,)).fetchone()
        return dict(out)
    finally:
        conn.close()


def 是否开启(键: str, 默认: bool = True) -> bool:
    m = 读映射()
    v = m.get(键)
    if v is None:
        return 默认
    return v in ("开", "是", "1", "true", "True")


def 浮值(键: str, 默认: float) -> float:
    m = 读映射()
    try:
        return float(m.get(键, 默认))
    except (TypeError, ValueError):
        return 默认


def 整值(键: str, 默认: int) -> int:
    m = 读映射()
    try:
        return int(m.get(键, 默认))
    except (TypeError, ValueError):
        return 默认
