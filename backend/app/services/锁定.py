"""源链锁定收据装载与查询。

工程形态（bridge-14-装载批同生）：
- 只读归档 + 双写两轨：正式册（锁定收据/装载批）与影子册（影子锁定/影子装载批）
  在同一事务内双写；影子内容一律由已校验条目生成，禁止从正式册回读补写。
- 装载批与收据同成同败：一条 BEGIN IMMEDIATE 事务里同时落批、据与批据台账；
  半批（有拒）写「半批已拒」并记录拒数与指纹。
- 读侧不混册、不联查：统计各表分读，在内存里合并。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import Path

from app.db import 夹具目录, 连接
from app.services import 走廊 as 走廊服
from app.services import 桥规 as 规
from app.services import 校验 as 校
from app.services.时间 import 此刻


def 列表(走廊编号: str | None = None, 状态: str | None = None) -> list[dict]:
    conn = 连接()
    try:
        sql = "SELECT * FROM 锁定收据 WHERE 1=1"
        args: list = []
        if 走廊编号:
            sql += " AND 走廊编号=?"
            args.append(走廊编号)
        if 状态:
            sql += " AND 状态=?"
            args.append(状态)
        sql += " ORDER BY 装载于 DESC, 编号 DESC"
        return [dict(r) for r in conn.execute(sql, args).fetchall()]
    finally:
        conn.close()


def 取(编号: str) -> dict:
    conn = 连接()
    try:
        row = conn.execute("SELECT * FROM 锁定收据 WHERE 编号=?", (编号,)).fetchone()
        if not row:
            raise ValueError(f"锁定收据不存在：{编号}")
        return dict(row)
    finally:
        conn.close()


def _新编号() -> str:
    return "LK-" + uuid.uuid4().hex[:8].upper()


def _新批号() -> str:
    return "BAT-" + uuid.uuid4().hex[:6].upper()


def _指纹(走廊编号: str, 夹具名: str, items: list[dict]) -> str:
    """半批指纹：走廊 + 夹具 + 条目原文的稳定摘要，拒收也计入。"""
    内容 = json.dumps(
        {"走廊编号": 走廊编号, "夹具名": 夹具名, "条目": items},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(内容.encode("utf-8")).hexdigest()


def _批状态(成功: int, 拒数: int) -> str:
    return "完成" if 拒数 == 0 else "半批已拒"


def _写连接() -> sqlite3.Connection:
    conn = 连接()
    conn.isolation_level = None  # 手工管理事务，保证 BEGIN IMMEDIATE
    return conn


def _写批与据(
    conn: sqlite3.Connection,
    批次号: str,
    走廊编号: str,
    夹具名: str,
    收据们: list[dict],
    拒数: int,
    指纹: str,
    ts: str,
) -> None:
    """批、据、台账、影子在同一事务内落账；调用方已处于 BEGIN IMMEDIATE。"""
    成功 = len(收据们)
    状态 = _批状态(成功, 拒数)
    for 据 in 收据们:
        # 正式册
        conn.execute(
            "INSERT INTO 锁定收据(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                据["编号"], 走廊编号, 批次号, 据["源交易哈希"], 据["金额"],
                据["资产符号"], 据["锁定高度"], "待证", ts, 据["备注"],
            ),
        )
        # 影子册：只由本次已校验条目写入，绝不回读正式册
        conn.execute(
            "INSERT INTO 影子锁定(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                据["编号"], 走廊编号, 批次号, 据["源交易哈希"], 据["金额"],
                据["资产符号"], 据["锁定高度"], "待证", ts, 据["备注"],
            ),
        )
        # 批据同生台账
        conn.execute(
            "INSERT INTO 装载批收据(批号, 收据编号, 写入于) VALUES (?,?,?)",
            (批次号, 据["编号"], ts),
        )
    for 表 in ("装载批", "影子装载批"):
        conn.execute(
            f"INSERT INTO {表}(编号, 走廊编号, 夹具名, 条数, 状态, 装载于, 拒数, 指纹) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (批次号, 走廊编号, 夹具名, 成功, 状态, ts, 拒数, 指纹),
        )


def 手工装载(payload: dict) -> dict:
    走廊编号 = str(payload.get("走廊编号", "")).strip()
    走廊 = 走廊服.取(走廊编号)
    if 走廊["状态"] != "启用":
        raise ValueError("停用走廊不能装载锁定")
    哈希 = 校.检查哈希(str(payload.get("源交易哈希", "")), "源交易哈希")
    金额 = 校.检查金额(payload.get("金额"))
    资产 = str(payload.get("资产符号") or 走廊["资产符号"]).strip()
    if 资产 != 走廊["资产符号"]:
        raise ValueError("资产符号必须与走廊一致")
    高度 = int(payload.get("锁定高度", 0))
    if 高度 < 1:
        raise ValueError("锁定高度须为正整数")
    备注 = str(payload.get("备注", "")).strip()
    批次号 = str(payload.get("批次号") or _新批号()).strip()
    指纹 = _指纹(走廊编号, "手工", [{"源交易哈希": 哈希, "金额": 金额, "资产符号": 资产, "锁定高度": 高度}])
    幂等 = 规.是否开启("同哈希幂等", True)
    conn = _写连接()
    try:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM 装载批 WHERE 编号=?", (批次号,)).fetchone():
            raise ValueError(f"装载批号已存在：{批次号}")
        if 幂等:
            hit = conn.execute("SELECT 编号 FROM 锁定收据 WHERE 源交易哈希=?", (哈希,)).fetchone()
            if hit:
                raise ValueError(f"源交易哈希已装载：{hit['编号']}")
        编号 = _新编号()
        ts = 此刻()
        _写批与据(
            conn, 批次号, 走廊编号, "手工",
            [{"编号": 编号, "源交易哈希": 哈希, "金额": 金额, "资产符号": 资产,
              "锁定高度": 高度, "备注": 备注}],
            0, 指纹, ts,
        )
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
    return 取(编号)


def 从夹具装载(走廊编号: str, 夹具名: str) -> dict:
    走廊 = 走廊服.取(走廊编号)
    if 走廊["状态"] != "启用":
        raise ValueError("停用走廊不能装载")
    path = Path(夹具目录) / 夹具名
    if not path.is_file():
        raise ValueError(f"夹具不存在：{夹具名}")
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("锁定列表") or data.get("items") or []
    if not isinstance(items, list) or not items:
        raise ValueError("夹具里没有锁定列表")

    # 先离线校验，拒收原因不占写锁；影子册随后只由这些结果生成。
    候选: list[dict] = []
    跳过: list[dict] = []
    for it in items:
        try:
            哈希 = 校.检查哈希(str(it.get("源交易哈希", "")), "源交易哈希")
        except ValueError as exc:
            跳过.append({"源交易哈希": str(it.get("源交易哈希", "")), "原因": str(exc)})
            continue
        try:
            金额 = 校.检查金额(it.get("金额"))
        except ValueError as exc:
            跳过.append({"源交易哈希": 哈希, "原因": str(exc)})
            continue
        资产 = str(it.get("资产符号") or 走廊["资产符号"]).strip()
        if 资产 != 走廊["资产符号"]:
            跳过.append({"源交易哈希": 哈希, "原因": "资产不符"})
            continue
        try:
            高度 = int(it.get("锁定高度", 0))
        except (TypeError, ValueError):
            高度 = 0
        if 高度 < 1:
            跳过.append({"源交易哈希": 哈希, "原因": "高度非法"})
            continue
        候选.append({
            "编号": _新编号(), "源交易哈希": 哈希, "金额": 金额,
            "资产符号": 资产, "锁定高度": 高度,
            "备注": str(it.get("备注", "")).strip(),
        })

    批次号 = _新批号()
    指纹 = _指纹(走廊编号, 夹具名, items)
    幂等 = 规.是否开启("同哈希幂等", True)
    新建: list[str] = []
    conn = _写连接()
    try:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM 装载批 WHERE 编号=?", (批次号,)).fetchone():
            raise ValueError(f"装载批号已存在：{批次号}")
        收据们: list[dict] = []
        for 据 in 候选:
            if 幂等:
                hit = conn.execute("SELECT 编号 FROM 锁定收据 WHERE 源交易哈希=?", (据["源交易哈希"],)).fetchone()
                if hit:
                    跳过.append({"源交易哈希": 据["源交易哈希"], "原因": "已存在", "已有编号": hit["编号"]})
                    continue
            收据们.append(据)
            新建.append(据["编号"])
        ts = 此刻()
        _写批与据(conn, 批次号, 走廊编号, 夹具名, 收据们, len(跳过), 指纹, ts)
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()
    return {
        "批次号": 批次号,
        "成功": len(新建),
        "拒数": len(跳过),
        "状态": _批状态(len(新建), len(跳过)),
        "新建": 新建,
        "跳过": 跳过,
        "指纹": 指纹,
    }


def 装载批列表() -> list[dict]:
    """装载批 + 实收（分表读，不联查）。"""
    conn = 连接()
    try:
        批们 = [dict(r) for r in conn.execute(
            "SELECT * FROM 装载批 ORDER BY 装载于 DESC, 编号 DESC"
        ).fetchall()]
        实收 = {
            r["批次号"]: int(r["c"])
            for r in conn.execute(
                "SELECT 批次号, COUNT(*) AS c FROM 锁定收据 GROUP BY 批次号"
            ).fetchall()
        }
    finally:
        conn.close()
    for b in 批们:
        b["实收"] = 实收.get(b["编号"], 0)
        b["差额"] = b["实收"] - int(b["条数"])
    return 批们


def 改备注(编号: str, 备注: str) -> dict:
    取(编号)
    conn = 连接()
    try:
        conn.execute("UPDATE 锁定收据 SET 备注=? WHERE 编号=?", (备注.strip(), 编号))
        conn.commit()
    finally:
        conn.close()
    return 取(编号)
