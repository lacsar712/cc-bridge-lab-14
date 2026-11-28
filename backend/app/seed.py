"""首次启动写入样例行，保证页面非白板。"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from app.db import 建表, 连接


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _种子指纹(批次号: str, 条数: int) -> str:
    内容 = json.dumps({"批次号": 批次号, "条数": 条数}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(内容.encode("utf-8")).hexdigest()


def 确保种子() -> None:
    建表()
    conn = 连接()
    try:
        n = conn.execute("SELECT COUNT(*) AS c FROM 用户").fetchone()["c"]
        if n:
            _补归档(conn)
            return
        conn.execute(
            "INSERT INTO 用户(账号, 密码, 显示名) VALUES (?, ?, ?)",
            ("admin", "123456", "桥索值班"),
        )
        走廊们 = [
            ("CR-ETH-BSC", "以太到币安", "Ethereum", "BSC", "USDC", 24, "启用", "主走廊"),
            ("CR-BSC-ARB", "币安到arbitrum", "BSC", "Arbitrum", "USDT", 18, "启用", "次走廊"),
            ("CR-ARB-BASE", "arbitrum到base", "Arbitrum", "Base", "ETH", 12, "停用", "维护中"),
            ("CR-BASE-OP", "base到optimism", "Base", "Optimism", "USDC", 36, "启用", "长超时"),
            ("CR-OP-ETH", "optimism回以太", "Optimism", "Ethereum", "WETH", 24, "启用", "回程"),
        ]
        conn.executemany(
            "INSERT INTO 走廊(编号, 名称, 源链, 目标链, 资产符号, 超时小时, 状态, 备注) VALUES (?,?,?,?,?,?,?,?)",
            走廊们,
        )
        规则 = [
            ("最低证明长度", "32", "见证摘要最短字符"),
            ("同哈希幂等", "开", "相同源交易哈希不得重复装载"),
            ("铸入须先证明", "开", "未通过证明的锁定不可铸入"),
            ("超时自动入匣", "开", "超过走廊超时小时且未铸入则入回退匣"),
            ("贯验差额公差", "0.01", "双边贯验允许的金额浮差"),
            ("禁止混走廊铸入", "开", "铸入账必须落在锁定所属走廊"),
        ]
        conn.executemany("INSERT INTO 桥规(键, 值, 说明) VALUES (?,?,?)", 规则)

        base = datetime.now() - timedelta(hours=6)
        locks = [
            ("LK-1001", "CR-ETH-BSC", "BAT-A1", "0xethlock1001aaaaaaaaaaaaaaaaaaaaaaaa", 1000.0, "USDC", 191001, "待证", (base).strftime("%Y-%m-%d %H:%M:%S"), "样例待证"),
            ("LK-1002", "CR-ETH-BSC", "BAT-A1", "0xethlock1002bbbbbbbbbbbbbbbbbbbbbbbb", 250.5, "USDC", 191002, "已证", (base + timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S"), "样例已证"),
            ("LK-1003", "CR-BSC-ARB", "BAT-B1", "0xbsclock1003cccccccccccccccccccccccc", 80.0, "USDT", 88001, "已铸", (base + timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S"), "样例已铸"),
            ("LK-1004", "CR-BSC-ARB", "BAT-B1", "0xbsclock1004dddddddddddddddddddddddd", 40.0, "USDT", 88002, "超时回退", (base - timedelta(hours=30)).strftime("%Y-%m-%d %H:%M:%S"), "样例超时"),
            ("LK-1005", "CR-BASE-OP", "BAT-C1", "0xbaselock1005eeeeeeeeeeeeeeeeeeeeee", 1.25, "USDC", 12001, "待证", (base + timedelta(minutes=40)).strftime("%Y-%m-%d %H:%M:%S"), "样例长超时走廊"),
            ("LK-1006", "CR-OP-ETH", "BAT-D1", "0xoplock1006ffffffffffffffffffffffff", 0.5, "WETH", 55001, "已证", (base + timedelta(minutes=50)).strftime("%Y-%m-%d %H:%M:%S"), "回程已证"),
            ("LK-1007", "CR-ETH-BSC", "BAT-A2", "0xethlock1007gggggggggggggggggggggggg", 500.0, "USDC", 191010, "待证", (base + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S"), "第二批发"),
        ]
        conn.executemany(
            "INSERT INTO 锁定收据(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) VALUES (?,?,?,?,?,?,?,?,?,?)",
            locks,
        )
        conn.executemany(
            "INSERT INTO 影子锁定(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) VALUES (?,?,?,?,?,?,?,?,?,?)",
            locks,
        )
        proofs = [
            ("PF-2002", "LK-1002", "0xroot1002aaaaaaaaaaaaaaaaaaaaaaaaaa", "witness-1002-abcdefghijklmnopqrstuvwxyz012345", "值班甲", "通过", (base + timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"), ""),
            ("PF-2003", "LK-1003", "0xroot1003bbbbbbbbbbbbbbbbbbbbbbbbbb", "witness-1003-abcdefghijklmnopqrstuvwxyz012345", "值班乙", "通过", (base + timedelta(minutes=25)).strftime("%Y-%m-%d %H:%M:%S"), ""),
            ("PF-2006", "LK-1006", "0xroot1006cccccccccccccccccccccccccc", "witness-1006-abcdefghijklmnopqrstuvwxyz012345", "值班甲", "通过", (base + timedelta(minutes=55)).strftime("%Y-%m-%d %H:%M:%S"), ""),
        ]
        conn.executemany(
            "INSERT INTO 证明单(编号, 锁定编号, 默克尔根, 见证摘要, 核验人, 状态, 核验于, 备注) VALUES (?,?,?,?,?,?,?,?)",
            proofs,
        )
        mints = [
            ("MN-3003", "LK-1003", "0xarbmint1003aaaaaaaaaaaaaaaaaaaaaaaa", 80.0, "USDT", "已铸入", (base + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S"), ""),
        ]
        conn.executemany(
            "INSERT INTO 铸入账(编号, 锁定编号, 目标交易哈希, 金额, 资产符号, 状态, 铸入于, 备注) VALUES (?,?,?,?,?,?,?,?)",
            mints,
        )
        refunds = [
            ("RF-4004", "LK-1004", "超过走廊超时小时且无铸入", 40.0, "待回退", (base - timedelta(hours=5)).strftime("%Y-%m-%d %H:%M:%S"), "种子超时样例"),
        ]
        conn.executemany(
            "INSERT INTO 回退匣(编号, 锁定编号, 原因, 金额, 状态, 入匣于, 备注) VALUES (?,?,?,?,?,?,?)",
            refunds,
        )
        批行 = [
            ("BAT-A1", "CR-ETH-BSC", "种子内置", 2, "完成", _now(), 0, _种子指纹("BAT-A1", 2)),
            ("BAT-B1", "CR-BSC-ARB", "种子内置", 2, "完成", _now(), 0, _种子指纹("BAT-B1", 2)),
            ("BAT-C1", "CR-BASE-OP", "种子内置", 1, "完成", _now(), 0, _种子指纹("BAT-C1", 1)),
            ("BAT-D1", "CR-OP-ETH", "种子内置", 1, "完成", _now(), 0, _种子指纹("BAT-D1", 1)),
            ("BAT-A2", "CR-ETH-BSC", "种子内置", 1, "完成", _now(), 0, _种子指纹("BAT-A2", 1)),
        ]
        conn.executemany(
            "INSERT INTO 装载批(编号, 走廊编号, 夹具名, 条数, 状态, 装载于, 拒数, 指纹) VALUES (?,?,?,?,?,?,?,?)",
            批行,
        )
        conn.executemany(
            "INSERT INTO 影子装载批(编号, 走廊编号, 夹具名, 条数, 状态, 装载于, 拒数, 指纹) VALUES (?,?,?,?,?,?,?,?)",
            批行,
        )
        conn.executemany(
            "INSERT INTO 装载批收据(批号, 收据编号, 写入于) VALUES (?,?,?)",
            [(r[2], r[0], r[8]) for r in locks],
        )
        conn.execute(
            "INSERT INTO 贯验报告(编号, 走廊编号, 业务日, 锁定合计, 铸入合计, 回退合计, 差额, 结论, 生成于) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                "RC-SEED-1",
                "CR-BSC-ARB",
                datetime.now().strftime("%Y-%m-%d"),
                120.0,
                80.0,
                40.0,
                0.0,
                "对齐",
                _now(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _补归档(conn) -> None:
    """只读归档的存量升级：仅针对初始快照遗留的老批号补批、影子册回灌、台账补齐。

    只为已知老批号建批；任意新出现的「有收据无批」孤儿一律不补，交给水位灯报缺口，
    避免用一次启动把缺陷粉饰成绿（禁止单点救齐，也禁止做成手工补批）。
    """
    老批号 = {"BAT-A1", "BAT-B1", "BAT-C1", "BAT-D1", "BAT-A2", "BAT-SEED"}
    已有影子 = conn.execute("SELECT COUNT(*) AS c FROM 影子锁定").fetchone()["c"]
    if not 已有影子:
        批们 = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 装载批").fetchall()}
        实收: dict[str, int] = {}
        for r in conn.execute("SELECT * FROM 锁定收据").fetchall():
            实收[r["批次号"]] = 实收.get(r["批次号"], 0) + 1
        for 批次号, n in 实收.items():
            if 批次号 in 老批号 and 批次号 not in 批们:
                row = conn.execute(
                    "SELECT 走廊编号, 装载于 FROM 锁定收据 WHERE 批次号=? LIMIT 1", (批次号,)
                ).fetchone()
                conn.execute(
                    "INSERT INTO 装载批(编号, 走廊编号, 夹具名, 条数, 状态, 装载于, 拒数, 指纹) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (批次号, row["走廊编号"], "存量补归档", n, "完成", row["装载于"], 0,
                     _种子指纹(批次号, n)),
                )
        for r in conn.execute("SELECT * FROM 锁定收据").fetchall():
            conn.execute(
                "INSERT OR IGNORE INTO 影子锁定(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (r["编号"], r["走廊编号"], r["批次号"], r["源交易哈希"], r["金额"],
                 r["资产符号"], r["锁定高度"], r["状态"], r["装载于"], r["备注"]),
            )
        for r in conn.execute("SELECT * FROM 装载批").fetchall():
            conn.execute(
                "INSERT OR IGNORE INTO 影子装载批(编号, 走廊编号, 夹具名, 条数, 状态, 装载于, 拒数, 指纹) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (r["编号"], r["走廊编号"], r["夹具名"], r["条数"], r["状态"],
                 r["装载于"], r["拒数"], r["指纹"]),
            )
    # 台账补齐（幂等）：每条正式收据都要有同批号台账行。
    for r in conn.execute("SELECT 批次号, 编号, 装载于 FROM 锁定收据").fetchall():
        conn.execute(
            "INSERT OR IGNORE INTO 装载批收据(批号, 收据编号, 写入于) VALUES (?,?,?)",
            (r["批次号"], r["编号"], r["装载于"]),
        )
    conn.commit()
