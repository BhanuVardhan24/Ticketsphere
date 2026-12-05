const el = id => document.getElementById(id);
let catalog = [], active = null, seat = null, filter = "All", busy = false;
let mapRequest = 0;

async function api(path, options) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Check your booking details.");
  return body;
}

function button(text, action) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = text;
  b.onclick = action;
  return b;
}

function checkout() {
  el("confirm").disabled = !seat || busy;
  el("confirm").textContent = busy ? "Booking…" : seat ? `Book seat ${seat} · ₹${active.price_inr}` : "Choose a seat";
}

function renderCatalog() {
  el("filters").replaceChildren();
  for (const category of ["All", "Movie", "Train", "Bus"]) {
    const b = button(category, () => {
      if (busy) return;
      filter = category;
      const next = catalog.find(e => category === "All" || e.category === category);
      if (next) selectEvent(next);
    });
    b.setAttribute("aria-pressed", category === filter);
    el("filters").append(b);
  }
  el("events").replaceChildren();
  for (const e of catalog.filter(e => filter === "All" || e.category === filter)) {
    const b = button("", () => { if (!busy) selectEvent(e); });
    b.className = e.id === active?.id ? "event active" : "event";
    for (const [tag, value] of [["small", e.category], ["strong", e.title], ["span", `${e.venue} · ${e.departure}`]]) {
      const node = document.createElement(tag);
      node.textContent = value;
      b.append(node);
    }
    el("events").append(b);
  }
}

async function refreshMap() {
  const request = ++mapRequest;
  seat = null;
  checkout();
  el("seats").replaceChildren();
  try {
    const rows = await api(`/api/events/${active.id}/seats`);
    if (request !== mapRequest) return;
    for (const row of rows) {
      const b = button(row.seat_no, () => {
        if (busy) return;
        seat = row.seat_no;
        for (const other of el("seats").children) other.setAttribute("aria-pressed", other === b);
        checkout();
      });
      b.className = "seat";
      b.disabled = !row.available;
      b.setAttribute("aria-label", `Seat ${row.seat_no}, ${row.available ? "available" : "booked"}`);
      b.setAttribute("aria-pressed", "false");
      el("seats").append(b);
    }
  } catch (err) {
    if (request === mapRequest) el("message").textContent += ` Seat map unavailable. ${err.message}`;
  }
}

function selectEvent(e) {
  active = e;
  el("selection").textContent = e.title;
  el("details").textContent = `${e.departure} · ₹${e.price_inr} per seat`;
  el("message").textContent = "";
  renderCatalog();
  return refreshMap();
}

el("checkout").onsubmit = async event => {
  event.preventDefault();
  if (busy || !seat || !active) return;
  const passenger = el("passenger").value.trim();
  if (!passenger) {
    el("message").textContent = "Enter a passenger name.";
    return;
  }
  busy = true;
  checkout();
  try {
    const receipt = await api(`/api/events/${active.id}/bookings`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({seat_no: seat, passenger})
    });
    el("message").textContent = `Booked seat ${receipt.seat_no} for ${receipt.passenger}. Reference ${receipt.reference}`;
  } catch (err) {
    el("message").textContent = err.message;
  } finally {
    await refreshMap();
    busy = false;
    checkout();
  }
};

api("/api/events").then(rows => {
  catalog = rows;
  if (rows.length) selectEvent(rows[0]);
}).catch(err => { el("message").textContent = `Catalog unavailable. ${err.message}`; });
