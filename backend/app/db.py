"""SQLite 连接。测试可改写库路径。"""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

数据目录 = Path(os.environ.get("数据目录", Path(__file__).resolve().parent.parent / "data"))
夹具目录 = Path(os.environ.get("夹具目录", Path(__file__).resolve().parent.parent.parent / "fixtures"))
库路径 = 数据目录 / "桥索.db"


def 连接() -> sqlite3.Connection:
    数据目录.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(库路径)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS 用户 (
  账号 TEXT PRIMARY KEY,
  密码 TEXT NOT NULL,
  显示名 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS 会话 (
  令牌 TEXT PRIMARY KEY,
  账号 TEXT NOT NULL,
  过期于 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS 走廊 (
  编号 TEXT PRIMARY KEY,
  名称 TEXT NOT NULL,
  源链 TEXT NOT NULL,
  目标链 TEXT NOT NULL,
  资产符号 TEXT NOT NULL,
  超时小时 INTEGER NOT NULL DEFAULT 24,
  状态 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS 锁定收据 (
  编号 TEXT PRIMARY KEY,
  走廊编号 TEXT NOT NULL,
  批次号 TEXT NOT NULL,
  源交易哈希 TEXT NOT NULL,
  金额 REAL NOT NULL,
  资产符号 TEXT NOT NULL,
  锁定高度 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (走廊编号) REFERENCES 走廊(编号)
);

CREATE TABLE IF NOT EXISTS 证明单 (
  编号 TEXT PRIMARY KEY,
  锁定编号 TEXT NOT NULL,
  默克尔根 TEXT NOT NULL,
  见证摘要 TEXT NOT NULL,
  核验人 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  核验于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (锁定编号) REFERENCES 锁定收据(编号)
);

CREATE TABLE IF NOT EXISTS 铸入账 (
  编号 TEXT PRIMARY KEY,
  锁定编号 TEXT NOT NULL,
  目标交易哈希 TEXT NOT NULL,
  金额 REAL NOT NULL,
  资产符号 TEXT NOT NULL,
  状态 TEXT NOT NULL,
  铸入于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (锁定编号) REFERENCES 锁定收据(编号)
);

CREATE TABLE IF NOT EXISTS 回退匣 (
  编号 TEXT PRIMARY KEY,
  锁定编号 TEXT NOT NULL UNIQUE,
  原因 TEXT NOT NULL,
  金额 REAL NOT NULL,
  状态 TEXT NOT NULL,
  入匣于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (锁定编号) REFERENCES 锁定收据(编号)
);

CREATE TABLE IF NOT EXISTS 贯验报告 (
  编号 TEXT PRIMARY KEY,
  走廊编号 TEXT NOT NULL,
  业务日 TEXT NOT NULL,
  锁定合计 REAL NOT NULL,
  铸入合计 REAL NOT NULL,
  回退合计 REAL NOT NULL,
  差额 REAL NOT NULL,
  结论 TEXT NOT NULL,
  生成于 TEXT NOT NULL,
  FOREIGN KEY (走廊编号) REFERENCES 走廊(编号)
);

CREATE TABLE IF NOT EXISTS 桥规 (
  键 TEXT PRIMARY KEY,
  值 TEXT NOT NULL,
  说明 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS 装载批 (
  编号 TEXT PRIMARY KEY,
  走廊编号 TEXT NOT NULL,
  夹具名 TEXT NOT NULL,
  条数 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  拒数 INTEGER NOT NULL DEFAULT 0,
  指纹 TEXT NOT NULL DEFAULT ''
);

-- 跨表影子册：只读归档 + 双写两轨。正式册与影子册各自成册，禁止联查回读。
CREATE TABLE IF NOT EXISTS 影子锁定 (
  编号 TEXT PRIMARY KEY,
  走廊编号 TEXT NOT NULL,
  批次号 TEXT NOT NULL,
  源交易哈希 TEXT NOT NULL,
  金额 REAL NOT NULL,
  资产符号 TEXT NOT NULL,
  锁定高度 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  备注 TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS 影子装载批 (
  编号 TEXT PRIMARY KEY,
  走廊编号 TEXT NOT NULL,
  夹具名 TEXT NOT NULL,
  条数 INTEGER NOT NULL,
  状态 TEXT NOT NULL,
  装载于 TEXT NOT NULL,
  拒数 INTEGER NOT NULL DEFAULT 0,
  指纹 TEXT NOT NULL DEFAULT ''
);

-- 装载批与收据同生：批内真落收据的条数缓存，供闸门与水位灯分开读。
CREATE TABLE IF NOT EXISTS 装载批收据 (
  批号 TEXT NOT NULL,
  收据编号 TEXT NOT NULL,
  写入于 TEXT NOT NULL,
  PRIMARY KEY (批号, 收据编号)
);
"""


def 建表(conn: sqlite3.Connection | None = None) -> None:
    own = conn is None
    if own:
        conn = 连接()
    assert conn is not None
    conn.executescript(SCHEMA)
    conn.commit()
    if own:
        conn.close()
