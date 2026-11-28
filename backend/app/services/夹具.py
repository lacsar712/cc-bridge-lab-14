"""离线夹具目录。"""
from __future__ import annotations

import json
from pathlib import Path

from app.db import 夹具目录


def 列出夹具() -> list[dict]:
    root = Path(夹具目录)
    root.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(root.glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            n = len(data.get("锁定列表") or data.get("items") or [])
            说明 = str(data.get("说明") or data.get("desc") or "")
        except Exception:
            n = 0
            说明 = "无法解析"
        out.append({"文件名": p.name, "条数": n, "说明": 说明})
    return out
