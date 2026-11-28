import { api, badge, esc, mountShell } from "../api.js";

function 灯色(灯) {
  return { 正常: "ok", 半批: "warn", 缺口: "bad" }[灯] || "mute";
}

async function main() {
  await mountShell("总览");
  const box = document.getElementById("main");
  const data = await api("/api/overview");
  const g = data.概览;
  const 卡片 = [
    ["走廊启用", g["走廊启用"], "ok"],
    ["走廊停用", g["走廊停用"], "mute"],
    ["锁定待证", g["锁定待证"], "warn"],
    ["锁定已证", g["锁定已证"], "ok"],
    ["装载批", g["装载批"], "ok"],
    ["装载批半批", g["装载批半批"], g["装载批半批"] ? "warn" : "ok"],
    ["半批收据", g["半批收据"], g["半批收据"] ? "warn" : "ok"],
    ["收据无批", g["收据无批"], g["收据无批"] ? "bad" : "ok"],
    ["批据台账", g["批据台账"], "ok"],
    ["铸入条数", g["铸入条数"], "ok"],
    ["回退待办", g["回退待办"], "warn"],
    ["贯验落差", g["贯验落差"], g["贯验落差"] ? "bad" : "ok"],
  ];
  const 卡片html = 卡片.map(([k, v, c]) => `
    <div class="card ${c === "bad" ? "card-bad" : c === "warn" ? "card-warn" : ""}">
      <div class="k">${esc(k)}</div><div class="v">${esc(v)}</div>
    </div>`).join("");

  const z = data.影子对账 || {};
  const 影cards = [
    ["正式收据", z["正式收据"]],
    ["影子收据", z["影子收据"]],
    ["仅正式", z["仅正式"], z["仅正式"] ? "bad" : "ok"],
    ["仅影子", z["仅影子"], z["仅影子"] ? "bad" : "ok"],
    ["内容不一致", z["内容不一致"], z["内容不一致"] ? "bad" : "ok"],
    ["台账缺行", z["台账缺行"], z["台账缺行"] ? "bad" : "ok"],
    ["批仅正式", z["批仅正式"], z["批仅正式"] ? "bad" : "ok"],
    ["批仅影子", z["批仅影子"], z["批仅影子"] ? "bad" : "ok"],
  ].map(([k, v, c]) => `
    <div class="card ${c === "bad" ? "card-bad" : ""}">
      <div class="k">${esc(k)}</div><div class="v">${esc(v ?? 0)}</div>
    </div>`).join("");

  const rows = (data.走廊水位 || []).map((r) => `
    <tr>
      <td>${esc(r.编号)}</td>
      <td>${esc(r.名称)}</td>
      <td>${badge(r.状态, window.__状态色)}</td>
      <td>${esc(r.锁定数)}</td>
      <td>${esc(r.锁定金额)}</td>
      <td>${esc(r.全成收据数)}</td>
      <td>${esc(r.半批收据数)}</td>
      <td>${esc(r.无批收据数)}</td>
      <td>${esc(r.铸入数)}</td>
      <td><span class="badge ${灯色(r.水位灯)}">${esc(r.水位灯)}</span></td>
    </tr>`).join("");

  const 批rows = (data.装载批对账 || []).map((b) => `
    <tr class="${b.差额 ? "row-bad" : ""}">
      <td>${esc(b.批次号)}</td>
      <td>${esc(b.走廊编号)}</td>
      <td>${esc(b.夹具名)}</td>
      <td>${esc(b.条数)}</td>
      <td>${esc(b.实收)}</td>
      <td>${esc(b.差额)}</td>
      <td>${esc(b.拒数)}</td>
      <td>${badge(b.状态, window.__状态色)}</td>
      <td class="mono">${esc(b.指纹 || "")}</td>
    </tr>`).join("") || "<tr><td colspan=9>暂无</td></tr>";

  box.innerHTML = `
    <div class="panel"><h2>水位卡片</h2><div class="grid">${卡片html}</div></div>
    <div class="panel"><h2>跨表影子双写对账</h2><div class="grid">${影cards}</div></div>
    <div class="panel"><h2>走廊水位</h2>
      <table><thead><tr><th>编号</th><th>名称</th><th>状态</th><th>锁定数</th><th>锁定金额</th><th>全成收据</th><th>半批收据</th><th>无批收据</th><th>铸入数</th><th>水位灯</th></tr></thead>
      <tbody>${rows || "<tr><td colspan=10>暂无</td></tr>"}</tbody></table>
    </div>
    <div class="panel"><h2>装载批对账（条数 / 实收 / 差额）</h2>
      <table><thead><tr><th>批号</th><th>走廊</th><th>夹具</th><th>条数</th><th>实收</th><th>差额</th><th>拒数</th><th>状态</th><th>指纹</th></tr></thead>
      <tbody>${批rows}</tbody></table>
    </div>`;
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
