"""超时未兑现锁定进入回退匣。"""
from __future__ import annotations

import uuid

from app.db import 连接
from app.services import 走廊 as 走廊服
from app.services import 桥规 as 规
from app.services import 锁定 as 锁定服
from app.services import 校验 as 校
from app.services.时间 import 已超时, 此刻


def 列表(状态: str | None = None) -> list[dict]:
    conn = 连接()
    try:
        if 状态:
            rows = conn.execute(
                "SELECT * FROM 回退匣 WHERE 状态=? ORDER BY 入匣于 DESC", (状态,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM 回退匣 ORDER BY 入匣于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 取(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 回退匣 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError(f"回退匣条目不存在：{编号}")
        return dict(row)
    finally:
        conn.close()


def 手工入匣(锁定编号: str, 原因: str) -> dict:
    lock = 锁定服.取(锁定编号)
    校.断言锁定可回退(lock["状态"])
    if lock["状态"] == "已铸":
        raise ValueError("已铸锁定不可入回退匣")
    原因 = (原因 or "").strip() or "人工入匣"
    return _写入(lock, 原因)


def 扫描超时() -> dict:
    if not 规.是否开启("超时自动入匣", True):
        return {"入匣": [], "说明": "桥规关闭了超时自动入匣"}
    入匣 = []
    for lock in 锁定服.列表():
        if lock["状态"] not in ("待证", "已证", "驳回"):
            continue
        走廊 = 走廊服.取(lock["走廊编号"])
        if not 已超时(lock["装载于"], int(走廊["超时小时"])):
            continue
        try:
            校.断言锁定可回退(lock["状态"])
        except ValueError:
            continue
        item = _写入(lock, f"超过走廊超时 {走廊['超时小时']} 小时且无铸入")
        入匣.append(item["编号"])
    return {"入匣": 入匣, "条数": len(入匣)}


def _写入(lock: dict, 原因: str) -> dict:
    conn = 连接()
    try:
        if conn.execute("SELECT 1 FROM 回退匣 WHERE 锁定编号=?", (lock["编号"],)).fetchone():
            raise ValueError("该锁定已在回退匣")
        if conn.execute(
            "SELECT 1 FROM 铸入账 WHERE 锁定编号=? AND 状态='已铸入'", (lock["编号"],)
        ).fetchone():
            raise ValueError("已铸入锁定不可入匣")
        编号 = "RF-" + uuid.uuid4().hex[:8].upper()
        conn.execute(
            "INSERT INTO 回退匣(编号, 锁定编号, 原因, 金额, 状态, 入匣于, 备注) VALUES (?,?,?,?,?,?,?)",
            (编号, lock["编号"], 原因, float(lock["金额"]), "待回退", 此刻(), ""),
        )
        conn.execute("UPDATE 锁定收据 SET 状态='超时回退' WHERE 编号=?", (lock["编号"],))
        conn.commit()
    finally:
        conn.close()
    return 取(编号)


def 标记已回退(编号: str, 备注: str = "") -> dict:
    row = 取(编号)
    if row["状态"] != "待回退":
        raise ValueError("只有待回退可标记已回退")
    conn = 连接()
    try:
        conn.execute(
            "UPDATE 回退匣 SET 状态='已回退', 备注=? WHERE 编号=?",
            ((备注 or "链上回退完成").strip(), 编号),
        )
        conn.commit()
    finally:
        conn.close()
    return 取(编号)
