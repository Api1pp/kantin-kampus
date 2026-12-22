const $ = (id) => document.getElementById(id);
const esc = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const money = (n) => "Rp" + Number(n).toLocaleString("id-ID");
const stages = ["Diterima", "Dimasak", "Siap Diambil"];
let menu = [],
  cart = {},
  category = "Semua",
  admin = false,
  nim = "",
  orders = [],
  filter = "Semua",
  generation = 0,
  detailId = null,
  busy = false,
  timer;
const message = (t) => {
  clearTimeout(timer);
  $("toast").textContent = t;
  $("toast").hidden = false;
  timer = setTimeout(() => ($("toast").hidden = true), 4000);
};
async function api(path, method = "GET", data) {
  const r = await fetch("/api/" + path, {
    method,
    cache: "no-store",
    headers: data ? { "Content-Type": "application/json" } : {},
    body: JSON.stringify(data),
  });
  const json = await r
    .json()
    .catch(() => ({
      success: false,
      message: "Respons server tidak terbaca.",
    }));
  if (!r.ok || json.success === false)
    throw Error(json.message || "Permintaan gagal.");
  return json;
}
function photo(id) {
  return (
    '<div class="photo p' + ([1, 2, 3, 4].includes(id) ? id : 0) + '"></div>'
  );
}
function quantity(id) {
  return `<div class="qty"><button aria-label="Kurangi" data-minus="${id}">−</button><b>${cart[id]}</b><button aria-label="Tambah satu" data-plus="${id}" ${cart[id] >= 99 ? "disabled" : ""}>+</button></div>`;
}
function draw() {
  $("count").textContent = Object.values(cart).reduce((a, b) => a + b, 0);
  const q = $("search").value.trim().toLowerCase();
  $("grid").innerHTML =
    menu
      .filter(
        (m) =>
          (category === "Semua" || m.category === category) &&
          m.name.toLowerCase().includes(q),
      )
      .map(
        (m) =>
          `<article>${photo(m.id)}<div class="info"><h3>${esc(m.name)}</h3><p>${esc(m.description)}</p><div class="row"><strong>${money(m.price)}</strong>${!m.available ? "<button disabled>Habis</button>" : cart[m.id] ? quantity(m.id) : `<button data-plus="${m.id}">+ Tambah</button>`}</div></div></article>`,
      )
      .join("") ||
    "<p>Menu tidak ditemukan. Coba kata lain atau pilih Semua.</p>";
}
async function loadMenu() {
  try {
    menu = (await api("menu")).data;
    draw();
  } catch (e) {
    $("grid").innerHTML =
      '<p>Menu gagal dimuat. <button data-retry="1">Coba lagi</button></p>';
  }
}
$("search").oninput = draw;
$("filters").onclick = (e) => {
  if (e.target.matches("button")) {
    category = e.target.textContent;
    for (const b of $("filters").children)
      b.classList.toggle("active", b === e.target);
    draw();
  }
};
function modal(title, html) {
  $("heading").textContent = title;
  $("content").innerHTML = html;
  $("error").textContent = "";
  if (!$("drawer").open) $("drawer").showModal();
}
$("close").onclick = () => $("drawer").close();
$("drawer").onclose = () => {
  detailId = null;
};
$("drawer").oncancel = (e) => {
  if (busy) e.preventDefault();
};
function basket() {
  detailId = null;
  const selected = menu.filter((m) => cart[m.id]);
  const total = selected.reduce((a, m) => a + m.price * cart[m.id], 0);
  const name = $("name")?.value || "",
    student = $("student")?.value || nim;
  modal(
    "Keranjang",
    selected.length
      ? selected
          .map(
            (m) =>
              `<div class="row item">${photo(m.id)}<div>${esc(m.name)}<small>${money(m.price * cart[m.id])}</small></div>${quantity(m.id)}</div>`,
          )
          .join("") +
          `<div class="row"><b>Total</b><h3>${money(total)}</h3></div>
 <form id="checkout"><label>Nama pemesan<input id="name" required maxlength="80" pattern=".*[^ ].*" autocomplete="name" value="${esc(name)}"></label>
 <label>NIM<input id="student" inputmode="numeric" pattern="[0-9]+" required maxlength="24" value="${esc(student)}"></label>
 <button>Kirim pesanan</button></form>`
      : '<p class="item">Keranjang masih kosong. Pilih menu dulu, ya.</p>',
  );
  if ($("checkout")) $("checkout").onsubmit = checkout;
}
$("basket").onclick = basket;
async function checkout(e) {
  e.preventDefault();
  if (busy) return;
  const data = {
    customer_name: $("name").value.trim(),
    nim: $("student").value,
    items: Object.entries(cart).map(([id, quantity]) => ({
      menu_id: Number(id),
      quantity,
    })),
  };
  busy = true;
  const controls = $("drawer").querySelectorAll("button,input");
  controls.forEach((b) => (b.disabled = true));
  try {
    const r = await api("orders", "POST", data);
    nim = data.nim;
    cart = {};
    draw();
    $("drawer").close();
    $("lookup").querySelector("input").value = nim;
    if (location.hash === "#pesanan") route();
    else location.hash = "pesanan";
    message("Pesanan #" + r.order_id + " diterima · " + money(r.total_price));
  } catch (err) {
    $("error").textContent =
      err.message + " Periksa riwayat sebelum mengirim ulang.";
  } finally {
    busy = false;
    controls.forEach((b) => (b.disabled = false));
  }
}
function badge(s) {
  return `<span class="badge s${stages.indexOf(s)}">${esc(s)}</span>`;
}
function renderOrders() {
  $("stats").innerHTML = admin
    ? ["Semua", ...stages]
        .map(
          (s) =>
            `<button data-filter="${s}" class="${s === filter ? "active" : ""}">${s} (${orders.filter((o) => s === "Semua" || o.status === s).length})</button>`,
        )
        .join("")
    : "";
  $("list").innerHTML =
    orders
      .filter((o) => filter === "Semua" || o.status === filter)
      .map((o) => {
        const next = stages[stages.indexOf(o.status) + 1];
        const when = new Date(
          o.created_at.replace(" ", "T") + "Z",
        ).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" });
        return `<div class="order"><div class="row"><h3>Pesanan #${o.id} · ${esc(o.customer_name)}</h3>${badge(o.status)}</div><p>${esc(when)} · ${o.total_items} item · ${money(o.total_price)}</p><div class="actions"><button class="light" data-detail="${o.id}">Lihat detail</button>${admin && next ? `<button data-update="${o.id}" data-target="${next}">${next === "Dimasak" ? "Mulai masak" : "Tandai siap diambil"}</button>` : ""}${admin ? `<button class="light danger" data-delete="${o.id}">Hapus</button>` : ""}</div></div>`;
      })
      .join("") || "Belum ada pesanan yang sesuai.";
}
async function refresh() {
  const token = ++generation;
  if ($("orders").hidden || (!admin && !nim)) return;
  try {
    const r = await api(
      "orders" + (admin ? "" : "?nim=" + encodeURIComponent(nim)),
    );
    if (token !== generation) return;
    orders = r.data;
    renderOrders();
    if (detailId && $("drawer").open) {
      const o = orders.find((o) => o.id === detailId);
      if (!o) {
        $("drawer").close();
        message("Pesanan sudah tidak tersedia.");
      } else if ($("live")) $("live").innerHTML = badge(o.status);
    }
  } catch (e) {
    if (token === generation)
      $("list").textContent = "Gagal memuat pesanan. " + e.message;
  }
}
function route() {
  const page = location.hash.slice(1) || "beranda";
  document
    .querySelectorAll("nav a")
    .forEach((a) => a.classList.toggle("active", a.hash === "#" + page));
  $("drawer").close();
  detailId = null;
  generation++;
  filter = "Semua";
  admin = page === "pengelola";
  $("orders").hidden = !(admin || page === "pesanan");
  $("shop").hidden = !$("orders").hidden;
  $("list").textContent = "";
  $("stats").innerHTML = "";
  if (!$("orders").hidden) {
    $("title").textContent = admin ? "Dashboard pengelola" : "Pesanan saya";
    $("hint").textContent = admin
      ? "Mode lokal · Status diperbarui setiap 10 detik."
      : "Gunakan NIM saat memesan. Status diperbarui setiap 10 detik.";
    $("lookup").hidden = admin;
    refresh();
  }
  if (page === "menu") $("menu").scrollIntoView();
  else window.scrollTo(0, 0);
}
$("lookup").onsubmit = (e) => {
  e.preventDefault();
  nim = e.target.querySelector("input").value;
  $("list").textContent = "Mencari…";
  refresh();
};
document.addEventListener("click", async (e) => {
  const b = e.target.closest("button");
  if (!b || busy) return;
  const d = b.dataset,
    id = Number(d.plus || d.minus);
  if (d.retry) return loadMenu();
  if (id) {
    const qty = (cart[id] || 0) + (d.plus ? 1 : -1);
    if (qty > 0) cart[id] = Math.min(qty, 99);
    else delete cart[id];
    draw();
    if ($("drawer").open) basket();
    return;
  }
  if (d.filter) {
    filter = d.filter;
    renderOrders();
    return;
  }
  try {
    if (d.detail) {
      const page = location.hash;
      const o = (await api("orders/" + d.detail)).data;
      if (page !== location.hash || $("drawer").open) return;
      detailId = o.id;
      modal(
        "Pesanan #" + o.id,
        `<div class="row item">${esc(o.customer_name)}<span id="live">${badge(o.status)}</span></div>` +
          o.items
            .map(
              (i) =>
                `<div class="row item">${photo(i.menu_id)}<div>${esc(i.menu_name)}<small>${i.quantity} × ${money(i.unit_price)}</small></div><b>${money(i.subtotal)}</b></div>`,
            )
            .join("") +
          `<div class="row"><b>Total</b><h3>${money(o.total_price)}</h3></div>`,
      );
    }
    if (admin && (d.update || d.delete)) {
      if (
        d.delete &&
        !confirm(
          "Hapus permanen pesanan #" + d.delete + " beserta semua itemnya?",
        )
      )
        return;
      busy = true;
      b.disabled = true;
      if (d.update)
        await api("orders/" + d.update + "/status", "PUT", {
          status: d.target,
        });
      else await api("orders/" + d.delete, "DELETE");
      message(d.delete ? "Pesanan dihapus." : "Status diperbarui.");
      await refresh();
    }
  } catch (err) {
    message(err.message);
  } finally {
    if (d.update || d.delete) {
      busy = false;
      b.disabled = false;
    }
  }
});
window.onhashchange = route;
setInterval(() => {
  if (!document.hidden && !busy && !$("orders").hidden) refresh();
}, 10000);
loadMenu();
route();
