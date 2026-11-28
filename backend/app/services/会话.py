"""登录会话。"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta

from app.db import 连接
from app.services.时间 import 此刻


def 登录(账号: str, 密码: str) -> str:
    conn = 连接()
    try:
        row = conn.execute("SELECT 账号, 密码 FROM 用户 WHERE 账号=?", (账号,)).fetchone()
        if not row or row["密码"] != 密码:
            raise ValueError("账号或密码不对")
        token = secrets.token_hex(16)
        exp = (datetime.now() + timedelta(hours=12)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("DELETE FROM 会话 WHERE 账号=?", (账号,))
        conn.execute("INSERT INTO 会话(令牌, 账号, 过期于) VALUES (?,?,?)", (token, 账号, exp))
        conn.commit()
        return token
    finally:
        conn.close()


def 读取用户(令牌: str | None) -> str:
    if not 令牌:
        return ""
    conn = 连接()
    try:
        row = conn.execute("SELECT 账号, 过期于 FROM 会话 WHERE 令牌=?", (令牌,)).fetchone()
        if not row:
            return ""
        if row["过期于"] < 此刻():
            conn.execute("DELETE FROM 会话 WHERE 令牌=?", (令牌,))
            conn.commit()
            return ""
        return row["账号"]
    finally:
        conn.close()


def 注销(令牌: str | None) -> None:
    if not 令牌:
        return
    conn = 连接()
    try:
        conn.execute("DELETE FROM 会话 WHERE 令牌=?", (令牌,))
        conn.commit()
    finally:
        conn.close()
