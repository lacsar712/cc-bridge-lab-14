import { api, badge, esc, mountShell } from "../api.js";

async function refresh() {
  const list = (await api("/api/reconcile")).列表;
  document.getElementById("tb").innerHTML = list.map((r) => `
    <tr>
      <td>${esc(r.编号)}</td>
      <td>${esc(r.走廊编号)}</td>
      <td>${esc(r.业务日)}</td>
      <td>${esc(r.锁定合计)}</td>
      <td>${esc(r.铸入合计)}</td>
      <td>${esc(r.回退合计)}</td>
      <td>${esc(r.差额)}</td>
      <td>${badge(r.结论, window.__状态色)}</td>
      <td>${esc(r.生成于)}</td>
    </tr>`).join("") || "<tr><td colspan=9>暂无</td></tr>";
}

async function main() {
  await mountShell("贯验");
  const corridors = (await api("/api/corridors")).列表;
  document.getElementById("main").innerHTML = `
    <div class="panel">
      <h2>双边贯验</h2>
      <div class="row">
        <label>走廊<select id="走廊">${corridors.map((c) => `<option value="${esc(c.编号)}">${esc(c.编号)} · ${esc(c.名称)}</option>`).join("")}</select></label>
        <button class="次" id="preview">预览</button>
        <button id="run">生成报告</button>
      </div>
      <pre id="prev" class="mono" style="white-space:pre-wrap;color:var(--mute)"></pre>
      <p class="提示" id="msg"></p>
    </div>
    <div class="panel"><h2>贯验报告</h2>
      <table><thead><tr><th>编号</th><th>走廊</th><th>业务日</th><th>锁定</th><th>铸入</th><th>回退</th><th>差额</th><th>结论</th><th>时间</th></tr></thead><tbody id="tb"></tbody></table>
    </div>`;
  document.getElementById("preview").onclick = async () => {
    const r = await api("/api/reconcile/preview?走廊编号=" + encodeURIComponent(走廊.value));
    prev.textContent = JSON.stringify(r, null, 2);
  };
  document.getElementById("run").onclick = async () => {
    try {
      const r = await api("/api/reconcile/run", { method: "POST", body: { 走廊编号: 走廊.value } });
      msg.textContent = `报告 ${r.编号} · ${r.结论}`;
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  await refresh();
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
