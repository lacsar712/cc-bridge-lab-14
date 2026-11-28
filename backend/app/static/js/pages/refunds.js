import { api, badge, esc, mountShell } from "../api.js";

async function refresh() {
  const data = await api("/api/refunds");
  document.getElementById("tb").innerHTML = data.列表.map((r) => `
    <tr>
      <td>${esc(r.编号)}</td>
      <td>${esc(r.锁定编号)}</td>
      <td>${esc(r.金额)}</td>
      <td>${esc(r.原因)}</td>
      <td>${badge(r.状态, window.__状态色)}</td>
      <td>${esc(r.入匣于)}</td>
      <td>${r.状态 === "待回退" ? `<button class="次" data-done="${esc(r.编号)}">标记已回退</button>` : ""}</td>
    </tr>`).join("") || "<tr><td colspan=7>暂无</td></tr>";
}

async function main() {
  await mountShell("回退");
  const candidates = (await api("/api/locks")).列表.filter((x) => ["待证", "已证", "驳回"].includes(x.状态));
  document.getElementById("main").innerHTML = `
    <div class="panel">
      <h2>回退操作</h2>
      <div class="row">
        <label>锁定编号<select id="锁定">${candidates.map((c) => `<option value="${esc(c.编号)}">${esc(c.编号)} · ${esc(c.状态)}</option>`).join("")}</select></label>
        <label>原因<input id="原因" value="人工入匣" /></label>
        <button id="manual">手工入匣</button>
        <button class="次" id="scan">扫描超时</button>
      </div>
      <p class="提示" id="msg"></p>
    </div>
    <div class="panel"><h2>回退匣</h2>
      <table><thead><tr><th>编号</th><th>锁定</th><th>金额</th><th>原因</th><th>状态</th><th>入匣于</th><th>操作</th></tr></thead><tbody id="tb"></tbody></table>
    </div>`;
  document.getElementById("manual").onclick = async () => {
    try {
      await api("/api/refunds/manual", { method: "POST", body: { 锁定编号: 锁定.value, 原因: 原因.value } });
      msg.textContent = "已入匣";
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  document.getElementById("scan").onclick = async () => {
    try {
      const r = await api("/api/refunds/scan", { method: "POST", body: {} });
      msg.textContent = `扫描完成，入匣 ${r.条数 || 0} 条`;
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  document.getElementById("tb").onclick = async (ev) => {
    const btn = ev.target.closest("button[data-done]");
    if (!btn) return;
    await api("/api/refunds/done", { method: "POST", body: { 编号: btn.dataset.done } });
    await refresh();
  };
  await refresh();
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
