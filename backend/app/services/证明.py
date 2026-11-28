"""跨链证明核验。"""
from __future__ import annotations

import uuid

from app.db import 连接
from app.services import 锁定 as 锁定服
from app.services import 校验 as 校
from app.services.时间 import 此刻


def 列表(锁定编号: str | None = None) -> list[dict]:
    conn = 连接()
    try:
        if 锁定编号:
            rows = conn.execute(
                "SELECT * FROM 证明单 WHERE 锁定编号=? ORDER BY 核验于 DESC", (锁定编号,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM 证明单 ORDER BY 核验于 DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def 取(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 证明单 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError(f"证明单不存在：{编号}")
        return dict(row)
    finally:
        conn.close()


def 核验(payload: dict, 核验人: str) -> dict:
    锁定编号 = str(payload.get("锁定编号", "")).strip()
    lock = 锁定服.取(锁定编号)
    校.断言锁定可证(lock["状态"])
    根 = 校.检查哈希(str(payload.get("默克尔根", "")), "默克尔根")
    见证 = 校.检查见证(str(payload.get("见证摘要", "")))
    通过 = bool(payload.get("通过", True))
    备注 = str(payload.get("备注", "")).strip()
    编号 = "PF-" + uuid.uuid4().hex[:8].upper()
    状态 = "通过" if 通过 else "驳回"
    锁定新状态 = "已证" if 通过 else "驳回"
    conn = 连接()
    try:
        exist = conn.execute(
            "SELECT 编号 FROM 证明单 WHERE 锁定编号=? AND 状态='通过'", (锁定编号,)
        ).fetchone()
        if exist and 通过:
            raise ValueError("该锁定已有通过证明，勿重复核验")
        conn.execute(
            "INSERT INTO 证明单(编号, 锁定编号, 默克尔根, 见证摘要, 核验人, 状态, 核验于, 备注) VALUES (?,?,?,?,?,?,?,?)",
            (编号, 锁定编号, 根, 见证, 核验人 or "值班", 状态, 此刻(), 备注),
        )
        conn.execute("UPDATE 锁定收据 SET 状态=? WHERE 编号=?", (锁定新状态, 锁定编号))
        conn.commit()
    finally:
        conn.close()
    return 取(编号)
