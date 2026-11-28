"""总览统计与水灯。

读侧纪律（bridge-14）：
- 正式册（锁定收据/装载批/装载批收据）与影子册（影子锁定/影子装载批）分表各读，
  合并在内存里做，禁止一次联查混册。
- 水位灯分开读「全成据 / 半批 / 无批」，半批与孤儿不得被粉饰成绿。
"""
from __future__ import annotations

from app.db import 连接


def _正式册(conn) -> tuple[dict, dict, dict]:
    收据 = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 锁定收据").fetchall()}
    批 = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 装载批").fetchall()}
    台账 = {
        (r["批号"], r["收据编号"])
        for r in conn.execute("SELECT 批号, 收据编号 FROM 装载批收据").fetchall()
    }
    return 收据, 批, 台账


def _影子册(conn) -> tuple[dict, dict]:
    影子据 = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 影子锁定").fetchall()}
    影子批 = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 影子装载批").fetchall()}
    return 影子据, 影子批


_收据字段 = ("走廊编号", "批次号", "源交易哈希", "金额", "资产符号", "锁定高度", "状态", "备注")


def 概览() -> dict:
    conn = 连接()
    try:
        def c(sql: str) -> int:
            return int(conn.execute(sql).fetchone()[0])

        收据, 批, 台账 = _正式册(conn)
        无批收据 = sum(1 for r in 收据.values() if r["批次号"] not in 批)
        半批收据 = sum(
            1 for r in 收据.values()
            if r["批次号"] in 批 and 批[r["批次号"]]["状态"] == "半批已拒"
        )
        return {
            "走廊启用": c("SELECT COUNT(*) FROM 走廊 WHERE 状态='启用'"),
            "走廊停用": c("SELECT COUNT(*) FROM 走廊 WHERE 状态='停用'"),
            "锁定待证": c("SELECT COUNT(*) FROM 锁定收据 WHERE 状态='待证'"),
            "锁定已证": c("SELECT COUNT(*) FROM 锁定收据 WHERE 状态='已证'"),
            "锁定已铸": c("SELECT COUNT(*) FROM 锁定收据 WHERE 状态='已铸'"),
            "锁定回退": c("SELECT COUNT(*) FROM 锁定收据 WHERE 状态='超时回退'"),
            "装载批": len(批),
            "装载批半批": sum(1 for b in 批.values() if b["状态"] == "半批已拒"),
            "收据无批": 无批收据,
            "半批收据": 半批收据,
            "批据台账": len(台账),
            "证明通过": c("SELECT COUNT(*) FROM 证明单 WHERE 状态='通过'"),
            "铸入条数": c("SELECT COUNT(*) FROM 铸入账 WHERE 状态='已铸入'"),
            "回退待办": c("SELECT COUNT(*) FROM 回退匣 WHERE 状态='待回退'"),
            "贯验落差": c("SELECT COUNT(*) FROM 贯验报告 WHERE 结论='落差'"),
        }
    finally:
        conn.close()


def 走廊水位() -> list[dict]:
    conn = 连接()
    try:
        走廊们 = [dict(r) for r in conn.execute("SELECT * FROM 走廊 ORDER BY 编号").fetchall()]
        收据, 批, _ = _正式册(conn)
        铸入 = {
            r["锁定编号"]: dict(r)
            for r in conn.execute("SELECT * FROM 铸入账 WHERE 状态='已铸入'").fetchall()
        }
    finally:
        conn.close()

    结果 = []
    for c in 走廊们:
        本廊据 = [r for r in 收据.values() if r["走廊编号"] == c["编号"]]
        无批 = sum(1 for r in 本廊据 if r["批次号"] not in 批)
        半批 = sum(
            1 for r in 本廊据
            if r["批次号"] in 批 and 批[r["批次号"]]["状态"] == "半批已拒"
        )
        半批批数 = sum(
            1 for b in 批.values()
            if b["走廊编号"] == c["编号"] and b["状态"] == "半批已拒"
        )
        差额批 = sum(
            1 for 批号, b in 批.items()
            if b["走廊编号"] == c["编号"]
            and sum(1 for r in 本廊据 if r["批次号"] == 批号) != int(b["条数"])
        )
        全成 = len(本廊据) - 无批 - 半批
        铸入数 = sum(1 for m in 铸入.values() if m["锁定编号"] in 收据 and 收据[m["锁定编号"]]["走廊编号"] == c["编号"])
        if 无批:
            灯 = "缺口"
        elif 半批 or 半批批数 or 差额批:
            灯 = "半批"
        else:
            灯 = "正常"
        结果.append({
            **c,
            "锁定数": len(本廊据),
            "锁定金额": round(sum(float(r["金额"]) for r in 本廊据), 6),
            "全成收据数": 全成,
            "半批收据数": 半批,
            "无批收据数": 无批,
            "半批批数": 半批批数,
            "批条数差": 差额批,
            "铸入数": 铸入数,
            "水位灯": 灯,
        })
    return 结果


def 装载批对账() -> list[dict]:
    """批条数 vs 实收条数；孤儿批次（有据无批）以条数 0 计入，差额即实收。"""
    conn = 连接()
    try:
        批 = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 装载批").fetchall()}
        实收 = {
            r["批次号"]: (int(r["c"]), r["走廊编号"])
            for r in conn.execute(
                "SELECT 批次号, COUNT(*) AS c, MIN(走廊编号) AS 走廊编号 FROM 锁定收据 GROUP BY 批次号"
            ).fetchall()
        }
    finally:
        conn.close()
    批号们 = sorted(set(批) | set(实收))
    out = []
    for 批号 in 批号们:
        b = 批.get(批号)
        n, 走廊编号 = 实收.get(批号, (0, b["走廊编号"] if b else ""))
        out.append({
            "批次号": 批号,
            "走廊编号": 走廊编号,
            "夹具名": b["夹具名"] if b else "",
            "条数": int(b["条数"]) if b else 0,
            "实收": n,
            "差额": n - (int(b["条数"]) if b else 0),
            "状态": b["状态"] if b else "无批",
            "拒数": int(b["拒数"]) if b else 0,
            "指纹": b["指纹"] if b else "",
        })
    return out


def 影子对账() -> dict:
    """跨表双写对账：正式与影子分读后在内存比对，禁止联查。"""
    conn = 连接()
    try:
        收据, 批, 台账 = _正式册(conn)
        影子据, 影子批 = _影子册(conn)
    finally:
        conn.close()

    仅正式 = sorted(set(收据) - set(影子据))
    仅影子 = sorted(set(影子据) - set(收据))
    不一致 = [
        编号 for 编号 in (set(收据) & set(影子据))
        if any(收据[编号][f] != 影子据[编号][f] for f in _收据字段)
    ]
    # 台账校验：正式收据必须有一条同批号的台账行。
    台账缺 = sum(1 for r in 收据.values() if (r["批次号"], r["编号"]) not in 台账)
    批仅正式 = sorted(set(批) - set(影子批))
    批仅影子 = sorted(set(影子批) - set(批))
    return {
        "正式收据": len(收据),
        "影子收据": len(影子据),
        "仅正式": len(仅正式),
        "仅影子": len(仅影子),
        "内容不一致": len(不一致),
        "台账缺行": 台账缺,
        "批仅正式": len(批仅正式),
        "批仅影子": len(批仅影子),
    }
