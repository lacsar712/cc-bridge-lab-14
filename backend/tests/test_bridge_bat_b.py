"""红测乙：统计/水位不得把半批或孤儿收据粉饰成全成绿。

钉死：总览必须分开读全成据、半批、无批与影子对账，
半批走廊水位灯不得为「正常」，有收据无批必须判「缺口」。
"""
import sqlite3

import pytest


async def _login(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


@pytest.mark.asyncio
async def test_半批水位不得假绿(app_client):
    client = await app_client()
    try:
        await _login(client)
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": "锁定样例_半批.json",
        })
        assert r.status == 200, await r.text()
        data = await r.json()
        assert data["成功"] == 2, data
        assert data["拒数"] == 1, data
        assert data["状态"] == "半批已拒", data

        ov = await (await client.get("/api/overview")).json()
        row = next(x for x in ov["走廊水位"] if x["编号"] == "CR-ETH-BSC")
        assert row["半批收据数"] >= 2, row
        assert row["水位灯"] != "正常", row
        assert ov["概览"]["装载批半批"] >= 1, ov["概览"]
        assert ov["概览"]["收据无批"] == 0, ov["概览"]

        # 模拟失败态：直接落一条有收据无批的孤儿（仅正式册，无影子）。
        import app.db as db
        conn = sqlite3.connect(db.库路径)
        try:
            conn.execute(
                "INSERT INTO 锁定收据(编号, 走廊编号, 批次号, 源交易哈希, 金额, 资产符号, 锁定高度, 状态, 装载于, 备注) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("LK-GHOST", "CR-ETH-BSC", "BAT-GHOST", "0xghost000000000000000000000000000000",
                 9.0, "USDC", 210404, "待证", "2026-11-29 03:00:00", "孤儿"),
            )
            conn.commit()
        finally:
            conn.close()

        ov2 = await (await client.get("/api/overview")).json()
        row2 = next(x for x in ov2["走廊水位"] if x["编号"] == "CR-ETH-BSC")
        assert row2["无批收据数"] >= 1, row2
        assert row2["水位灯"] == "缺口", row2
        assert ov2["概览"]["收据无批"] >= 1, ov2["概览"]
        # 跨表影子与正式对账必须抓出仅正式册的孤儿，不得混册回读。
        assert ov2["影子对账"]["仅正式"] >= 1, ov2["影子对账"]
        # 装载批对账须给出批条数与实收条数的差。
        assert any(b["差额"] != 0 for b in ov2["装载批对账"]), ov2["装载批对账"]

        # 全拒批次：条数 0 但留「半批已拒」，该走廊水位灯也不得为「正常」。
        r3 = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-BSC-ARB",
            "夹具名": "锁定样例_资产不符.json",
        })
        assert r3.status == 200, await r3.text()
        d3 = await r3.json()
        assert d3["状态"] == "半批已拒" and d3["成功"] == 0, d3
        ov3 = await (await client.get("/api/overview")).json()
        row3 = next(x for x in ov3["走廊水位"] if x["编号"] == "CR-BSC-ARB")
        assert row3["半批批数"] >= 1, row3
        assert row3["水位灯"] == "半批", row3
    finally:
        await client.close()
