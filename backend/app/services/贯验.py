"""双边贯验：锁定合计 vs 铸入+回退。"""
from __future__ import annotations

import uuid

from app.db import 连接
from app.services import 走廊 as 走廊服
from app.services import 桥规 as 规
from app.services.时间 import 今日, 此刻


def 列表() -> list[dict]:
    conn = 连接()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM 贯验报告 ORDER BY 生成于 DESC").fetchall()]
    finally:
        conn.close()


def 取(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 贯验报告 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError(f"贯验报告不存在：{编号}")
        return dict(row)
    finally:
        conn.close()


def _合计(conn, 走廊编号: str) -> tuple[float, float, float]:
    lock_sum = conn.execute(
        "SELECT COALESCE(SUM(金额),0) AS s FROM 锁定收据 WHERE 走廊编号=?",
        (走廊编号,),
    ).fetchone()["s"]
    mint_sum = conn.execute(
        """
        SELECT COALESCE(SUM(m.金额),0) AS s
        FROM 铸入账 m
        JOIN 锁定收据 l ON l.编号 = m.锁定编号
        WHERE l.走廊编号=? AND m.状态='已铸入'
        """,
        (走廊编号,),
    ).fetchone()["s"]
    refund_sum = conn.execute(
        """
        SELECT COALESCE(SUM(r.金额),0) AS s
        FROM 回退匣 r
        JOIN 锁定收据 l ON l.编号 = r.锁定编号
        WHERE l.走廊编号=? AND r.状态 IN ('待回退','已回退')
        """,
        (走廊编号,),
    ).fetchone()["s"]
    return float(lock_sum), float(mint_sum), float(refund_sum)


def 执行(走廊编号: str, 业务日: str | None = None) -> dict:
    走廊服.取(走廊编号)
    业务日 = (业务日 or 今日()).strip()
    公差 = 规.浮值("贯验差额公差", 0.01)
    conn = 连接()
    try:
        lock_s, mint_s, refund_s = _合计(conn, 走廊编号)
        差额 = round(lock_s - mint_s - refund_s, 6)
        结论 = "对齐" if abs(差额) <= 公差 else "落差"
        编号 = "RC-" + uuid.uuid4().hex[:8].upper()
        conn.execute(
            "INSERT INTO 贯验报告(编号, 走廊编号, 业务日, 锁定合计, 铸入合计, 回退合计, 差额, 结论, 生成于) VALUES (?,?,?,?,?,?,?,?,?)",
            (编号, 走廊编号, 业务日, lock_s, mint_s, refund_s, 差额, 结论, 此刻()),
        )
        conn.commit()
    finally:
        conn.close()
    return 取(编号)


def 预览(走廊编号: str) -> dict:
    走廊服.取(走廊编号)
    conn = 连接()
    try:
        lock_s, mint_s, refund_s = _合计(conn, 走廊编号)
    finally:
        conn.close()
    差额 = round(lock_s - mint_s - refund_s, 6)
    公差 = 规.浮值("贯验差额公差", 0.01)
    return {
        "走廊编号": 走廊编号,
        "锁定合计": lock_s,
        "铸入合计": mint_s,
        "回退合计": refund_s,
        "差额": 差额,
        "结论": "对齐" if abs(差额) <= 公差 else "落差",
        "公差": 公差,
    }
