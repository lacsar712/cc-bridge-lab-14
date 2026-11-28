import pytest


async def _login(client):
    res = await client.post("/api/login", json={"账号": "admin", "密码": "123456"})
    assert res.status == 200


@pytest.mark.asyncio
async def test_种子可读与主链(app_client):
    client = await app_client()
    try:
        await _login(client)
        ov = await (await client.get("/api/overview")).json()
        assert ov["概览"]["走廊启用"] >= 1
        locks = await (await client.get("/api/locks")).json()
        assert len(locks["列表"]) >= 5

        # 手工装载
        r = await client.post("/api/locks/manual", json={
            "走廊编号": "CR-ETH-BSC",
            "源交易哈希": "0xabcdef0123456789abcdef0123456789abcdef01",
            "金额": 15.5,
            "锁定高度": 210001,
        })
        assert r.status == 200, await r.text()
        lock = await r.json()
        assert lock["状态"] == "待证"

        # 证明
        r = await client.post("/api/proofs/verify", json={
            "锁定编号": lock["编号"],
            "默克尔根": "0xabcdefabcdefabcdefabcdefabcdefabcdefabcd",
            "见证摘要": "witness-test-abcdefghijklmnopqrstuvwxyz012345",
            "通过": True,
        })
        assert r.status == 200, await r.text()

        # 铸入
        r = await client.post("/api/mints", json={
            "锁定编号": lock["编号"],
            "目标交易哈希": "0x1234567890abcdef1234567890abcdef12345678",
            "金额": 15.5,
        })
        assert r.status == 200, await r.text()

        # 贯验
        r = await client.post("/api/reconcile/run", json={"走廊编号": "CR-ETH-BSC"})
        assert r.status == 200, await r.text()
        report = await r.json()
        assert report["结论"] in ("对齐", "落差")
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_夹具装载(app_client):
    client = await app_client()
    try:
        await _login(client)
        r = await client.post("/api/locks/fixture", json={
            "走廊编号": "CR-ETH-BSC",
            "夹具名": "锁定样例_正常.json",
        })
        assert r.status == 200, await r.text()
        data = await r.json()
        assert data["成功"] >= 1
    finally:
        await client.close()
