"""红测丙（争用）：双装载并发各留半批行——批与据必须同成同败。

钉死：两个线程同时装载同一夹具，同一哈希只能被一方收据；
落败一方整批拒且不留无批收据。最终「收据批次号集合 ⊆ 装载批集合」，
且每个装载批的条数 == 该批实收条数，无半行。
"""
import sqlite3
import threading

import pytest


async def _login(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


@pytest.mark.asyncio
async def test_双装并发不留半批行(app_client):
    client = await app_client()
    try:
        await _login(client)

        # 先建好库与种子，再在两头线程里直接撞写事务，才真正争用同一把写锁。
        from app.services import 锁定 as 锁定服

        栅栏 = threading.Barrier(2)
        结果: list = []
        异常: list = []

        def 装载():
            try:
                栅栏.wait()
                结果.append(锁定服.从夹具装载("CR-ETH-BSC", "锁定样例_正常.json"))
            except Exception as exc:  # noqa: BLE001
                异常.append(exc)

        ts = [threading.Thread(target=装载) for _ in range(2)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()

        assert not 异常, 异常
        assert len(结果) == 2
        assert sum(r["成功"] for r in 结果) == 3, 结果

        import app.db as db
        conn = sqlite3.connect(db.库路径, timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            rec_batches = [r["批次号"] for r in conn.execute("SELECT DISTINCT 批次号 FROM 锁定收据").fetchall()]
            bat_ids = [r["编号"] for r in conn.execute("SELECT 编号 FROM 装载批").fetchall()]
            assert set(rec_batches) <= set(bat_ids), (
                "存在有收据无装载批的批次（半批）："
                f"{sorted(set(rec_batches) - set(bat_ids))}"
            )
            n = conn.execute(
                "SELECT COUNT(*) FROM 锁定收据 WHERE 源交易哈希 LIKE '0xfixaa%'"
            ).fetchone()[0]
            assert n == 3, f"同哈希并发装载被重复落收据：{n} 条"
            for b in conn.execute("SELECT 编号, 条数 FROM 装载批").fetchall():
                got = conn.execute(
                    "SELECT COUNT(*) FROM 锁定收据 WHERE 批次号=?", (b["编号"],)
                ).fetchone()[0]
                assert got == b["条数"], f"批 {b['编号']} 条数 {b['条数']} != 实收 {got}"
            # 两个批号都落账（一成全、一全拒半批），影子册同步，无正式/影子半行。
            assert len(bat_ids) >= 2
            for 表, 影子表 in (("锁定收据", "影子锁定"), ("装载批", "影子装载批")):
                assert conn.execute(f"SELECT COUNT(*) FROM {影子表}").fetchone()[0] == \
                    conn.execute(f"SELECT COUNT(*) FROM {表}").fetchone()[0], f"{表} 与影子未同数"
        finally:
            conn.close()
    finally:
        await client.close()
