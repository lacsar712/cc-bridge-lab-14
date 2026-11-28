"""桥索台 aiohttp 入口：多 HTML 真翻页 + JSON API。"""
from __future__ import annotations

import json
import os
from pathlib import Path

from aiohttp import web

from app.seed import 确保种子
from app.services import 回退 as 回退服
from app.services import 夹具 as 夹具服
from app.services import 会话 as 会话服
from app.services import 走廊 as 走廊服
from app.services import 桥规 as 桥规服
from app.services import 证明 as 证明服
from app.services import 统计 as 统计服
from app.services import 说明 as 说明服
from app.services import 贯验 as 贯验服
from app.services import 锁定 as 锁定服
from app.services import 铸入 as 铸入服
from app.services import 目录 as 目录服

静态目录 = Path(__file__).resolve().parent / "static"
COOKIE = "bridge_session"
端口 = int(os.environ.get("端口", "8900"))


def _json(data, status: int = 200) -> web.Response:
    return web.Response(
        text=json.dumps(data, ensure_ascii=False),
        status=status,
        content_type="application/json",
        charset="utf-8",
    )


def _读json(request: web.Request) -> dict:
    # sync helper used after await request.json()
    return {}


async def _body(request: web.Request) -> dict:
    try:
        data = await request.json()
    except Exception as exc:
        raise web.HTTPBadRequest(text=json.dumps({"错误": "请求体不是 JSON"}, ensure_ascii=False)) from exc
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text=json.dumps({"错误": "请求体须为对象"}, ensure_ascii=False))
    return data


def _账号(request: web.Request) -> str:
    return 会话服.读取用户(request.cookies.get(COOKIE))


def _需登录(request: web.Request) -> str:
    账号 = _账号(request)
    if not 账号:
        raise web.HTTPUnauthorized(text=json.dumps({"错误": "未登录"}, ensure_ascii=False))
    return 账号


def _页面(name: str) -> web.Response:
    path = 静态目录 / name
    if not path.is_file():
        raise web.HTTPNotFound()
    return web.Response(text=path.read_text(encoding="utf-8"), content_type="text/html", charset="utf-8")


async def 首页(request: web.Request) -> web.Response:
    if not _账号(request):
        raise web.HTTPFound("/login")
    return _页面("index.html")


async def 登录页(request: web.Request) -> web.Response:
    return _页面("login.html")


async def 子页(request: web.Request) -> web.Response:
    if not _账号(request):
        raise web.HTTPFound("/login")
    name = request.match_info["name"]
    if not name.endswith(".html"):
        raise web.HTTPNotFound()
    return _页面(name)


async def 健康(request: web.Request) -> web.Response:
    return _json({"ok": True, "lab": "cc-bridge-lab"})


async def api_login(request: web.Request) -> web.Response:
    body = await _body(request)
    账号 = str(body.get("账号") or body.get("username") or "")
    密码 = str(body.get("密码") or body.get("password") or "")
    try:
        token = 会话服.登录(账号, 密码)
    except ValueError as exc:
        return _json({"错误": str(exc)}, 400)
    resp = _json({"ok": True, "账号": 账号})
    resp.set_cookie(COOKIE, token, httponly=True, path="/", max_age=12 * 3600)
    return resp


async def api_logout(request: web.Request) -> web.Response:
    会话服.注销(request.cookies.get(COOKIE))
    resp = _json({"ok": True})
    resp.del_cookie(COOKIE, path="/")
    return resp


async def api_me(request: web.Request) -> web.Response:
    账号 = _账号(request)
    if not 账号:
        return _json({"错误": "未登录"}, 401)
    return _json({"账号": 账号})


def _safe(fn):
    async def wrapper(request: web.Request):
        _需登录(request)
        try:
            if request.method in ("POST", "PUT", "PATCH"):
                body = await _body(request)
                result = fn(request, body)
            else:
                result = fn(request)
            if hasattr(result, "__await__"):
                result = await result  # type: ignore
            return _json(result)
        except ValueError as exc:
            return _json({"错误": str(exc)}, 400)

    return wrapper


@_safe
def api_nav(request: web.Request):
    return {"页面": 目录服.导航(), "状态色": 目录服.状态色(), "说明": 说明服.主链说明()}


@_safe
def api_overview(request: web.Request):
    return {
        "概览": 统计服.概览(),
        "走廊水位": 统计服.走廊水位(),
        "装载批对账": 统计服.装载批对账(),
        "影子对账": 统计服.影子对账(),
    }


@_safe
def api_corridors(request: web.Request):
    return {"列表": 走廊服.列表()}


@_safe
def api_corridor_add(request: web.Request, body: dict):
    return 走廊服.新增(body)


@_safe
def api_corridor_status(request: web.Request, body: dict):
    return 走廊服.改状态(str(body.get("编号", "")), str(body.get("状态", "")))


@_safe
def api_corridor_timeout(request: web.Request, body: dict):
    return 走廊服.改超时(str(body.get("编号", "")), int(body.get("超时小时", 0)))


@_safe
def api_locks(request: web.Request):
    q = request.rel_url.query
    return {"列表": 锁定服.列表(q.get("走廊编号"), q.get("状态")), "批次": 锁定服.装载批列表()}


@_safe
def api_lock_manual(request: web.Request, body: dict):
    return 锁定服.手工装载(body)


@_safe
def api_lock_fixture(request: web.Request, body: dict):
    return 锁定服.从夹具装载(str(body.get("走廊编号", "")), str(body.get("夹具名", "")))


@_safe
def api_lock_note(request: web.Request, body: dict):
    return 锁定服.改备注(str(body.get("编号", "")), str(body.get("备注", "")))


@_safe
def api_proofs(request: web.Request):
    return {"列表": 证明服.列表(request.rel_url.query.get("锁定编号"))}


@_safe
def api_proof_verify(request: web.Request, body: dict):
    账号 = _账号(request)
    return 证明服.核验(body, 账号)


@_safe
def api_mints(request: web.Request):
    return {"列表": 铸入服.列表(request.rel_url.query.get("锁定编号"))}


@_safe
def api_mint_add(request: web.Request, body: dict):
    return 铸入服.记账(body)


@_safe
def api_mint_void(request: web.Request, body: dict):
    return 铸入服.作废(str(body.get("编号", "")), str(body.get("原因", "")))


@_safe
def api_refunds(request: web.Request):
    return {"列表": 回退服.列表(request.rel_url.query.get("状态"))}


@_safe
def api_refund_manual(request: web.Request, body: dict):
    return 回退服.手工入匣(str(body.get("锁定编号", "")), str(body.get("原因", "")))


@_safe
def api_refund_scan(request: web.Request, body: dict):
    return 回退服.扫描超时()


@_safe
def api_refund_done(request: web.Request, body: dict):
    return 回退服.标记已回退(str(body.get("编号", "")), str(body.get("备注", "")))


@_safe
def api_reconcile(request: web.Request):
    return {"列表": 贯验服.列表()}


@_safe
def api_reconcile_preview(request: web.Request):
    走廊编号 = request.rel_url.query.get("走廊编号", "")
    return 贯验服.预览(走廊编号)


@_safe
def api_reconcile_run(request: web.Request, body: dict):
    return 贯验服.执行(str(body.get("走廊编号", "")), body.get("业务日"))


@_safe
def api_rules(request: web.Request):
    return {"列表": 桥规服.列表()}


@_safe
def api_rule_set(request: web.Request, body: dict):
    return 桥规服.改(str(body.get("键", "")), str(body.get("值", "")))


@_safe
def api_fixtures(request: web.Request):
    return {"列表": 夹具服.列出夹具()}


@_safe
def api_help(request: web.Request):
    return 说明服.主链说明()


def 创建应用() -> web.Application:
    确保种子()
    app = web.Application()
    app.router.add_get("/", 首页)
    app.router.add_get("/login", 登录页)
    app.router.add_get("/p/{name}", 子页)
    app.router.add_get("/health", 健康)
    app.router.add_post("/api/login", api_login)
    app.router.add_post("/api/logout", api_logout)
    app.router.add_get("/api/me", api_me)
    app.router.add_get("/api/nav", api_nav)
    app.router.add_get("/api/overview", api_overview)
    app.router.add_get("/api/corridors", api_corridors)
    app.router.add_post("/api/corridors", api_corridor_add)
    app.router.add_post("/api/corridors/status", api_corridor_status)
    app.router.add_post("/api/corridors/timeout", api_corridor_timeout)
    app.router.add_get("/api/locks", api_locks)
    app.router.add_post("/api/locks/manual", api_lock_manual)
    app.router.add_post("/api/locks/fixture", api_lock_fixture)
    app.router.add_post("/api/locks/note", api_lock_note)
    app.router.add_get("/api/proofs", api_proofs)
    app.router.add_post("/api/proofs/verify", api_proof_verify)
    app.router.add_get("/api/mints", api_mints)
    app.router.add_post("/api/mints", api_mint_add)
    app.router.add_post("/api/mints/void", api_mint_void)
    app.router.add_get("/api/refunds", api_refunds)
    app.router.add_post("/api/refunds/manual", api_refund_manual)
    app.router.add_post("/api/refunds/scan", api_refund_scan)
    app.router.add_post("/api/refunds/done", api_refund_done)
    app.router.add_get("/api/reconcile", api_reconcile)
    app.router.add_get("/api/reconcile/preview", api_reconcile_preview)
    app.router.add_post("/api/reconcile/run", api_reconcile_run)
    app.router.add_get("/api/rules", api_rules)
    app.router.add_post("/api/rules", api_rule_set)
    app.router.add_get("/api/fixtures", api_fixtures)
    app.router.add_get("/api/help", api_help)
    app.router.add_static("/static/", path=str(静态目录), name="static")
    return app


def main() -> None:
    web.run_app(创建应用(), host="0.0.0.0", port=端口)


if __name__ == "__main__":
    main()
