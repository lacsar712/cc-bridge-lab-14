import { api, esc, mountShell } from "../api.js";

async function refresh() {
  const data = await api("/api/rules");
  document.getElementById("tb").innerHTML = data.列表.map((r) => `
    <tr>
      <td>${esc(r.键)}</td>
      <td><input data-key="${esc(r.键)}" value="${esc(r.值)}" /></td>
      <td>${esc(r.说明)}</td>
      <td><button class="次" data-save="${esc(r.键)}">保存</button></td>
    </tr>`).join("");
}

async function main() {
  await mountShell("桥规");
  const help = await api("/api/help");
  document.getElementById("main").innerHTML = `
    <div class="panel">
      <h2>主链说明</h2>
      <p class="导语">${esc(help.产品)} · ${esc(help.领域)}</p>
      <ol>${(help.主链 || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
    </div>
    <div class="panel">
      <h2>桥规</h2>
      <p class="提示" id="msg"></p>
      <table><thead><tr><th>键</th><th>值</th><th>说明</th><th></th></tr></thead><tbody id="tb"></tbody></table>
    </div>`;
  document.getElementById("tb").onclick = async (ev) => {
    const btn = ev.target.closest("button[data-save]");
    if (!btn) return;
    const key = btn.dataset.save;
    const input = document.querySelector(`input[data-key="${key}"]`);
    try {
      await api("/api/rules", { method: "POST", body: { 键: key, 值: input.value } });
      msg.textContent = "已保存 " + key;
      await refresh();
    } catch (e) { msg.textContent = e.message; }
  };
  await refresh();
}
main().catch((e) => { document.getElementById("main").textContent = e.message; });
