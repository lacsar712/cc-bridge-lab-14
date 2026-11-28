"""红测甲：有收据无装载批 / 手工装载批号与收据批次号必须同册。

钉死：收据写入与装载批写入是同一事务、同一批号、同一走廊；
装载批要写得出「半批已拒」，条数=本次成功条数，且与收据批次号集合对得上。
"""
import sqlite3

import pytest


async def _login(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


@pytest.mark.asyncio
async def test_手工装载批据同册同号且条数一致(app_client):
    client = await app_client()
    try:
        await _login(client)
        # 显式传一个合法批号 + 一个非 BAT- 前缀的自定义批号，两路都必须与收据批次号同号。
        for 批次号 in ("BAT-MAN1", "MYBATCH-2"):
            r = await client.post("/api/locks/manual", json={
                "走廊编号": "CR-ETH-BSC",
                "源交易哈希": "0xmanual" + 批次号.lower().replace("-", "") + "aaaaaaaaaaaaaaaaaaaa",
                "金额": 3.0,
                "锁定高度": 210101,
                "批次号": 批次号,
            })
            assert r.status == 200, await r.text()
            lock = await r.json()
            assert lock["批次号"] == 批次号, "收据批次号必须用请求批号"

        # 直接读库核对：每条收据的 批次号 必有一条装载批，且批.条数 == 该批收据数。
        import app.db as db
        conn = sqlite3.connect(db.库路径)
        conn.row_factory = sqlite3.Row
        try:
            receipts = conn.execute("SELECT 编号, 批次号 FROM 锁定收据").fetchall()
            batches = {r["编号"]: dict(r) for r in conn.execute("SELECT * FROM 装载批").fetchall()}
            for rec in receipts:
                批号 = rec["批次号"]
                assert 批号 in batches, f"收据 {rec['编号']} 的批次 {批号} 无装载批（有收据无批）"
                批 = batches[批号]
                assert 批["条数"] == conn.execute(
                    "SELECT COUNT(*) FROM 锁定收据 WHERE 批次号=?", (批号,)
                ).fetchone()[0], f"装载批 {批号} 条数与收据条数不一致"
                assert 批["走廊编号"] == conn.execute(
                    "SELECT 走廊编号 FROM 锁定收据 WHERE 批次号=? LIMIT 1", (批号,)
                ).fetchone()[0], f"装载批 {批号} 走廊与收据不一致"
        finally:
            conn.close()
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_夹具全拒不得留成功批(app_client):
    """夹具全部被拒（资产不符）时，装载批须留「半批已拒」痕迹且条数为 0，不得伪装成空成功。"""
    client = await app_client()
    try:
        await _login(client)
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": "锁定样例_资产不符.json",
        })
        assert r.status == 200, await r.text()
        data = await r.json()
        assert data["成功"] == 0
        import app.db as db
        conn = sqlite3.connect(db.库路径)
        conn.row_factory = sqlite3.Row
        try:
            row = conn.execute("SELECT * FROM 装载批 WHERE 编号=?", (data["批次号"],)).fetchone()
            assert row is not None, "全拒批次也必须落装载批，写得出半批已拒"
            assert row["条数"] == 0
            assert row["状态"] == "半批已拒", row["状态"]
        finally:
            conn.close()
    finally:
        await client.close()
