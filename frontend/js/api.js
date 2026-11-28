export async function api(path, options = {}) {
  const opts = { credentials: "same-origin", ...options };
  if (opts.body && typeof opts.body === "object" && !(opts.body instanceof FormData)) {
    opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(path, opts);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.错误 || data.detail || ("请求失败 " + res.status));
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export function badge(状态, 色表 = {}) {
  const cls = 色表[状态] || "mute";
  return `<span class="badge ${cls}">${状态}</span>`;
}

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export async function mountShell(activeKey) {
  const nav = await api("/api/nav");
  const top = document.getElementById("top");
  if (top) {
    top.innerHTML = `<p class="brand">桥索台</p><p class="tagline">跨链走廊 · 锁定证明 · 铸入回退 · 双边贯验（离线样本）</p>`;
  }
  const dock = document.getElementById("dock");
  if (dock) {
    dock.innerHTML = nav.页面.map((p) => {
      const active = p.键 === activeKey ? "active" : "";
      return `<a class="${active}" href="${p.路径}">${p.标题}</a>`;
    }).join("");
  }
  window.__状态色 = nav.状态色 || {};
  return nav;
}
