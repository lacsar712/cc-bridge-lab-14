import { api, badge, esc, mountShell } from "../api.js";

async function refresh() {
  const ready = (await api("/api/locks")).列表.filter((x) => x.状态 === "已证");
  document.getElementById("ready").innerHTML = ready.map((r) => `
    <tr>
      <td><button class="次" data-id="${esc(r.编号)}" data-amt="${esc(r.金额)}" data-asset="${esc(r.资产符号)}">选用</button> ${esc(r.编号)}</td>
      <td>${esc(r.走廊编号)}</td>
      <td>${esc(r.金额)} ${esc(r.资产符号)}</td>
    </tr>`).join("") || "<tr><td colspan=3>没有已证待铸</td></tr>";
  const mints = (await api("/api/mints")).列表;
  document.getElementById("tb").innerHTML = mints.map((r) => `
    <tr>
      <td>${esc(r.编号)}</td><td>${esc(r.锁定编号)}</td>
      <td class="mono">${esc(r.目标交易哈希)}</td>
      <td>${esc(r.金额)} ${esc(r.资产符号)}</td>
      <td>${badge(r.状态, window.__状态色)}</td>
      <td>${esc(r.铸入于)}</td>
      <td>${r.状态 === "已铸入" ? `<button class="次" data-void="${esc(r.编号)}">作废</button>` : ""}</td>
    </tr>`).join("") || "<tr><td colspan=7>暂无</td></tr>";
}

async function main() {
  await mountShell("铸入");
  document.getElementById("main").innerHTML = `
    <div class="panel">
      <h2>记铸入账</h2>
      <div class="row">
        <label>锁定编号<input id="锁定编号" /></label>
        <label>目标交易哈希<input id="哈希" class="mono" style="min-width:260px" /></label>
        <label>金额<input id="金额" type="number" step="0.0001" /></label>
        <button id="go">记账</button>
      </div>
      <p class="提示" id="msg"></p>
    </div>
    <div class="panel"><h2>已证待铸</h2>
      <table><thead><tr><th>锁定</th><th>走廊</th><th>金额</th></tr></thead><tbody id="ready"></tbody></table>
    </div>
    <div class="panel"><h2>铸入账</h2>
      <table><thead><tr><th>编号</th><th>锁定</th><th>目标哈希</th><th>金额</th><th>状态</th><th>时间</th><th>操作</th></tr></thead><tbody id="tb"></tbody></table>
    </div>`;
  document.getElementById("ready").onclick = (ev) => {
    const btn = ev.target.closest("button[data-id]");
    if (!btn) return;
    锁定编号.value = btn.dataset.id;
    金额.value = btn.dataset.amt;
  };
  document.getElementById("go").onclick = async () => {
    try {
      await api("/api/mints", { method: "POST", body: { 锁定编号: 锁定编号.value, 目标交易哈希: 哈希.value, 金额: Number(金额.value) } });
      msg.textContent = "铸入已记账";
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  document.getElementById("tb").onclick = async (ev) => {
    const btn = ev.target.closest("button[data-void]");
    if (!btn) return;
    try {
      await api("/api/mints/void", { method: "POST", body: { 编号: btn.dataset.void, 原因: "页面作废" } });
      msg.textContent = "已作废";
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  await refresh();
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
