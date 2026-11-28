import pytest


@pytest.mark.asyncio
async def test_登录页含密码线索(app_client):
    client = await app_client()
    try:
        res = await client.get("/login")
        text = await res.text()
        assert res.status == 200
        assert "登录" in text and "密码" in text
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_未登录接口401(app_client):
    client = await app_client()
    try:
        res = await client.get("/api/overview")
        assert res.status == 401
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_错误密码(app_client):
    client = await app_client()
    try:
        res = await client.post("/api/login", json={"账号": "admin", "密码": "bad"})
        assert res.status == 400
    finally:
        await client.close()
